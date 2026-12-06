// Optional GLFW viewer window (specs/mujoco-sim/design.md, component 5; MJSIM-7.2).
// Its OpenGL context is current on the calling thread and is also used for the offscreen camera renders,
// so construct it before CameraRenderer and instead of EglContext.
#pragma once

#include <mujoco/mujoco.h>

#include <string>

#include "model_loader.hpp"

struct GLFWwindow;

namespace jetcar_mujoco {

class Viewer {
 public:
  // Opens a 1280x720 window with a free camera following track_body. Throws if there is no display.
  Viewer(const mjModel* m, const SimConfig& cfg, const std::string& track_body);
  ~Viewer();
  Viewer(const Viewer&) = delete;
  Viewer& operator=(const Viewer&) = delete;

  // Draw the current state and handle mouse input. After the user closes the window it is hidden (the
  // GL context stays alive for the cameras) and draw() does nothing.
  void draw(const mjData* d);
  bool open() const { return open_; }
  std::string renderer() const;

 private:
  static void on_button(GLFWwindow* w, int button, int act, int mods);
  static void on_move(GLFWwindow* w, double x, double y);
  static void on_scroll(GLFWwindow* w, double dx, double dy);

  const mjModel* m_;
  GLFWwindow* win_ = nullptr;
  bool open_ = false;
  mjvScene scn_;
  mjrContext con_;
  mjvOption opt_;
  mjvPerturb pert_;
  mjvCamera cam_;
  bool left_ = false, middle_ = false, right_ = false;
  double last_x_ = 0, last_y_ = 0;
};

}  // namespace jetcar_mujoco
