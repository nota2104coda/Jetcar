// Shared helpers for the jetcar_mujoco gtests.
#pragma once

#include <gtest/gtest.h>
#include <mujoco/mujoco.h>

#include <cmath>
#include <cstdlib>
#include <stdexcept>
#include <string>

#include "model_loader.hpp"

namespace jetcar_mujoco::test {

// Builds the real robot and room once per test binary, with the Python builder (task 2.5).
// BUILD_MODEL_CMD is set by CMakeLists.txt to the venv python running jetcar_mujoco.build_model.
inline const std::string& built_model_dir() {
  static const std::string dir = [] {
    char tmpl[] = "/tmp/jetcar_mujoco_test_XXXXXX";
    if (!mkdtemp(tmpl)) throw std::runtime_error("mkdtemp failed");
    const std::string cmd = std::string(BUILD_MODEL_CMD) + " " + tmpl + " > " + tmpl + "/build.log 2>&1";
    if (std::system(cmd.c_str()) != 0) {
      throw std::runtime_error("build_model failed, see " + std::string(tmpl) + "/build.log");
    }
    return std::string(tmpl);
  }();
  return dir;
}

// Step n times (the C API's mj_step does one step; Python's takes a count)
inline void step(const mjModel* m, mjData* d, int n) {
  for (int i = 0; i < n; ++i) mj_step(m, d);
}

// Place the robot's free joint at (x, y, z) with heading yaw, at rest.
inline void set_pose(const mjModel* m, mjData* d, double x, double y, double yaw, double z = 0.1) {
  mj_resetData(m, d);
  const int base = mj_name2id(m, mjOBJ_BODY, "base_link");
  const int q = m->jnt_qposadr[m->body_jntadr[base]];
  d->qpos[q + 0] = x;
  d->qpos[q + 1] = y;
  d->qpos[q + 2] = z;
  d->qpos[q + 3] = std::cos(yaw / 2);
  d->qpos[q + 4] = 0;
  d->qpos[q + 5] = 0;
  d->qpos[q + 6] = std::sin(yaw / 2);
  mj_forward(m, d);
}

}  // namespace jetcar_mujoco::test
