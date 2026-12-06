// Loads the files written by jetcar_mujoco.build_model: model.xml (MJCF) and sensors.yaml.
// specs/mujoco-sim/design.md, components 2 and 3.
#pragma once

#include <mujoco/mujoco.h>

#include <map>
#include <memory>
#include <optional>
#include <string>
#include <vector>

namespace jetcar_mujoco {

struct RayConfig {
  int samples = 0;
  double min_angle = 0, max_angle = 0, range_min = 0, range_max = 0, angle_increment = 0;
};

struct CameraConfig {
  double hfov = 0, near = 0, far = 0, fovy_deg = 0, focal_px = 0;
  int width = 0, height = 0;
  std::string format;
};

struct SensorConfig {
  std::string name, type, frame, site;
  double rate = 0;
  std::optional<RayConfig> ray;
  std::optional<CameraConfig> camera;
  std::map<std::string, std::string> cameras;  // image stream (color, depth, infra1, infra2) -> MuJoCo camera
};

struct SimConfig {
  std::vector<SensorConfig> sensors;
  std::vector<std::string> wheel_actuators, wheel_joints;
  std::vector<int> ray_skip_groups, render_hide_groups;
  std::string base_body;

  const SensorConfig& sensor(const std::string& name) const;
};

struct ModelDeleter {
  void operator()(mjModel* m) const { mj_deleteModel(m); }
};
struct DataDeleter {
  void operator()(mjData* d) const { mj_deleteData(d); }
};
using ModelPtr = std::unique_ptr<mjModel, ModelDeleter>;
using DataPtr = std::unique_ptr<mjData, DataDeleter>;

struct LoadedModel {
  ModelPtr model;
  SimConfig config;
};

// Throws std::runtime_error with MuJoCo's or yaml-cpp's message if either file can't be loaded, or if
// sensors.yaml names a site, camera, joint or actuator that the model doesn't have.
LoadedModel load_model(const std::string& model_dir);

SimConfig load_sim_config(const std::string& sensors_yaml);

}  // namespace jetcar_mujoco
