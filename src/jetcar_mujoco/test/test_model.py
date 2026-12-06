"""Task 2.3: the MuJoCo robot built from the URDF matches the URDF (MJSIM-1.1, 1.2, 2.1, 4.1–4.3)."""
import math
import xml.etree.ElementTree as ET

import mujoco
import numpy as np
import pytest

from jetcar_mujoco import model_builder as mb


@pytest.fixture(scope="module")
def built():
    urdf = mb.run_xacro(mb.default_xacro_path(), sim_mode=True)
    robot = mb.build_robot_spec(urdf)
    mb.set_clip_planes(robot.spec, robot.sensors)
    model = robot.spec.compile()
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    return robot, model, data, ET.fromstring(urdf)


def _rpy_to_quat(r, p, y):
    cr, sr, cp, sp, cy, sy = (math.cos(r / 2), math.sin(r / 2), math.cos(p / 2), math.sin(p / 2),
                              math.cos(y / 2), math.sin(y / 2))
    return np.array([cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy,
                     cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy])


def test_masses_match_urdf(built):
    _, model, _, urdf = built
    for link in urdf.findall("link"):
        mass = link.find("inertial/mass")
        expected = float(mass.get("value")) if mass is not None else 0.0
        assert model.body(link.get("name")).mass[0] == pytest.approx(expected, abs=1e-3), link.get("name")


def test_frame_poses_match_urdf(built):
    """Every URDF joint origin becomes the child body's pose (≤ 1 mm, and the same orientation)."""
    _, model, _, urdf = built
    for joint in urdf.findall("joint"):
        child = joint.find("child").get("link")
        origin = joint.find("origin")
        xyz = [float(v) for v in (origin.get("xyz", "0 0 0") if origin is not None else "0 0 0").split()]
        rpy = [float(v) for v in (origin.get("rpy", "0 0 0") if origin is not None else "0 0 0").split()]
        body = model.body(child)
        assert np.allclose(body.pos, xyz, atol=1e-3), child
        q = _rpy_to_quat(*rpy)
        assert abs(abs(np.dot(body.quat, q)) - 1) < 1e-6, child  # same rotation (q and -q are equal)


def test_base_is_free_and_spawned(built):
    _, model, data, _ = built
    base = model.body("base_link")
    assert model.jnt_type[base.jntadr[0]] == mujoco.mjtJoint.mjJNT_FREE
    assert np.allclose(data.xpos[base.id], mb.SPAWN_POS)


def test_actuator_order_drives_expected_wheel(built):
    """ctrl[i] puts torque on WHEEL_JOINTS[i] only, with the same sign (MJSIM-1.2)."""
    _, model, data, _ = built
    assert model.nu == 4
    for i, joint in enumerate(mb.WHEEL_JOINTS):
        assert model.joint(model.actuator_trnid[i, 0]).name == joint
        data.ctrl[:] = 0
        data.ctrl[i] = 2.0
        mujoco.mj_forward(model, data)
        for j, other in enumerate(mb.WHEEL_JOINTS):
            dof = model.joint(other).dofadr[0]
            assert data.qfrc_actuator[dof] == pytest.approx(2.0 if j == i else 0.0), (joint, other)
    data.ctrl[:] = 0


def test_wheel_dynamics_and_friction(built):
    _, model, _, _ = built
    for joint in mb.WHEEL_JOINTS:
        dof = model.joint(joint).dofadr[0]
        assert model.dof_damping[dof] == pytest.approx(0.3)
        assert model.dof_frictionloss[dof] == pytest.approx(0.1)
    for g in range(model.ngeom):
        if model.geom_group[g] == mb.GROUP_ROBOT_COLLISION and model.body(model.geom_bodyid[g]).name.startswith("wheel_"):
            assert model.geom_friction[g][0] == pytest.approx(1.0)


def test_robot_geoms_out_of_ray_groups(built):
    _, model, _, _ = built
    for g in range(model.ngeom):
        assert model.geom_group[g] in (mb.GROUP_ROBOT_VISUAL, mb.GROUP_ROBOT_COLLISION)
        if model.geom_group[g] == mb.GROUP_ROBOT_VISUAL:
            assert model.geom_contype[g] == 0 and model.geom_conaffinity[g] == 0


def test_sensor_parameters_from_urdf(built):
    robot, model, _, _ = built
    s = {x.name: x for x in robot.sensors}
    lidar = s["ld06_lidar"]
    assert (lidar.type, lidar.frame, lidar.rate) == ("gpu_lidar", "ld06_lidar", 10)
    assert (lidar.ray.samples, lidar.ray.range_min, lidar.ray.range_max) == (360, 0.1, 12.0)
    assert (lidar.ray.min_angle, lidar.ray.max_angle) == (-3.14159, 3.14159)
    for sonar in ("front_sonar", "rear_sonar"):
        r = s[sonar]
        assert (r.rate, r.ray.samples, r.ray.min_angle, r.ray.max_angle) == (5, 5, -0.15, 0.15)
        assert (r.ray.range_min, r.ray.range_max) == (0.02, 4.0)
    assert s["imu_sensor"].rate == 50 and s["imu_sensor"].frame == "imu_link"
    for cam in ("camera", "camera_infra1", "camera_infra2"):
        c = s[cam].camera
        assert (s[cam].rate, c.width, c.height, c.hfov, c.near, c.far) == (15, 424, 240, 1.204, 0.1, 10.0)
    for name in ("ld06_lidar", "front_sonar", "rear_sonar", "imu_sensor"):
        assert model.site(s[name].site).bodyid[0] == model.body(s[name].frame).id


def test_cameras_on_optical_frames(built):
    """Each MuJoCo camera looks along its optical frame's +z, with image-right = +x and image-down = +y."""
    robot, model, data, _ = built
    expected = {"color": "camera_color_optical_frame", "depth": "camera_depth_optical_frame",
                "infra1": "camera_infra1_optical_frame", "infra2": "camera_infra2_optical_frame"}
    streams = {stream: cam for s in robot.sensors for stream, cam in s.cameras.items()}
    assert set(streams) == set(expected)
    for stream, cam_name in streams.items():
        cam = model.camera(cam_name)
        assert model.body(cam.bodyid[0]).name == expected[stream]
        assert cam.fovy[0] == pytest.approx(42.5, abs=0.1)
        cam_m = data.cam_xmat[cam.id].reshape(3, 3)
        body_m = data.xmat[cam.bodyid[0]].reshape(3, 3)
        assert np.allclose(-cam_m[:, 2], body_m[:, 2], atol=1e-6)   # viewing direction = optical +z
        assert np.allclose(cam_m[:, 0], body_m[:, 0], atol=1e-6)    # image right = optical +x
        assert np.allclose(-cam_m[:, 1], body_m[:, 1], atol=1e-6)   # image down = optical +y
    # Optical +z points forward along the robot's x axis
    color_z = data.xmat[model.body("camera_color_optical_frame").id].reshape(3, 3)[:, 2]
    assert np.allclose(color_z, [1, 0, 0], atol=1e-3)


def test_offscreen_buffer_and_clip_planes(built):
    _, model, _, _ = built
    assert model.vis.global_.offwidth >= 424 and model.vis.global_.offheight >= 240
    assert model.vis.map.znear * model.stat.extent == pytest.approx(0.1)
    assert model.vis.map.zfar * model.stat.extent == pytest.approx(10.0)
