#include "state_sensors.hpp"

#include <stdexcept>

namespace jetcar_mujoco {

ImuSensor::ImuSensor(const mjModel* m, const SensorConfig& cfg) : cfg_(cfg) {
  site_ = mj_name2id(m, mjOBJ_SITE, cfg.site.c_str());
  if (site_ < 0) throw std::runtime_error("IMU " + cfg.name + ": no site " + cfg.site);
}

void ImuSensor::fill(const mjModel* m, mjData* d, sensor_msgs::msg::Imu& msg) const {
  mjtNum quat[4], vel[6], acc[6];
  mju_mat2Quat(quat, d->site_xmat + 9 * site_);
  mj_objectVelocity(m, d, mjOBJ_SITE, site_, vel, 1);  // [angular, linear], local frame
  // Body accelerations (cacc) include the world's -gravity, so this reads like a real accelerometer
  mj_rnePostConstraint(m, d);
  mj_objectAcceleration(m, d, mjOBJ_SITE, site_, acc, 1);
  msg.header.frame_id = cfg_.frame;
  msg.orientation.w = quat[0];
  msg.orientation.x = quat[1];
  msg.orientation.y = quat[2];
  msg.orientation.z = quat[3];
  msg.angular_velocity.x = vel[0];
  msg.angular_velocity.y = vel[1];
  msg.angular_velocity.z = vel[2];
  msg.linear_acceleration.x = acc[3];
  msg.linear_acceleration.y = acc[4];
  msg.linear_acceleration.z = acc[5];
}

Odometry::Odometry(const mjModel* m, const std::string& base_body) : m_(m) {
  body_ = mj_name2id(m, mjOBJ_BODY, base_body.c_str());
  if (body_ < 0) throw std::runtime_error("no base body " + base_body);
}

void Odometry::fill(const mjData* d, nav_msgs::msg::Odometry& msg) const {
  mjtNum vel[6];
  // mjOBJ_XBODY = the body frame itself (mjOBJ_BODY would use its rotated inertia frame)
  mj_objectVelocity(m_, d, mjOBJ_XBODY, body_, vel, 1);  // [angular, linear] in the base frame
  msg.header.frame_id = "odom";
  msg.child_frame_id = "base_link";
  const mjtNum* p = d->xpos + 3 * body_;
  const mjtNum* q = d->xquat + 4 * body_;
  msg.pose.pose.position.x = p[0];
  msg.pose.pose.position.y = p[1];
  msg.pose.pose.position.z = p[2];
  msg.pose.pose.orientation.w = q[0];
  msg.pose.pose.orientation.x = q[1];
  msg.pose.pose.orientation.y = q[2];
  msg.pose.pose.orientation.z = q[3];
  msg.twist.twist.angular.x = vel[0];
  msg.twist.twist.angular.y = vel[1];
  msg.twist.twist.angular.z = vel[2];
  msg.twist.twist.linear.x = vel[3];
  msg.twist.twist.linear.y = vel[4];
  msg.twist.twist.linear.z = vel[5];
}

WheelJointStates::WheelJointStates(const mjModel* m, const std::vector<std::string>& joints) : names_(joints) {
  for (const auto& j : joints) {
    const int id = mj_name2id(m, mjOBJ_JOINT, j.c_str());
    if (id < 0) throw std::runtime_error("no joint " + j);
    qpos_.push_back(m->jnt_qposadr[id]);
    dof_.push_back(m->jnt_dofadr[id]);
  }
}

void WheelJointStates::fill(const mjData* d, sensor_msgs::msg::JointState& msg) const {
  msg.header.frame_id = "base_link";  // as ros2_control's joint_state_broadcaster sets it
  msg.name = names_;
  const size_t n = names_.size();
  msg.position.resize(n);
  msg.velocity.resize(n);
  msg.effort.resize(n);
  for (size_t i = 0; i < n; ++i) {
    msg.position[i] = d->qpos[qpos_[i]];
    msg.velocity[i] = d->qvel[dof_[i]];
    msg.effort[i] = d->qfrc_actuator[dof_[i]];
  }
}

}  // namespace jetcar_mujoco
