#include "camera_renderer.hpp"

#include <cmath>
#include <cstring>
#include <limits>
#include <stdexcept>

namespace jetcar_mujoco {

CameraRenderer::CameraRenderer(const mjModel* m, const SimConfig& cfg) : m_(m) {
  for (const auto& s : cfg.sensors) {
    if (!s.camera) continue;
    for (const auto& [stream, cam_name] : s.cameras) {
      Stream st;
      st.cam = mj_name2id(m, mjOBJ_CAMERA, cam_name.c_str());
      if (st.cam < 0) throw std::runtime_error("no camera " + cam_name);
      st.frame = mj_id2name(m, mjOBJ_BODY, m->cam_bodyid[st.cam]);
      st.cfg = *s.camera;
      streams_[stream] = st;
      if (width_ && (width_ != st.cfg.width || height_ != st.cfg.height)) {
        throw std::runtime_error("all cameras must have the same resolution");
      }
      width_ = st.cfg.width;
      height_ = st.cfg.height;
    }
  }
  if (streams_.empty()) return;
  if (m->vis.global.offwidth < width_ || m->vis.global.offheight < height_) {
    throw std::runtime_error("model offscreen buffer is smaller than the camera images");
  }
  // Colour and depth can share a render if their cameras sit at the same pose
  if (streams_.count("color") && streams_.count("depth")) {
    mjData* d = mj_makeData(m);
    mj_forward(m, d);
    const int c = streams_["color"].cam, k = streams_["depth"].cam;
    double diff = 0;
    for (int i = 0; i < 3; ++i) diff += std::abs(d->cam_xpos[3 * c + i] - d->cam_xpos[3 * k + i]);
    for (int i = 0; i < 9; ++i) diff += std::abs(d->cam_xmat[9 * c + i] - d->cam_xmat[9 * k + i]);
    shared_color_depth_ = diff < 1e-9 && streams_["color"].cfg.fovy_deg == streams_["depth"].cfg.fovy_deg;
    mj_deleteData(d);
  }
  const double extent = m->stat.extent;
  znear_ = m->vis.map.znear * extent;
  zfar_ = m->vis.map.zfar * extent;

  mjv_defaultOption(&opt_);
  for (int g = 0; g < mjNGROUP; ++g) opt_.geomgroup[g] = 1;
  for (int g : cfg.render_hide_groups) {
    if (g >= 0 && g < mjNGROUP) opt_.geomgroup[g] = 0;
  }
  mjv_defaultPerturb(&pert_);
  mjv_defaultCamera(&cam_);
  cam_.type = mjCAMERA_FIXED;
  mjv_defaultScene(&scn_);
  mjv_makeScene(m, &scn_, 2000);
  mjr_defaultContext(&con_);
  mjr_makeContext(m, &con_, mjFONTSCALE_100);
  mjr_setBuffer(mjFB_OFFSCREEN, &con_);
  if (con_.currentBuffer != mjFB_OFFSCREEN) throw std::runtime_error("offscreen rendering not supported");
  rgb_.resize(3 * width_ * height_);
  depth_.resize(width_ * height_);
}

CameraRenderer::~CameraRenderer() {
  if (!streams_.empty()) {
    mjr_freeContext(&con_);
    mjv_freeScene(&scn_);
  }
}

std::vector<std::string> CameraRenderer::streams() const {
  std::vector<std::string> out;
  for (const auto& kv : streams_) out.push_back(kv.first);
  return out;
}

void CameraRenderer::render_camera(const mjData* d, int cam, bool depth) {
  cam_.fixedcamid = cam;
  // mjv_updateScene only reads the state; it takes non-const mjData for historical reasons
  mjv_updateScene(m_, const_cast<mjData*>(d), &opt_, &pert_, &cam_, mjCAT_ALL, &scn_);
  const mjrRect rect{0, 0, width_, height_};
  // Re-bind every time: the viewer may share this GL context and draw to its window in between
  mjr_setBuffer(mjFB_OFFSCREEN, &con_);
  mjr_render(rect, &scn_, &con_);
  mjr_readPixels(rgb_.data(), depth ? depth_.data() : nullptr, rect, &con_);
}

static void init_image(sensor_msgs::msg::Image& img, int w, int h, const char* enc, int bpp) {
  img.width = w;
  img.height = h;
  img.encoding = enc;
  img.is_bigendian = 0;
  img.step = w * bpp;
  img.data.resize(static_cast<size_t>(img.step) * h);
}

// OpenGL images start at the bottom row; ROS images at the top
void CameraRenderer::copy_rgb(sensor_msgs::msg::Image& img, bool mono) const {
  if (!mono) {
    init_image(img, width_, height_, "rgb8", 3);
    for (int r = 0; r < height_; ++r) {
      std::memcpy(&img.data[3 * width_ * r], &rgb_[3 * width_ * (height_ - 1 - r)], 3 * width_);
    }
    return;
  }
  init_image(img, width_, height_, "mono8", 1);
  for (int r = 0; r < height_; ++r) {
    const unsigned char* in = &rgb_[3 * width_ * (height_ - 1 - r)];
    unsigned char* out = &img.data[width_ * r];
    for (int c = 0; c < width_; ++c) {
      // ITU-R BT.601 luma with integer weights (77 + 150 + 29 = 256)
      out[c] = static_cast<unsigned char>((77 * in[3 * c] + 150 * in[3 * c + 1] + 29 * in[3 * c + 2]) >> 8);
    }
  }
}

void CameraRenderer::copy_depth(sensor_msgs::msg::Image& img) const {
  init_image(img, width_, height_, "32FC1", 4);
  const float inf = std::numeric_limits<float>::infinity();
  for (int r = 0; r < height_; ++r) {
    const float* in = &depth_[width_ * (height_ - 1 - r)];
    auto* out = reinterpret_cast<float*>(&img.data[4 * width_ * r]);
    for (int c = 0; c < width_; ++c) {
      // Convert the [0, 1] depth buffer to metres along the optical axis; nothing hit -> +inf (REP-118)
      out[c] = in[c] >= 1.0f ? inf : static_cast<float>(znear_ / (1.0 - in[c] * (1.0 - znear_ / zfar_)));
    }
  }
}

int CameraRenderer::render(const mjData* d, const std::vector<std::string>& wanted,
                           std::map<std::string, sensor_msgs::msg::Image>& out) {
  auto want = [&](const std::string& s) {
    for (const auto& w : wanted) {
      if (w == s) return streams_.count(s) > 0;
    }
    return false;
  };
  int renders = 0;
  const bool color = want("color"), depth = want("depth");
  if (color && depth && shared_color_depth_) {
    render_camera(d, streams_["color"].cam, true);
    ++renders;
    copy_rgb(out["color"], false);
    copy_depth(out["depth"]);
  } else {
    if (color) {
      render_camera(d, streams_["color"].cam, false);
      ++renders;
      copy_rgb(out["color"], false);
    }
    if (depth) {
      render_camera(d, streams_["depth"].cam, true);
      ++renders;
      copy_depth(out["depth"]);
    }
  }
  for (const char* s : {"infra1", "infra2"}) {
    if (want(s)) {
      render_camera(d, streams_[s].cam, false);
      ++renders;
      copy_rgb(out[s], true);
    }
  }
  for (auto& [stream, img] : out) {
    if (streams_.count(stream)) img.header.frame_id = streams_[stream].frame;
  }
  return renders;
}

sensor_msgs::msg::CameraInfo CameraRenderer::camera_info(const std::string& stream) const {
  const auto& st = streams_.at(stream);
  const double f = st.cfg.focal_px, cx = (st.cfg.width - 1) / 2.0, cy = (st.cfg.height - 1) / 2.0;
  sensor_msgs::msg::CameraInfo info;
  info.header.frame_id = st.frame;
  info.width = st.cfg.width;
  info.height = st.cfg.height;
  info.distortion_model = "plumb_bob";
  info.d = {0, 0, 0, 0, 0};
  info.k = {f, 0, cx, 0, f, cy, 0, 0, 1};
  info.r = {1, 0, 0, 0, 1, 0, 0, 0, 1};
  // Stereo extrinsics come from TF (design component 4), so P has no baseline term
  info.p = {f, 0, cx, 0, 0, f, cy, 0, 0, 0, 1, 0};
  return info;
}

}  // namespace jetcar_mujoco
