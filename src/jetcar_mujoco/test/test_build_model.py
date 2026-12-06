"""Task 2.5: build_model writes a model.xml and sensors.yaml the C++ node can load (MJSIM-1.3, 2.1, 3.1)."""
import os
import subprocess
import sys

import mujoco
import numpy as np
import pytest
import yaml

from jetcar_mujoco import build_model, model_builder as mb, sdf_world


@pytest.fixture(scope="module")
def out_dir(tmp_path_factory):
    return build_model.build(tmp_path_factory.mktemp("model"))


@pytest.fixture(scope="module")
def reference():
    """The same model built in memory, to compare the written file against."""
    robot = mb.build_robot_spec(mb.run_xacro(mb.default_xacro_path()))
    sdf_world.add_world(robot.spec, sdf_world.default_world_path())
    mb.set_clip_planes(robot.spec, robot.sensors)
    return robot.spec.compile(), robot.sensors


def test_written_model_loads_and_matches(out_dir, reference):
    ref, _ = reference
    m = mujoco.MjModel.from_xml_path(str(out_dir / build_model.MODEL_FILE))
    for attr in ("nbody", "njnt", "ngeom", "nu", "nsite", "ncam", "nlight"):
        assert getattr(m, attr) == getattr(ref, attr), attr
    assert np.allclose(m.body_mass, ref.body_mass)
    assert np.allclose(m.geom_size, ref.geom_size)
    assert m.opt.timestep == pytest.approx(mb.TIMESTEP)
    assert m.vis.global_.offwidth == ref.vis.global_.offwidth


def test_written_model_steps(out_dir):
    m = mujoco.MjModel.from_xml_path(str(out_dir / build_model.MODEL_FILE))
    d = mujoco.MjData(m)
    mujoco.mj_step(m, d, 100)
    assert np.all(np.isfinite(d.qpos))


def test_sensors_yaml_round_trips(out_dir, reference):
    _, sensors = reference
    data = yaml.safe_load((out_dir / build_model.SENSORS_FILE).read_text())
    by_name = {s["name"]: s for s in data["sensors"]}
    assert set(by_name) == {s.name for s in sensors}
    for s in sensors:
        d = by_name[s.name]
        assert (d["type"], d["frame"], d["rate"], d["site"], d["cameras"]) == (s.type, s.frame, s.rate, s.site, s.cameras)
        if s.ray:
            assert d["ray"]["samples"] == s.ray.samples
            assert d["ray"]["angle_increment"] == pytest.approx(s.ray.angle_increment)
        if s.camera:
            assert d["camera"]["width"] == s.camera.width
            assert d["camera"]["fovy_deg"] == pytest.approx(42.5, abs=0.1)
            assert d["camera"]["focal_px"] == pytest.approx(308.55, abs=0.01)
    assert data["wheel_joints"] == list(mb.WHEEL_JOINTS)
    assert data["ray_skip_groups"] == [3, 4]


def test_cli_bad_world_exits_nonzero(tmp_path):
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
    r = subprocess.run([sys.executable, "-m", "jetcar_mujoco.build_model", "--out", str(tmp_path),
                        "--world", str(tmp_path / "missing.sdf")], capture_output=True, text=True, env=env)
    assert r.returncode == 1
    assert "world file not found" in r.stderr
    assert not (tmp_path / build_model.MODEL_FILE).exists()


def test_cli_success(tmp_path):
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
    r = subprocess.run([sys.executable, "-m", "jetcar_mujoco.build_model", "--out", str(tmp_path)],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert (tmp_path / build_model.MODEL_FILE).is_file() and (tmp_path / build_model.SENSORS_FILE).is_file()
