// Task 3.1: load model.xml + sensors.yaml in C++ and run physics (MJSIM-1.3, 2.1).
#include <gtest/gtest.h>

#include <fstream>

#include "model_loader.hpp"
#include "test_helpers.hpp"

using namespace jetcar_mujoco;

TEST(ModelLoader, LoadsBuiltModelAndConfig) {
  auto lm = load_model(test::built_model_dir());
  ASSERT_TRUE(lm.model);
  EXPECT_EQ(lm.model->nu, 4);
  EXPECT_NEAR(lm.model->opt.timestep, 0.002, 1e-12);
  const auto& lidar = lm.config.sensor("ld06_lidar");
  ASSERT_TRUE(lidar.ray.has_value());
  EXPECT_EQ(lidar.ray->samples, 360);
  EXPECT_DOUBLE_EQ(lidar.rate, 10);
  EXPECT_EQ(lidar.site, "site_ld06_lidar");
  const auto& rgbd = lm.config.sensor("camera");
  ASSERT_TRUE(rgbd.camera.has_value());
  EXPECT_EQ(rgbd.camera->width, 424);
  EXPECT_NEAR(rgbd.camera->focal_px, 308.55, 0.01);
  EXPECT_EQ(rgbd.cameras.at("color"), "cam_color");
  EXPECT_EQ(rgbd.cameras.at("depth"), "cam_depth");
  EXPECT_EQ(lm.config.wheel_joints.front(), "joint_wheel_fr");
  EXPECT_EQ(lm.config.ray_skip_groups, (std::vector<int>{3, 4}));
}

TEST(ModelLoader, RobotRestsOnTheFloor) {
  auto lm = load_model(test::built_model_dir());
  const mjModel* m = lm.model.get();
  DataPtr d(mj_makeData(m));
  const int base = mj_name2id(m, mjOBJ_BODY, "base_link");
  test::step(m, d.get(), 500);   // 1 s to settle onto the wheels
  const double z0 = d->xpos[3 * base + 2];
  test::step(m, d.get(), 500);   // another second at rest
  EXPECT_NEAR(d->xpos[3 * base + 2], z0, 0.001);
  EXPECT_NEAR(d->xpos[3 * base + 0], 0.0, 0.001);
  EXPECT_NEAR(d->xpos[3 * base + 1], 0.0, 0.001);
}

TEST(ModelLoader, MissingFilesGiveClearErrors) {
  EXPECT_THROW(
      {
        try {
          load_model("/nonexistent_dir");
        } catch (const std::runtime_error& e) {
          EXPECT_NE(std::string(e.what()).find("cannot load /nonexistent_dir/model.xml"), std::string::npos);
          throw;
        }
      },
      std::runtime_error);
}

TEST(ModelLoader, MismatchedConfigIsRejected) {
  // A sensors.yaml naming a site the model doesn't have must fail at load, not later in the loop
  char tmpl[] = "/tmp/jetcar_mujoco_bad_XXXXXX";
  ASSERT_TRUE(mkdtemp(tmpl));
  const std::string dir = tmpl, src = test::built_model_dir();
  std::ifstream xml_in(src + "/model.xml"), yaml_in(src + "/sensors.yaml");
  std::ofstream(dir + "/model.xml") << xml_in.rdbuf();
  std::string yaml((std::istreambuf_iterator<char>(yaml_in)), {});
  yaml.replace(yaml.find("site_ld06_lidar"), 15, "site_no_such_xx");
  std::ofstream(dir + "/sensors.yaml") << yaml;
  EXPECT_THROW(load_model(dir), std::runtime_error);
}
