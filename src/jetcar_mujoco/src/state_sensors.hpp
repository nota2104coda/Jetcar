// IMU, ground-truth odometry and wheel joint states (specs/mujoco-sim/design.md, component 3;
// MJSIM-1.1, 4.2). Each fill() reads the current mjData; stamps are left to the caller.
#pragma once

#include <mujoco/mujoco.h>

#include <nav_msgs/msg/odometry.hpp>
#include <sensor_msgs/msg/imu.hpp>
#include <sensor_msgs/msg/joint_state.hpp>
#include <string>
#include <vector>

#include "model_loader.hpp"

namespace jetcar_mujoco {

class ImuSensor {
 public:
  ImuSensor(const mjModel* m, const SensorConfig& cfg);
  // Orientation in the world frame; angular velocity and linear acceleration in the IMU frame.
  // Like Gazebo's IMU, the accelerometer includes gravity: +9.81 m/s^2 on z at rest.
  // Needs mjData after mj_step (it calls mj_rnePostConstraint on d).
  void fill(const mjModel* m, mjData* d, sensor_msgs::msg::Imu& msg) const;

 private:
  SensorConfig cfg_;
  int site_;
};

class Odometry {
 public:
  Odometry(const mjModel* m, const std::string& base_body);
  // Ground-truth pose of the base in the world (odom) frame; twist in the base frame.
  void fill(const mjData* d, nav_msgs::msg::Odometry& msg) const;

 private:
  const mjModel* m_;
  int body_;
};

class WheelJointStates {
 public:
  WheelJointStates(const mjModel* m, const std::vector<std::string>& joints);
  // Position, velocity and applied motor torque of each wheel joint.
  void fill(const mjData* d, sensor_msgs::msg::JointState& msg) const;

 private:
  std::vector<std::string> names_;
  std::vector<int> qpos_, dof_;
};

}  // namespace jetcar_mujoco
