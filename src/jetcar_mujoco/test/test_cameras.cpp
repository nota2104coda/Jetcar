// Task 3.4: cameras rendered headless on the GPU, in ROS optical frames (MJSIM-1.1, 4.3, 4.4).
#include <gtest/gtest.h>

#include <cmath>
#include <memory>

#include "camera_renderer.hpp"
#include "egl_context.hpp"
#include "test_helpers.hpp"

using namespace jetcar_mujoco;

namespace {

std::unique_ptr<EglContext> g_gl;

struct Marker {
  double pos[3];
};

// The built model plus optional red marker spheres (no collisions), compiled.
ModelPtr model_with_markers(const std::vector<Marker>& markers, bool white = false) {
  char err[1000] = "";
  const std::string xml = test::built_model_dir() + "/model.xml";
  mjSpec* spec = mj_parseXML(xml.c_str(), nullptr, err, sizeof(err));
  if (!spec) throw std::runtime_error(err);
  mjsBody* world = mjs_findBody(spec, "world");
  // Self-lit (emissive) red: renders as uniform bright red whatever the lighting, so its centroid isn't
  // biased towards the lit side, and it's brighter than anything else in the mono infra images
  mjsMaterial* mat = mjs_addMaterial(spec, nullptr);
  mjs_setName(mat->element, "marker_red");
  mat->emission = 1;
  // Red for the colour camera; white for the mono infra cameras (red is only about 30 % grey in mono)
  mat->rgba[0] = 1, mat->rgba[1] = white ? 1 : 0, mat->rgba[2] = white ? 1 : 0, mat->rgba[3] = 1;
  for (const auto& mk : markers) {
    mjsGeom* g = mjs_addGeom(world, nullptr);
    g->type = mjGEOM_SPHERE;
    g->size[0] = 0.03;
    for (int i = 0; i < 3; ++i) g->pos[i] = mk.pos[i];
    mjs_setString(g->material, "marker_red");
    g->contype = g->conaffinity = 0;
    g->group = 0;
  }
  mjModel* m = mj_compile(spec, nullptr);
  mj_deleteSpec(spec);
  if (!m) throw std::runtime_error("compile with markers failed");
  return ModelPtr(m);
}

// Centroid (u = column, v = row) of clearly red pixels; returns false if none
bool red_centroid(const sensor_msgs::msg::Image& img, double& u, double& v) {
  const int bpp = img.encoding == "rgb8" ? 3 : 1;
  if (bpp != 3) return false;
  double su = 0, sv = 0;
  int n = 0;
  for (uint32_t r = 0; r < img.height; ++r) {
    for (uint32_t c = 0; c < img.width; ++c) {
      const uint8_t* p = &img.data[r * img.step + 3 * c];
      if (p[0] > 200 && p[1] < 60 && p[2] < 60) {
        su += c;
        sv += r;
        ++n;
      }
    }
  }
  if (n < 5) return false;
  u = su / n;
  v = sv / n;
  return true;
}

}  // namespace

class Cameras : public ::testing::Test {
 protected:
  static void SetUpTestSuite() {
    if (!g_gl) g_gl = std::make_unique<EglContext>();
    std::cout << "GL renderer: " << g_gl->renderer() << std::endl;
  }
  void SetUp() override { cfg_ = load_model(test::built_model_dir()).config; }
  SimConfig cfg_;
};

// The colour camera's pose with the robot at the origin facing +x: origin, optical x (right),
// optical y (down) and optical z (forward), all in world coordinates.
struct OpticalPose {
  double o[3], x[3], y[3], z[3];
};
static OpticalPose optical_pose(const mjModel* m, const std::string& body) {
  DataPtr d(mj_makeData(m));
  test::set_pose(m, d.get(), 0, 0, 0);
  const int b = mj_name2id(m, mjOBJ_BODY, body.c_str());
  OpticalPose p;
  for (int i = 0; i < 3; ++i) {
    p.o[i] = d->xpos[3 * b + i];
    p.x[i] = d->xmat[9 * b + 3 * i + 0];
    p.y[i] = d->xmat[9 * b + 3 * i + 1];
    p.z[i] = d->xmat[9 * b + 3 * i + 2];
  }
  return p;
}

TEST_F(Cameras, MarkerProjectsWherePinholeModelSays) {
  // For colour, infra1 and infra2: a marker 1 m ahead on the optical axis lands on the principal point;
  // 0.2 m to the optical +x (right) lands 0.2 f to the right; 0.2 m to optical -y (up) lands 0.2 f higher.
  ModelPtr base = model_with_markers({});
  for (const std::string stream : {"color", "infra1", "infra2"}) {
    const std::string body = "camera_" + stream + "_optical_frame";
    const OpticalPose p = optical_pose(base.get(), body);
    struct Case {
      const char* name;
      double right, down;
    } cases[] = {{"centre", 0, 0}, {"right", 0.2, 0}, {"up", 0, -0.2}};
    for (const auto& cs : cases) {
      Marker mk;
      for (int i = 0; i < 3; ++i) mk.pos[i] = p.o[i] + p.z[i] + cs.right * p.x[i] + cs.down * p.y[i];
      ModelPtr m = model_with_markers({mk}, stream != "color");
      DataPtr d(mj_makeData(m.get()));
      test::set_pose(m.get(), d.get(), 0, 0, 0);
      CameraRenderer cam(m.get(), cfg_);
      std::map<std::string, sensor_msgs::msg::Image> out;
      cam.render(d.get(), {stream}, out);
      const auto& img = out.at(stream);
      const auto info = cam.camera_info(stream);
      const double f = info.k[0], cx = info.k[2], cy = info.k[5];
      const double eu = cx + f * cs.right, ev = cy + f * cs.down;
      double u = -1, v = -1;
      if (img.encoding == "rgb8") {
        ASSERT_TRUE(red_centroid(img, u, v)) << stream << " " << cs.name << ": marker not found";
      } else {
        // Mono (infra): the marker is the pixels that got brighter than the same view without it.
        // (Its shadow only makes pixels darker, so it isn't counted.)
        ModelPtr m0 = model_with_markers({});
        DataPtr d0(mj_makeData(m0.get()));
        test::set_pose(m0.get(), d0.get(), 0, 0, 0);
        CameraRenderer cam0(m0.get(), cfg_);
        std::map<std::string, sensor_msgs::msg::Image> bg;
        cam0.render(d0.get(), {stream}, bg);
        double su = 0, sv = 0;
        int n = 0;
        for (uint32_t r = 0; r < img.height; ++r)
          for (uint32_t c = 0; c < img.width; ++c)
            if (int(img.data[r * img.step + c]) - int(bg.at(stream).data[r * img.step + c]) > 10) {
              su += c, sv += r, ++n;
            }
        ASSERT_GT(n, 5) << stream << " " << cs.name << ": marker not found";
        u = su / n;
        v = sv / n;
      }
      EXPECT_NEAR(u, eu, 2.0) << stream << " " << cs.name;
      EXPECT_NEAR(v, ev, 2.0) << stream << " " << cs.name;
      EXPECT_EQ(img.header.frame_id, body);
    }
  }
}

TEST_F(Cameras, DepthToWall) {
  ModelPtr m = model_with_markers({});
  DataPtr d(mj_makeData(m.get()));
  // Depth optical frame is 0.06 m ahead of base_link; the front wall's face is at x = 2.45
  test::set_pose(m.get(), d.get(), 2.45 - 1.0 - 0.06, 0, 0);
  CameraRenderer cam(m.get(), cfg_);
  std::map<std::string, sensor_msgs::msg::Image> out;
  cam.render(d.get(), {"depth"}, out);
  const auto& img = out.at("depth");
  ASSERT_EQ(img.encoding, "32FC1");
  ASSERT_EQ(img.width, 424u);
  ASSERT_EQ(img.height, 240u);
  const auto* px = reinterpret_cast<const float*>(img.data.data());
  EXPECT_NEAR(px[120 * 424 + 212], 1.00, 0.01);
  EXPECT_EQ(img.header.frame_id, "camera_depth_optical_frame");
}

TEST_F(Cameras, IntrinsicsAndFormats) {
  ModelPtr m = model_with_markers({});
  DataPtr d(mj_makeData(m.get()));
  test::set_pose(m.get(), d.get(), 0, 0, 0);
  CameraRenderer cam(m.get(), cfg_);
  EXPECT_TRUE(cam.color_depth_shared());
  std::map<std::string, sensor_msgs::msg::Image> out;
  const int renders = cam.render(d.get(), {"color", "depth", "infra1", "infra2"}, out);
  EXPECT_EQ(renders, 3);  // colour and depth from one render
  EXPECT_EQ(out.at("color").encoding, "rgb8");
  EXPECT_EQ(out.at("infra1").encoding, "mono8");
  EXPECT_EQ(out.at("infra2").encoding, "mono8");
  for (const auto& s : {"color", "depth", "infra1", "infra2"}) {
    const auto info = cam.camera_info(s);
    EXPECT_NEAR(info.k[0], 308.55, 0.01) << s;
    EXPECT_DOUBLE_EQ(info.k[0], info.k[4]) << s;
    EXPECT_DOUBLE_EQ(info.k[2], 211.5) << s;
    EXPECT_DOUBLE_EQ(info.k[5], 119.5) << s;
    EXPECT_EQ(info.header.frame_id, std::string("camera_") + s + "_optical_frame");
  }
}

TEST_F(Cameras, StereoBaselineIs50mm) {
  ModelPtr m = model_with_markers({});
  const OpticalPose a = optical_pose(m.get(), "camera_infra1_optical_frame");
  const OpticalPose b = optical_pose(m.get(), "camera_infra2_optical_frame");
  const double dx = a.o[0] - b.o[0], dy = a.o[1] - b.o[1], dz = a.o[2] - b.o[2];
  EXPECT_NEAR(std::sqrt(dx * dx + dy * dy + dz * dz), 0.050, 1e-6);
  // infra1 is the left camera: it sits at negative optical x relative to infra2
  EXPECT_LT((a.o[0] - b.o[0]) * b.x[0] + (a.o[1] - b.o[1]) * b.x[1] + (a.o[2] - b.o[2]) * b.x[2], 0);
}
