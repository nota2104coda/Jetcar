// mujoco_sim_node: MuJoCo simulation of the Jetcar (specs/mujoco-sim/design.md, component 3).
// One thread owns MuJoCo, the GL context and all publishing. Each 10 ms wall-clock tick:
// spin_some, 5 physics steps of 2 ms, publish what's due by sim time, sleep to the next tick.
#include <mujoco/mujoco.h>

#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cmath>
#include <map>
#include <mutex>
#include <memory>
#include <nav_msgs/msg/odometry.hpp>
#include <optional>
#include <rclcpp/rclcpp.hpp>
#include <rosgraph_msgs/msg/clock.hpp>
#include <sensor_msgs/msg/camera_info.hpp>
#include <image_transport/image_transport.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <sensor_msgs/msg/imu.hpp>
#include <sensor_msgs/msg/joint_state.hpp>
#include <sensor_msgs/msg/laser_scan.hpp>
#include <std_msgs/msg/float64_multi_array.hpp>
#include <string>
#include <thread>
#include <vector>

#include "camera_renderer.hpp"
#include "egl_context.hpp"
#include "model_loader.hpp"
#include "ray_sensors.hpp"
#include "state_sensors.hpp"
#include "viewer.hpp"

namespace jetcar_mujoco {
namespace {

using Clock = std::chrono::steady_clock;
constexpr auto kTick = std::chrono::milliseconds(10);
constexpr double kTickSec = 0.010;
constexpr double kWatchdogSec = 0.5;   // sim time without a command before efforts go to 0
constexpr double kRtfWindowSec = 10.0;
constexpr double kRtfWarn = 0.95;
constexpr auto kViewerPeriod = std::chrono::milliseconds(33);  // viewer redraw, about 30 Hz
constexpr double kStateRate = 50.0;     // /gz/odom and /joint_states (the IMU rate comes from sensors.yaml)

// MuJoCo's warnings go to the ROS log instead of stdout
void mujoco_warning(const char* msg) { RCLCPP_WARN(rclcpp::get_logger("mujoco"), "%s", msg); }

// Fires at a fixed rate in sim time. If sim time ever jumps past several periods it fires once, not in a burst.
struct Schedule {
  double period = 0, next = 0;
  explicit Schedule(double rate_hz = 1.0) : period(1.0 / rate_hz) {}
  bool due(double t) {
    if (t + 1e-9 < next) return false;
    next += period;
    if (next <= t) next = t + period;
    return true;
  }
};

builtin_interfaces::msg::Time to_stamp(double t) {
  builtin_interfaces::msg::Time s;
  const int64_t ns = std::llround(t * 1e9);
  s.sec = static_cast<int32_t>(ns / 1000000000);
  s.nanosec = static_cast<uint32_t>(ns % 1000000000);
  return s;
}

// Ray sensor name -> topic, as the Gazebo bridge names them
std::string ray_topic(const std::string& name) {
  if (name == "ld06_lidar") return "/scan";
  if (name == "front_sonar") return "/gz/range/front_scan";
  if (name == "rear_sonar") return "/gz/range/rear_scan";
  return "/gz/range/" + name;
}

std::string image_topic(const std::string& stream) {
  return "/camera/camera/" + stream + (stream == "color" ? "/image_raw" : "/image_rect_raw");
}

}  // namespace

class SimNode : public rclcpp::Node {
 public:
  SimNode() : Node("mujoco_sim_node") {
    const auto model_dir = declare_parameter<std::string>("model_dir", "");
    render_always_ = declare_parameter<bool>("render_always", false);
    const bool headless = declare_parameter<bool>("headless", true);
    const bool enable_depth = declare_parameter<bool>("enable_depth", true);
    const bool enable_infra1 = declare_parameter<bool>("enable_infra1", true);
    const bool enable_infra2 = declare_parameter<bool>("enable_infra2", true);
    if (model_dir.empty()) throw std::runtime_error("parameter model_dir is required (output of build_model)");

    mju_user_warning = mujoco_warning;
    LoadedModel lm = load_model(model_dir);
    model_ = std::move(lm.model);
    cfg_ = std::move(lm.config);
    m_ = model_.get();
    data_.reset(mj_makeData(m_));
    d_ = data_.get();
    mj_forward(m_, d_);
    RCLCPP_INFO(get_logger(), "MuJoCo %s, model %s (%ld bodies, %ld geoms, step %.0f ms)", mj_versionString(),
                model_dir.c_str(), static_cast<long>(m_->nbody), static_cast<long>(m_->ngeom), m_->opt.timestep * 1e3);
    steps_per_tick_ = static_cast<int>(std::lround(kTickSec / m_->opt.timestep));

    // Wheel command input, in the controller's joint order [fr, fl, rr, rl]
    for (const auto& a : cfg_.wheel_actuators) actuators_.push_back(mj_name2id(m_, mjOBJ_ACTUATOR, a.c_str()));
    cmd_sub_ = create_subscription<std_msgs::msg::Float64MultiArray>(
        "/effort_controller/commands", 10, [this](const std_msgs::msg::Float64MultiArray& msg) { on_command(msg); });

    const auto qos = rclcpp::QoS(10);
    clock_pub_ = create_publisher<rosgraph_msgs::msg::Clock>("/clock", qos);
    odom_pub_ = create_publisher<nav_msgs::msg::Odometry>("/gz/odom", qos);
    imu_pub_ = create_publisher<sensor_msgs::msg::Imu>("/gz/imu", qos);
    js_pub_ = create_publisher<sensor_msgs::msg::JointState>("/joint_states", qos);
    odom_.emplace(m_, cfg_.base_body);
    joints_.emplace(m_, cfg_.wheel_joints);

    for (const auto& s : cfg_.sensors) {
      if (s.type == "imu") {
        imu_.emplace(m_, s);
        imu_sched_ = Schedule(s.rate);
      } else if (s.ray) {
        rays_.push_back({RaySensor(m_, s, cfg_.ray_skip_groups),
                         create_publisher<sensor_msgs::msg::LaserScan>(ray_topic(s.name), qos), Schedule(s.rate), sensor_msgs::msg::LaserScan()});
      } else if (s.type == "rgbd") {
        camera_sched_ = Schedule(s.rate);
      }
    }
    if (!imu_) throw std::runtime_error("sensors.yaml has no imu sensor");
    state_sched_ = Schedule(kStateRate);

    // Cameras: a disabled stream has no publishers at all (MJSIM-4.5)
    const std::map<std::string, bool> enabled = {
        {"color", true}, {"depth", enable_depth}, {"infra1", enable_infra1}, {"infra2", enable_infra2}};
    std::vector<std::string> streams;
    {
      // Which streams the model has doesn't need GL; the renderer does
      for (const auto& s : cfg_.sensors)
        for (const auto& [stream, cam] : s.cameras)
          if (enabled.count(stream) && enabled.at(stream)) streams.push_back(stream);
    }
    if (!headless) {
      // The window's GL context also renders the cameras, so no EGL context is needed (design component 5)
      viewer_ = std::make_unique<Viewer>(m_, cfg_, cfg_.base_body);
      RCLCPP_INFO(get_logger(), "Viewer open on %s", viewer_->renderer().c_str());
    }
    if (!streams.empty()) {
      if (!viewer_) {
        try {
          gl_ = std::make_unique<EglContext>();
        } catch (const std::exception& e) {
          throw std::runtime_error(std::string("cameras are enabled but no OpenGL context: ") + e.what());
        }
        RCLCPP_INFO(get_logger(), "Rendering cameras on %s", gl_->renderer().c_str());
      }
      renderer_ = std::make_unique<CameraRenderer>(m_, cfg_);
      for (const auto& s : streams) {
        CameraOut c;
        // image_transport adds <topic>/compressed, /compressedDepth, /theora and /zstd next to the raw topic
        // (whichever plugins are installed, as Gazebo's image_bridge did). Each transport encodes only while
        // it has subscribers, so a remote viewer can take JPEG frames without raw images crossing the network.
        rmw_qos_profile_t image_qos = rmw_qos_profile_default;
        image_qos.depth = 2;
        c.image_pub = image_transport::create_publisher(this, image_topic(s), image_qos);
        c.info_pub = create_publisher<sensor_msgs::msg::CameraInfo>("/camera/camera/" + s + "/camera_info", qos);
        c.info = renderer_->camera_info(s);
        cameras_[s] = std::move(c);
      }
    }
    RCLCPP_INFO(get_logger(), "Ready: %zu ray sensors, camera streams [%s], render_always %s", rays_.size(),
                join(streams).c_str(), render_always_ ? "true" : "false");
    if (renderer_) img_thread_ = std::thread([this] { image_loop(); });
  }

  ~SimNode() override {
    {
      std::lock_guard<std::mutex> lk(img_mutex_);
      img_stop_ = true;
    }
    img_cv_.notify_one();
    if (img_thread_.joinable()) img_thread_.join();
  }

  void run() {
    rclcpp::executors::SingleThreadedExecutor exec;
    exec.add_node(shared_from_this());
    auto next = Clock::now();
    rtf_wall0_ = next;
    rtf_sim0_ = d_->time;
    while (rclcpp::ok()) {
      exec.spin_some(std::chrono::nanoseconds(0));
      tick();
      draw_viewer();
      next += kTick;
      const auto now = Clock::now();
      if (next < now) {
        // Behind: carry on without trying to catch up, so sim time runs slower (MJSIM-5.3)
        next = now;
        ++late_ticks_;
      } else {
        std::this_thread::sleep_until(next);
      }
    }
  }

 private:
  struct RayOut {
    RaySensor sensor;
    rclcpp::Publisher<sensor_msgs::msg::LaserScan>::SharedPtr pub;
    Schedule sched;
    sensor_msgs::msg::LaserScan msg;
  };
  struct CameraOut {
    image_transport::Publisher image_pub;
    rclcpp::Publisher<sensor_msgs::msg::CameraInfo>::SharedPtr info_pub;
    sensor_msgs::msg::CameraInfo info;
  };

  static std::string join(const std::vector<std::string>& v) {
    std::string s;
    for (const auto& x : v) s += (s.empty() ? "" : ", ") + x;
    return s;
  }

  void on_command(const std_msgs::msg::Float64MultiArray& msg) {
    if (msg.data.size() != actuators_.size()) {
      RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 2000, "/effort_controller/commands: expected %zu values, got %zu; ignored",
                           actuators_.size(), msg.data.size());
      return;
    }
    for (double v : msg.data) {
      if (!std::isfinite(v)) {
        RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 2000, "/effort_controller/commands: non-finite value; ignored");
        return;
      }
    }
    for (size_t i = 0; i < actuators_.size(); ++i) d_->ctrl[actuators_[i]] = msg.data[i];
    last_cmd_time_ = d_->time;
    cmd_active_ = true;
  }

  void zero_efforts() {
    for (int a : actuators_) d_->ctrl[a] = 0;
  }

  int bad_state_warnings() const {
    return d_->warning[mjWARN_BADQPOS].number + d_->warning[mjWARN_BADQVEL].number +
           d_->warning[mjWARN_BADQACC].number;
  }

  bool state_finite() const {
    for (int i = 0; i < m_->nq; ++i)
      if (!std::isfinite(d_->qpos[i])) return false;
    for (int i = 0; i < m_->nv; ++i)
      if (!std::isfinite(d_->qvel[i])) return false;
    return true;
  }

  void step_once() {
    // Effort watchdog (sim time): no command for 0.5 s -> efforts 0
    if (cmd_active_ && d_->time - last_cmd_time_ > kWatchdogSec) {
      zero_efforts();
      cmd_active_ = false;
      RCLCPP_INFO(get_logger(), "No wheel command for %.1f s of sim time: efforts set to 0", kWatchdogSec);
    }
    const double t_next = d_->time + m_->opt.timestep;
    const int warnings = bad_state_warnings();
    mj_step(m_, d_);
    if (bad_state_warnings() != warnings || !state_finite()) {
      // MuJoCo may already have reset the data (and its time to 0). Put the robot back at spawn, keep sim
      // time increasing so nothing downstream sees the clock jump backwards.
      mj_resetData(m_, d_);
      d_->time = t_next;
      cmd_active_ = false;
      mj_forward(m_, d_);
      RCLCPP_ERROR(get_logger(), "Physics became unstable at t=%.3f s: robot reset to its spawn pose", t_next);
    }
  }

  void tick() {
    for (int i = 0; i < steps_per_tick_; ++i) step_once();
    const double t = d_->time;
    const auto stamp = to_stamp(t);

    clock_msg_.clock = stamp;
    clock_pub_->publish(clock_msg_);

    if (imu_sched_.due(t)) {
      imu_->fill(m_, d_, imu_msg_);
      imu_msg_.header.stamp = stamp;
      imu_pub_->publish(imu_msg_);
    }
    if (state_sched_.due(t)) {
      odom_->fill(d_, odom_msg_);
      odom_msg_.header.stamp = stamp;
      odom_pub_->publish(odom_msg_);
      joints_->fill(d_, js_msg_);
      js_msg_.header.stamp = stamp;
      js_pub_->publish(js_msg_);
    }
    for (auto& r : rays_) {
      if (!r.sched.due(t)) continue;
      r.sensor.fill(d_, r.msg);
      r.msg.header.stamp = stamp;
      r.pub->publish(r.msg);
    }
    if (renderer_ && camera_sched_.due(t)) publish_cameras(stamp);
    log_real_time_factor();
  }

  void publish_cameras(const builtin_interfaces::msg::Time& stamp) {
    // Render only streams someone is watching (MJSIM-6.3); camera_info is always published
    wanted_.clear();
    for (auto& [s, c] : cameras_) {
      c.info.header.stamp = stamp;
      c.info_pub->publish(c.info);
      // Subscribers on any transport (raw, compressed, ...) count
      if (render_always_ || c.image_pub.getNumSubscribers() > 0) wanted_.push_back(s);
    }
    if (wanted_.empty()) return;
    renders_ += renderer_->render(d_, wanted_, images_);
    for (const auto& s : wanted_) images_.at(s).header.stamp = stamp;
    // Hand the frames to the image thread: encoding (JPEG, PNG, ...) must not hold up the physics tick.
    // Swapping keeps the buffers in circulation, so nothing is allocated per frame.
    {
      std::lock_guard<std::mutex> lk(img_mutex_);
      if (img_pending_) ++frames_dropped_;  // the image thread hasn't taken the previous frame: replace it
      std::swap(img_slot_, images_);
      img_slot_wanted_ = wanted_;
      img_pending_ = true;
    }
    img_cv_.notify_one();
  }

  // Image thread: publishes (and, through image_transport, encodes) the latest rendered frames
  void image_loop() {
    std::map<std::string, sensor_msgs::msg::Image> work;
    std::vector<std::string> wanted;
    while (true) {
      {
        std::unique_lock<std::mutex> lk(img_mutex_);
        img_cv_.wait(lk, [this] { return img_stop_ || img_pending_; });
        if (img_stop_) return;
        std::swap(work, img_slot_);
        wanted = img_slot_wanted_;
        img_pending_ = false;
      }
      for (const auto& s : wanted) cameras_.at(s).image_pub.publish(work.at(s));
    }
  }

  void draw_viewer() {
    if (!viewer_ || !viewer_->open()) return;
    const auto now = Clock::now();
    if (now < next_draw_) return;
    next_draw_ = now + kViewerPeriod;
    viewer_->draw(d_);
    if (!viewer_->open()) RCLCPP_INFO(get_logger(), "Viewer closed; the sim carries on headless");
  }

  void log_real_time_factor() {
    const auto now = Clock::now();
    const double wall = std::chrono::duration<double>(now - rtf_wall0_).count();
    if (wall < kRtfWindowSec) return;
    const double rtf = (d_->time - rtf_sim0_) / wall;
    if (rtf < kRtfWarn) {
      RCLCPP_WARN(get_logger(), "Real-time factor %.3f over %.0f s (below %.2f): sim time is running slow; "
                  "%d late ticks, %ld camera renders, %ld frames dropped", rtf, wall, kRtfWarn, late_ticks_, renders_,
                  frames_dropped_.load());
    } else {
      RCLCPP_INFO(get_logger(), "Real-time factor %.3f over %.0f s; %d late ticks, %ld camera renders, %ld frames dropped",
                  rtf, wall, late_ticks_, renders_, frames_dropped_.load());
    }
    rtf_wall0_ = now;
    rtf_sim0_ = d_->time;
    late_ticks_ = 0;
    renders_ = 0;
    frames_dropped_ = 0;
  }

  ModelPtr model_;
  DataPtr data_;
  const mjModel* m_ = nullptr;
  mjData* d_ = nullptr;
  SimConfig cfg_;
  int steps_per_tick_ = 5;

  std::vector<int> actuators_;
  double last_cmd_time_ = 0;
  bool cmd_active_ = false;
  rclcpp::Subscription<std_msgs::msg::Float64MultiArray>::SharedPtr cmd_sub_;

  rclcpp::Publisher<rosgraph_msgs::msg::Clock>::SharedPtr clock_pub_;
  rclcpp::Publisher<nav_msgs::msg::Odometry>::SharedPtr odom_pub_;
  rclcpp::Publisher<sensor_msgs::msg::Imu>::SharedPtr imu_pub_;
  rclcpp::Publisher<sensor_msgs::msg::JointState>::SharedPtr js_pub_;
  rosgraph_msgs::msg::Clock clock_msg_;
  nav_msgs::msg::Odometry odom_msg_;
  sensor_msgs::msg::Imu imu_msg_;
  sensor_msgs::msg::JointState js_msg_;
  std::optional<ImuSensor> imu_;
  std::optional<Odometry> odom_;
  std::optional<WheelJointStates> joints_;
  Schedule imu_sched_, state_sched_, camera_sched_;
  std::vector<RayOut> rays_;

  // GL context owners are declared before the renderer, so the renderer is destroyed first
  std::unique_ptr<EglContext> gl_;
  std::unique_ptr<Viewer> viewer_;
  Clock::time_point next_draw_;
  std::unique_ptr<CameraRenderer> renderer_;
  bool render_always_ = false;
  std::map<std::string, CameraOut> cameras_;
  std::map<std::string, sensor_msgs::msg::Image> images_;
  std::vector<std::string> wanted_;

  Clock::time_point rtf_wall0_;
  double rtf_sim0_ = 0;
  int late_ticks_ = 0;
  long renders_ = 0;

  // Image thread hand-over (one slot, newest frame wins)
  std::mutex img_mutex_;
  std::condition_variable img_cv_;
  std::map<std::string, sensor_msgs::msg::Image> img_slot_;
  std::vector<std::string> img_slot_wanted_;
  bool img_pending_ = false, img_stop_ = false;
  std::atomic<long> frames_dropped_{0};
  std::thread img_thread_;  // last member: started at the end of the constructor, joined in the destructor
};

}  // namespace jetcar_mujoco

int main(int argc, char** argv) {
  rclcpp::init(argc, argv);
  int rc = 0;
  try {
    auto node = std::make_shared<jetcar_mujoco::SimNode>();
    node->run();
  } catch (const std::exception& e) {
    RCLCPP_FATAL(rclcpp::get_logger("mujoco_sim_node"), "%s", e.what());
    rc = 1;
  }
  rclcpp::shutdown();
  return rc;
}
