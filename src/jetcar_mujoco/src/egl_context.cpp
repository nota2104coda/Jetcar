#include "egl_context.hpp"

#include <EGL/eglext.h>
#include <GL/gl.h>

#include <stdexcept>

namespace jetcar_mujoco {

EglContext::EglContext() {
  auto query_devices = reinterpret_cast<PFNEGLQUERYDEVICESEXTPROC>(eglGetProcAddress("eglQueryDevicesEXT"));
  auto get_display =
      reinterpret_cast<PFNEGLGETPLATFORMDISPLAYEXTPROC>(eglGetProcAddress("eglGetPlatformDisplayEXT"));
  if (!query_devices || !get_display) {
    throw std::runtime_error("EGL device extensions missing (EGL_EXT_device_enumeration / platform_device)");
  }
  EGLDeviceEXT devices[16];
  EGLint count = 0;
  if (!query_devices(16, devices, &count) || count == 0) throw std::runtime_error("no EGL devices found");
  for (EGLint i = 0; i < count && display_ == EGL_NO_DISPLAY; ++i) {
    EGLDisplay dpy = get_display(EGL_PLATFORM_DEVICE_EXT, devices[i], nullptr);
    EGLint major, minor;
    if (dpy != EGL_NO_DISPLAY && eglInitialize(dpy, &major, &minor)) display_ = dpy;
  }
  if (display_ == EGL_NO_DISPLAY) throw std::runtime_error("no EGL device could be initialised");

  const EGLint config_attrs[] = {EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8,
                                 EGL_DEPTH_SIZE, 24, EGL_STENCIL_SIZE, 8,
                                 EGL_COLOR_BUFFER_TYPE, EGL_RGB_BUFFER, EGL_SURFACE_TYPE, EGL_PBUFFER_BIT,
                                 EGL_RENDERABLE_TYPE, EGL_OPENGL_BIT, EGL_NONE};
  EGLConfig config;
  EGLint n = 0;
  if (!eglChooseConfig(display_, config_attrs, &config, 1, &n) || n < 1) {
    throw std::runtime_error("no EGL config with desktop OpenGL and a 24-bit depth buffer");
  }
  if (!eglBindAPI(EGL_OPENGL_API)) throw std::runtime_error("EGL can't bind the desktop OpenGL API");
  context_ = eglCreateContext(display_, config, EGL_NO_CONTEXT, nullptr);
  if (context_ == EGL_NO_CONTEXT) throw std::runtime_error("eglCreateContext failed");
  // MuJoCo renders into its own offscreen framebuffer, so no surface is needed
  if (!eglMakeCurrent(display_, EGL_NO_SURFACE, EGL_NO_SURFACE, context_)) {
    throw std::runtime_error("eglMakeCurrent failed (EGL_KHR_surfaceless_context missing?)");
  }
}

EglContext::~EglContext() {
  if (display_ != EGL_NO_DISPLAY) {
    eglMakeCurrent(display_, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
    if (context_ != EGL_NO_CONTEXT) eglDestroyContext(display_, context_);
    eglTerminate(display_);
  }
}

std::string EglContext::renderer() const {
  const auto* r = reinterpret_cast<const char*>(glGetString(GL_RENDERER));
  return r ? r : "unknown";
}

}  // namespace jetcar_mujoco
