#include "ray_sensors.hpp"

#include <cmath>
#include <limits>
#include <stdexcept>

namespace jetcar_mujoco {

RaySensor::RaySensor(const mjModel* m, const SensorConfig& cfg, const std::vector<int>& skip_groups)
    : m_(m), cfg_(cfg) {
  if (!cfg.ray) throw std::runtime_error("sensor " + cfg.name + " has no ray settings");
  site_ = mj_name2id(m, mjOBJ_SITE, cfg.site.c_str());
  if (site_ < 0) throw std::runtime_error("sensor " + cfg.name + ": no site " + cfg.site);
  for (int g = 0; g < mjNGROUP; ++g) groups_[g] = 1;
  for (int g : skip_groups) {
    if (g >= 0 && g < mjNGROUP) groups_[g] = 0;
  }
  const auto& r = *cfg.ray;
  local_dirs_.resize(3 * r.samples);
  world_dirs_.resize(3 * r.samples);
  dist_.resize(r.samples);
  geomid_.resize(r.samples);
  // Beams fan out in the sensor frame's x-y plane; angle 0 is the frame's +x, as in Gazebo
  for (int i = 0; i < r.samples; ++i) {
    const double a = r.min_angle + i * r.angle_increment;
    local_dirs_[3 * i] = std::cos(a);
    local_dirs_[3 * i + 1] = std::sin(a);
    local_dirs_[3 * i + 2] = 0;
  }
}

void RaySensor::fill(const mjData* d, sensor_msgs::msg::LaserScan& scan) {
  const auto& r = *cfg_.ray;
  const mjtNum* xmat = d->site_xmat + 9 * site_;
  for (int i = 0; i < r.samples; ++i) mju_mulMatVec3(&world_dirs_[3 * i], xmat, &local_dirs_[3 * i]);
  // mj_multiRay doesn't modify the state it reads; it takes a non-const mjData for its scratch stack
  mj_multiRay(m_, const_cast<mjData*>(d), d->site_xpos + 3 * site_, world_dirs_.data(), groups_, 1, -1,
              geomid_.data(), dist_.data(), nullptr, r.samples, r.range_max);
  scan.header.frame_id = cfg_.frame;
  scan.angle_min = r.min_angle;
  scan.angle_max = r.max_angle;
  scan.angle_increment = r.angle_increment;
  scan.time_increment = 0;
  scan.scan_time = cfg_.rate > 0 ? 1.0 / cfg_.rate : 0;
  scan.range_min = r.range_min;
  scan.range_max = r.range_max;
  scan.ranges.resize(r.samples);
  const float inf = std::numeric_limits<float>::infinity();
  for (int i = 0; i < r.samples; ++i) {
    const double dist = dist_[i];
    if (dist < 0 || dist > r.range_max) scan.ranges[i] = inf;     // no hit within range
    else if (dist < r.range_min) scan.ranges[i] = -inf;           // too close to measure
    else scan.ranges[i] = static_cast<float>(dist);
  }
}

}  // namespace jetcar_mujoco
