// Headless OpenGL context through EGL (specs/mujoco-sim/design.md, component 4; MJSIM-4.4).
// Uses the first EGL device that initialises, without naming a GPU vendor: NVIDIA on the Jetson and
// the PC's GTX 1050, Mesa on other boards.
#pragma once

#include <EGL/egl.h>

#include <string>

namespace jetcar_mujoco {

class EglContext {
 public:
  EglContext();   // creates the context and makes it current on this thread; throws on failure
  ~EglContext();
  EglContext(const EglContext&) = delete;
  EglContext& operator=(const EglContext&) = delete;

  std::string renderer() const;  // GL_RENDERER, e.g. "NVIDIA Tegra Orin (nvgpu)/integrated"

 private:
  EGLDisplay display_ = EGL_NO_DISPLAY;
  EGLContext context_ = EGL_NO_CONTEXT;
};

}  // namespace jetcar_mujoco
