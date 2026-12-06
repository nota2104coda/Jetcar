"""Task 2.6: driving behaviour of the built model, no ROS (MJSIM-2.2, 2.3, 2.4).

Efforts are made exactly as sim_mcu_node makes them, so these tests cover the path the sim really uses:
left = 0.8 (vx - wz), right = 0.8 (vx + wz), times max_torque 5 Nm, sent as [fr, fl, rr, rl] = [R, L, R, L].
"""
import math

import mujoco
import numpy as np
import pytest

from jetcar_mujoco import build_model

MAX_TORQUE = 5.0


def sim_mcu_efforts(vx: float, wz: float) -> list[float]:
    vx, wz = max(min(vx, 1.0), -1.0), max(min(wz, 1.0), -1.0)
    left, right = 0.8 * (vx - wz) * MAX_TORQUE, 0.8 * (vx + wz) * MAX_TORQUE
    return [right, left, right, left]


@pytest.fixture(scope="module")
def model(tmp_path_factory):
    out = build_model.build(tmp_path_factory.mktemp("model"))
    return mujoco.MjModel.from_xml_path(str(out / build_model.MODEL_FILE))


def fresh(model, x=0.0, y=0.0):
    d = mujoco.MjData(model)
    d.qpos[:3] = (x, y, 0.1)
    mujoco.mj_forward(model, d)
    mujoco.mj_step(model, d, int(0.5 / model.opt.timestep))  # settle on the wheels
    return d


def base_xy_yaw(model, d):
    b = model.body("base_link").id
    m = d.xmat[b].reshape(3, 3)
    return d.xpos[b][0], d.xpos[b][1], math.atan2(m[1, 0], m[0, 0])


def test_drives_straight(model):
    """Forward 2 m: sideways drift < 5 % of the distance (MJSIM-2.2)."""
    d = fresh(model, x=-2.2, y=-2.0)  # clear lane along the right-hand wall side
    x0, y0, _ = base_xy_yaw(model, d)
    d.ctrl[:] = sim_mcu_efforts(0.5, 0.0)
    while base_xy_yaw(model, d)[0] - x0 < 2.0:
        mujoco.mj_step(model, d)
        assert d.time < 30, "did not cover 2 m in 30 s"
    x, y, _ = base_xy_yaw(model, d)
    assert abs(y - y0) < 0.05 * (x - x0)
    # and backwards
    d.ctrl[:] = sim_mcu_efforts(-0.5, 0.0)
    x1 = x
    while x1 - base_xy_yaw(model, d)[0] < 1.0:
        mujoco.mj_step(model, d)
        assert d.time < 60, "did not reverse 1 m"


def test_tank_turn_on_the_spot(model):
    """A full 360° tank turn moves the centre less than 5 cm (MJSIM-2.3)."""
    d = fresh(model)
    x0, y0, yaw = base_xy_yaw(model, d)
    d.ctrl[:] = sim_mcu_efforts(0.0, 0.5)   # left wheels back, right forward: counter-clockwise
    turned, prev = 0.0, yaw
    while turned < 2 * math.pi:
        mujoco.mj_step(model, d)
        _, _, yaw = base_xy_yaw(model, d)
        step = (yaw - prev + math.pi) % (2 * math.pi) - math.pi
        assert step >= -1e-3, "turned the wrong way"
        turned += step
        prev = yaw
        assert d.time < 60, "did not complete a turn in 60 s"
    x, y, _ = base_xy_yaw(model, d)
    assert math.hypot(x - x0, y - y0) < 0.05


def test_stops_at_obstacle(model):
    """Driving into the box stops the robot at its face; penetration stays under 5 mm (MJSIM-2.4)."""
    d = fresh(model, x=0.0, y=1.0)          # box1 spans x 0.75–1.25, y 0.75–1.25
    d.ctrl[:] = sim_mcu_efforts(1.0, 0.0)  # full effort
    box = model.geom("box1/link/c").id
    robot_geoms = {g for g in range(model.ngeom) if model.geom_group[g] == 4}
    worst = 0.0
    for _ in range(int(5.0 / model.opt.timestep)):
        mujoco.mj_step(model, d)
        for c in d.contact[: d.ncon]:
            if box in (c.geom1, c.geom2) and ({c.geom1, c.geom2} & robot_geoms):
                worst = min(worst, c.dist)
    x, _, _ = base_xy_yaw(model, d)
    assert worst > -0.005, f"penetrated the box by {-worst * 1000:.1f} mm"
    assert 0.55 < x < 0.63, f"base stopped at x={x:.3f}, expected just before the face at 0.75 - 0.125"


def test_top_speed_report(model):
    """Not a pass/fail check: report top speed at full effort, for comparison with Gazebo (design Results)."""
    d = fresh(model, x=-2.2, y=-2.0)
    d.ctrl[:] = sim_mcu_efforts(1.0, 0.0)
    mujoco.mj_step(model, d, int(3.0 / model.opt.timestep))
    v = d.qvel[0]
    print(f"\nMuJoCo top speed at full effort (4 Nm/wheel): {v:.3f} m/s")
    assert v > 0
