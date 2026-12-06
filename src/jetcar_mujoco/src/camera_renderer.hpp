// Camera images rendered on the GPU (specs/mujoco-sim/design.md, component 4; MJSIM-1.1, 4.3, 4.4).
// Needs a current OpenGL context (EglContext, or the viewer's window) on the calling thread.
#pragma once

#include <mujoco/mujoco.h>

#include <map>
#include <sensor_msgs/msg/camera_info.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <string>
#include <vector>

#include "model_loader.hpp"

namespace jetcar_mujoco {

class CameraRenderer {
 public:
  CameraRenderer(const mjModel* m, const SimConfig& cfg);
  ~CameraRenderer();
  CameraRenderer(const CameraRenderer&) = delete;
  CameraRenderer& operator=(const CameraRenderer&) = delete;

  // Image streams this model has: color, depth, infra1, infra2
  std::vector<std::string> streams() const;

  // Render the given streams from the current state and fill their messages (stamp left to the caller).
  // Colour and depth share one render when their cameras have the same pose (checked at construction).
  // Returns the number of GPU renders done.
  int render(const mjData* d, const std::vector<std::string>& wanted,
             std::map<std::string, sensor_msgs::msg::Image>& out);

  sensor_msgs::msg::CameraInfo camera_info(const std::string& stream) const;
  const std::string& frame_id(const std::string& stream) const { return streams_.at(stream).frame; }
  bool color_depth_shared() const { return shared_color_depth_; }

 private:
  struct Stream {
    int cam = -1;
    std::string frame;     // ROS optical frame (the camera's body)
    CameraConfig cfg;
  };
  void render_camera(const mjData* d, int cam, bool depth);
  void copy_rgb(sensor_msgs::msg::Image& img, bool mono) const;
  void copy_depth(sensor_msgs::msg::Image& img) const;

  const mjModel* m_;
  std::map<std::string, Stream> streams_;
  bool shared_color_depth_ = false;
  int width_ = 0, height_ = 0;
  double znear_ = 0, zfar_ = 0;
  mjvScene scn_;
  mjrContext con_;
  mjvOption opt_;
  mjvPerturb pert_;
  mjvCamera cam_;
  std::vector<unsigned char> rgb_;
  std::vector<float> depth_;
};

}  // namespace jetcar_mujoco
