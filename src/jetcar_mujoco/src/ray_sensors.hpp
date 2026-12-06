// Lidar and sonars by ray casting (specs/mujoco-sim/design.md, component 3; MJSIM-4.1, 4.2).
#pragma once

#include <mujoco/mujoco.h>

#include <sensor_msgs/msg/laser_scan.hpp>
#include <vector>

#include "model_loader.hpp"

namespace jetcar_mujoco {

class RaySensor {
 public:
  // cfg must have a ray block and a site. skip_groups: geom groups the rays ignore (the robot).
  RaySensor(const mjModel* m, const SensorConfig& cfg, const std::vector<int>& skip_groups);

  // Cast all rays from the site's current pose and fill the scan. Stamp is left to the caller.
  // Like Gazebo's gpu_lidar: ranges beyond range_max are +inf; closer than range_min are -inf (REP-117).
  void fill(const mjData* d, sensor_msgs::msg::LaserScan& scan);

  const SensorConfig& config() const { return cfg_; }

 private:
  const mjModel* m_;
  SensorConfig cfg_;
  int site_;
  mjtByte groups_[mjNGROUP];
  std::vector<mjtNum> local_dirs_, world_dirs_, dist_;
  std::vector<int> geomid_;
};

}  // namespace jetcar_mujoco
