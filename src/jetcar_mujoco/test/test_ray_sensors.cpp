// Task 3.2: lidar and sonars by ray casting (MJSIM-4.1, 4.2).
#include <gtest/gtest.h>

#include <cmath>

#include "ray_sensors.hpp"
#include "test_helpers.hpp"

using namespace jetcar_mujoco;

class RaySensors : public ::testing::Test {
 protected:
  void SetUp() override {
    lm_ = load_model(test::built_model_dir());
    m_ = lm_.model.get();
    d_.reset(mj_makeData(m_));
  }
  // Index of the beam whose angle (in the sensor frame) is closest to a
  static int beam(const RayConfig& r, double a) { return static_cast<int>(std::lround((a - r.min_angle) / r.angle_increment)); }

  LoadedModel lm_;
  const mjModel* m_ = nullptr;
  DataPtr d_;
};

// The front wall's inner face is at x = 2.45 (wall centre 2.5, half-thickness 0.05).
constexpr double kWallFace = 2.45;

TEST_F(RaySensors, LidarReadsWallDistance) {
  RaySensor lidar(m_, lm_.config.sensor("ld06_lidar"), lm_.config.ray_skip_groups);
  // Lidar origin is 0.02 m ahead of base_link: put it 1.00 m from the wall, facing +x
  test::set_pose(m_, d_.get(), kWallFace - 1.0 - 0.02, 0.0, 0.0);
  sensor_msgs::msg::LaserScan scan;
  lidar.fill(d_.get(), scan);
  ASSERT_EQ(scan.ranges.size(), 360u);
  EXPECT_EQ(scan.header.frame_id, "ld06_lidar");
  EXPECT_FLOAT_EQ(scan.range_max, 12.0f);
  // The lidar frame is yawed -90 deg, so the robot's forward (+x) is +90 deg in the scan
  const float r = scan.ranges[beam(*lidar.config().ray, M_PI / 2)];
  EXPECT_NEAR(r, 1.00, 0.01);
}

TEST_F(RaySensors, FrontAndRearSonarReadWallDistance) {
  RaySensor front(m_, lm_.config.sensor("front_sonar"), lm_.config.ray_skip_groups);
  RaySensor rear(m_, lm_.config.sensor("rear_sonar"), lm_.config.ray_skip_groups);
  // Front sonar is 0.13 m ahead of base_link
  test::set_pose(m_, d_.get(), kWallFace - 1.0 - 0.13, 0.0, 0.0);
  sensor_msgs::msg::LaserScan scan;
  front.fill(d_.get(), scan);
  ASSERT_EQ(scan.ranges.size(), 5u);
  EXPECT_NEAR(scan.ranges[2], 1.00, 0.01);          // centre beam
  EXPECT_EQ(scan.header.frame_id, "front_sonar");
  // Turn round: the rear sonar (0.13 m behind, facing back) now faces the wall
  test::set_pose(m_, d_.get(), kWallFace - 1.0 - 0.13, 0.0, M_PI);
  rear.fill(d_.get(), scan);
  EXPECT_NEAR(scan.ranges[2], 1.00, 0.01);
}

TEST_F(RaySensors, NeverHitsTheRobot) {
  RaySensor lidar(m_, lm_.config.sensor("ld06_lidar"), lm_.config.ray_skip_groups);
  // At the origin the nearest obstacle is the cylinder (centre (-1,-1), radius 0.3): about 1.1 m away
  test::set_pose(m_, d_.get(), 0.0, 0.0, 0.0);
  sensor_msgs::msg::LaserScan scan;
  lidar.fill(d_.get(), scan);
  for (float r : scan.ranges) EXPECT_GT(r, 0.9f);
  for (const char* s : {"front_sonar", "rear_sonar"}) {
    RaySensor sonar(m_, lm_.config.sensor(s), lm_.config.ray_skip_groups);
    sonar.fill(d_.get(), scan);
    for (float r : scan.ranges) EXPECT_GT(r, 0.9f) << s;
  }
}

TEST_F(RaySensors, OpenSpaceReadsInfinity) {
  RaySensor lidar(m_, lm_.config.sensor("ld06_lidar"), lm_.config.ray_skip_groups);
  // Outside the room, 10 m east of it, facing away: beams pointing further east hit nothing
  test::set_pose(m_, d_.get(), 12.0, 0.0, 0.0);
  sensor_msgs::msg::LaserScan scan;
  lidar.fill(d_.get(), scan);
  EXPECT_TRUE(std::isinf(scan.ranges[beam(*lidar.config().ray, M_PI / 2)]));
  EXPECT_GT(scan.ranges[beam(*lidar.config().ray, M_PI / 2)], 0);
  // ...while beams pointing back west reach the room's outer wall face (x = 2.55), 9.43 m away
  EXPECT_NEAR(scan.ranges[beam(*lidar.config().ray, -M_PI / 2)], 12.02 - 2.55, 0.01);
}
