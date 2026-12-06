#include "model_loader.hpp"

#include <yaml-cpp/yaml.h>

#include <stdexcept>

namespace jetcar_mujoco {

const SensorConfig& SimConfig::sensor(const std::string& name) const {
  for (const auto& s : sensors) {
    if (s.name == name) return s;
  }
  throw std::runtime_error("no sensor named " + name + " in sensors.yaml");
}

SimConfig load_sim_config(const std::string& sensors_yaml) {
  YAML::Node root = YAML::LoadFile(sensors_yaml);
  SimConfig cfg;
  for (const auto& n : root["sensors"]) {
    SensorConfig s;
    s.name = n["name"].as<std::string>();
    s.type = n["type"].as<std::string>();
    s.frame = n["frame"].as<std::string>();
    s.rate = n["rate"].as<double>();
    if (n["site"] && !n["site"].IsNull()) s.site = n["site"].as<std::string>();
    if (n["ray"] && !n["ray"].IsNull()) {
      const auto& r = n["ray"];
      s.ray = RayConfig{r["samples"].as<int>(), r["min_angle"].as<double>(), r["max_angle"].as<double>(),
                        r["range_min"].as<double>(), r["range_max"].as<double>(), r["angle_increment"].as<double>()};
    }
    if (n["camera"] && !n["camera"].IsNull()) {
      const auto& c = n["camera"];
      CameraConfig cc;
      cc.hfov = c["hfov"].as<double>();
      cc.near = c["near"].as<double>();
      cc.far = c["far"].as<double>();
      cc.fovy_deg = c["fovy_deg"].as<double>();
      cc.focal_px = c["focal_px"].as<double>();
      cc.width = c["width"].as<int>();
      cc.height = c["height"].as<int>();
      cc.format = c["fmt"].as<std::string>();
      s.camera = cc;
    }
    if (n["cameras"]) {
      for (const auto& kv : n["cameras"]) s.cameras[kv.first.as<std::string>()] = kv.second.as<std::string>();
    }
    cfg.sensors.push_back(std::move(s));
  }
  cfg.wheel_actuators = root["wheel_actuators"].as<std::vector<std::string>>();
  cfg.wheel_joints = root["wheel_joints"].as<std::vector<std::string>>();
  cfg.ray_skip_groups = root["ray_skip_groups"].as<std::vector<int>>();
  cfg.render_hide_groups = root["render_hide_groups"].as<std::vector<int>>();
  cfg.base_body = root["base_body"].as<std::string>();
  return cfg;
}

static void require(const mjModel* m, mjtObj type, const std::string& name, const char* what) {
  if (mj_name2id(m, type, name.c_str()) < 0) {
    throw std::runtime_error(std::string("model.xml has no ") + what + " named " + name);
  }
}

LoadedModel load_model(const std::string& model_dir) {
  char err[1000] = "";
  const std::string xml = model_dir + "/model.xml";
  mjModel* m = mj_loadXML(xml.c_str(), nullptr, err, sizeof(err));
  if (!m) throw std::runtime_error("cannot load " + xml + ": " + err);
  LoadedModel out{ModelPtr(m), {}};
  try {
    out.config = load_sim_config(model_dir + "/sensors.yaml");
  } catch (const YAML::Exception& e) {
    throw std::runtime_error("cannot read " + model_dir + "/sensors.yaml: " + e.what());
  }
  // Cross-check: everything sensors.yaml refers to exists in the model
  const auto& c = out.config;
  require(m, mjOBJ_BODY, c.base_body, "body");
  for (const auto& j : c.wheel_joints) require(m, mjOBJ_JOINT, j, "joint");
  for (const auto& a : c.wheel_actuators) require(m, mjOBJ_ACTUATOR, a, "actuator");
  if (c.wheel_actuators.size() != 4) throw std::runtime_error("sensors.yaml must list 4 wheel actuators");
  for (const auto& s : c.sensors) {
    if (!s.site.empty()) require(m, mjOBJ_SITE, s.site, "site");
    for (const auto& kv : s.cameras) require(m, mjOBJ_CAMERA, kv.second, "camera");
  }
  return out;
}

}  // namespace jetcar_mujoco
