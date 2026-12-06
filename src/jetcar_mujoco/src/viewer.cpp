#include "viewer.hpp"

#include <GLFW/glfw3.h>

#include <stdexcept>

namespace jetcar_mujoco {

Viewer::Viewer(const mjModel* m, const SimConfig& cfg, const std::string& track_body) : m_(m) {
  if (!glfwInit()) throw std::runtime_error("viewer: glfwInit failed (no display? use headless:=true)");
  glfwWindowHint(GLFW_SAMPLES, 4);
  win_ = glfwCreateWindow(1280, 720, "Jetcar MuJoCo", nullptr, nullptr);
  if (!win_) {
    glfwTerminate();
    throw std::runtime_error("viewer: could not create a window (no display? use headless:=true)");
  }
  glfwMakeContextCurrent(win_);
  glfwSwapInterval(0);  // never block the sim loop on vsync
  glfwSetWindowUserPointer(win_, this);
  glfwSetMouseButtonCallback(win_, on_button);
  glfwSetCursorPosCallback(win_, on_move);
  glfwSetScrollCallback(win_, on_scroll);

  // Same geom groups as the cameras: robot visuals shown, collision shapes hidden
  mjv_defaultOption(&opt_);
  for (int g = 0; g < mjNGROUP; ++g) opt_.geomgroup[g] = 1;
  for (int g : cfg.render_hide_groups)
    if (g >= 0 && g < mjNGROUP) opt_.geomgroup[g] = 0;
  mjv_defaultPerturb(&pert_);
  mjv_defaultCamera(&cam_);
  const int body = mj_name2id(m, mjOBJ_BODY, track_body.c_str());
  if (body >= 0) {
    cam_.type = mjCAMERA_TRACKING;
    cam_.trackbodyid = body;
  }
  cam_.distance = 2.0;
  cam_.elevation = -30;
  cam_.azimuth = 180;  // behind the robot, which spawns facing +x
  mjv_defaultScene(&scn_);
  mjv_makeScene(m, &scn_, 2000);
  mjr_defaultContext(&con_);
  mjr_makeContext(m, &con_, mjFONTSCALE_150);
  open_ = true;
}

Viewer::~Viewer() {
  mjr_freeContext(&con_);
  mjv_freeScene(&scn_);
  if (win_) glfwDestroyWindow(win_);
  glfwTerminate();
}

std::string Viewer::renderer() const {
  const auto* s = reinterpret_cast<const char*>(glGetString(GL_RENDERER));
  return s ? s : "unknown";
}

void Viewer::draw(const mjData* d) {
  if (!open_) return;
  glfwPollEvents();
  if (glfwWindowShouldClose(win_)) {
    // Keep the context (the cameras render with it); just stop showing the window
    glfwHideWindow(win_);
    open_ = false;
    return;
  }
  mjrRect vp{0, 0, 0, 0};
  glfwGetFramebufferSize(win_, &vp.width, &vp.height);
  mjv_updateScene(m_, const_cast<mjData*>(d), &opt_, &pert_, &cam_, mjCAT_ALL, &scn_);
  mjr_setBuffer(mjFB_WINDOW, &con_);
  mjr_render(vp, &scn_, &con_);
  glfwSwapBuffers(win_);
}

// Mouse: left drag orbits, right drag pans, middle drag or scroll zooms (as in MuJoCo's sample viewer)
void Viewer::on_button(GLFWwindow* w, int, int, int) {
  auto* v = static_cast<Viewer*>(glfwGetWindowUserPointer(w));
  v->left_ = glfwGetMouseButton(w, GLFW_MOUSE_BUTTON_LEFT) == GLFW_PRESS;
  v->middle_ = glfwGetMouseButton(w, GLFW_MOUSE_BUTTON_MIDDLE) == GLFW_PRESS;
  v->right_ = glfwGetMouseButton(w, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS;
  glfwGetCursorPos(w, &v->last_x_, &v->last_y_);
}

void Viewer::on_move(GLFWwindow* w, double x, double y) {
  auto* v = static_cast<Viewer*>(glfwGetWindowUserPointer(w));
  if (!v->left_ && !v->middle_ && !v->right_) return;
  const double dx = x - v->last_x_, dy = y - v->last_y_;
  v->last_x_ = x;
  v->last_y_ = y;
  int width = 0, height = 0;
  glfwGetWindowSize(w, &width, &height);
  if (height <= 0) return;
  const bool shift = glfwGetKey(w, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS || glfwGetKey(w, GLFW_KEY_RIGHT_SHIFT) == GLFW_PRESS;
  mjtMouse action;
  if (v->right_) {
    action = shift ? mjMOUSE_MOVE_H : mjMOUSE_MOVE_V;
  } else if (v->left_) {
    action = shift ? mjMOUSE_ROTATE_H : mjMOUSE_ROTATE_V;
  } else {
    action = mjMOUSE_ZOOM;
  }
  mjv_moveCamera(v->m_, action, dx / height, dy / height, &v->cam_);
}

void Viewer::on_scroll(GLFWwindow* w, double, double dy) {
  auto* v = static_cast<Viewer*>(glfwGetWindowUserPointer(w));
  mjv_moveCamera(v->m_, mjMOUSE_ZOOM, 0, -0.05 * dy, &v->cam_);
}

}  // namespace jetcar_mujoco
