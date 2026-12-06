// Task 3.3: IMU, odometry and wheel joint states (MJSIM-1.1, 4.2).
#include <gtest/gtest.h>

#include <cmath>

#include "state_sensors.hpp"
#include "test_helpers.hpp"

using namespace jetcar_mujoco;

class StateSensors : public ::testing::Test {
 protected:
  void SetUp() override {
    lm_ = load_model(test::built_model_dir());
    m_ = lm_.model.get();
    d_.reset(mj_makeData(m_));
    test::set_pose(m_, d_.get(), 0.0, 0.0, 0.0);
    test::step(m_, d_.get(), 500);  // settle
  }
  // Efforts as sim_mcu_node makes them: [fr, fl, rr, rl] = [R, L, R, L]
  void drive(double vx, double wz) {
    const double left = 0.8 * (vx - wz) * 5.0, right = 0.8 * (vx + wz) * 5.0;
    d_->ctrl[0] = right;
    d_->ctrl[1] = left;
    d_->ctrl[2] = right;
    d_->ctrl[3] = left;
  }
  LoadedModel lm_;
  const mjModel* m_ = nullptr;
  DataPtr d_;
};

TEST_F(StateSensors, ImuAtRestReadsGravity) {
  ImuSensor imu(m_, lm_.config.sensor("imu_sensor"));
  sensor_msgs::msg::Imu msg;
  imu.fill(m_, d_.get(), msg);
  EXPECT_EQ(msg.header.frame_id, "imu_link");
  EXPECT_NEAR(msg.linear_acceleration.z, 9.81, 0.05);
  EXPECT_NEAR(msg.linear_acceleration.x, 0.0, 0.05);
  EXPECT_NEAR(msg.angular_velocity.z, 0.0, 1e-3);
  EXPECT_NEAR(std::abs(msg.orientation.w), 1.0, 1e-3);   // level, facing +x
}

TEST_F(StateSensors, GyroMatchesTurnRate) {
  ImuSensor imu(m_, lm_.config.sensor("imu_sensor"));
  Odometry odom(m_, lm_.config.base_body);
  drive(0.0, 0.5);                       // counter-clockwise tank turn
  test::step(m_, d_.get(), 1000);           // 2 s to reach a steady turn
  sensor_msgs::msg::Imu im;
  nav_msgs::msg::Odometry od;
  imu.fill(m_, d_.get(), im);
  odom.fill(d_.get(), od);
  EXPECT_GT(im.angular_velocity.z, 0.1);
  EXPECT_NEAR(im.angular_velocity.z, od.twist.twist.angular.z, 1e-6);
  // ...and it's the real yaw rate: compare with the heading change over 0.1 s
  auto yaw = [&] {
    const mjtNum* q = d_->xquat + 4 * mj_name2id(m_, mjOBJ_BODY, "base_link");
    return std::atan2(2 * (q[0] * q[3] + q[1] * q[2]), 1 - 2 * (q[2] * q[2] + q[3] * q[3]));
  };
  const double y0 = yaw();
  test::step(m_, d_.get(), 50);
  double dyaw = std::remainder(yaw() - y0, 2 * M_PI);
  EXPECT_NEAR(dyaw / 0.1, im.angular_velocity.z, 0.1 * std::abs(im.angular_velocity.z));
}

TEST_F(StateSensors, OdometryForwardTwistIsPositive) {
  Odometry odom(m_, lm_.config.base_body);
  drive(0.5, 0.0);
  test::step(m_, d_.get(), 500);
  nav_msgs::msg::Odometry msg;
  odom.fill(d_.get(), msg);
  EXPECT_EQ(msg.header.frame_id, "odom");
  EXPECT_EQ(msg.child_frame_id, "base_link");
  EXPECT_GT(msg.twist.twist.linear.x, 0.1);
  EXPECT_NEAR(msg.twist.twist.linear.y, 0.0, 0.02);
  EXPECT_GT(msg.pose.pose.position.x, 0.05);
}

TEST_F(StateSensors, OdometryTwistIsInBodyFrame) {
  // Facing +y (yaw 90 deg) and driving forward: body-frame x velocity positive, world y increases
  test::set_pose(m_, d_.get(), 0.0, 0.0, M_PI / 2);
  test::step(m_, d_.get(), 500);
  Odometry odom(m_, lm_.config.base_body);
  drive(0.5, 0.0);
  test::step(m_, d_.get(), 500);
  nav_msgs::msg::Odometry msg;
  odom.fill(d_.get(), msg);
  EXPECT_GT(msg.twist.twist.linear.x, 0.1);
  EXPECT_NEAR(msg.twist.twist.linear.y, 0.0, 0.02);
  EXPECT_GT(msg.pose.pose.position.y, 0.05);
}

TEST_F(StateSensors, WheelJointStates) {
  WheelJointStates js(m_, lm_.config.wheel_joints);
  drive(0.5, 0.0);
  test::step(m_, d_.get(), 250);
  sensor_msgs::msg::JointState msg;
  js.fill(d_.get(), msg);
  ASSERT_EQ(msg.name.size(), 4u);
  EXPECT_EQ(msg.name[0], "joint_wheel_fr");
  EXPECT_EQ(msg.header.frame_id, "base_link");
  for (size_t i = 0; i < 4; ++i) {
    EXPECT_GT(msg.velocity[i], 0.5) << msg.name[i];     // all wheels roll forward
    EXPECT_NEAR(msg.effort[i], 2.0, 1e-9) << msg.name[i];
  }
}
