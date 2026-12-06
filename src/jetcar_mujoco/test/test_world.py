"""Task 2.4: the MuJoCo world built from room_with_obstacles.sdf (MJSIM-3.1, 3.2)."""
import mujoco
import numpy as np
import pytest

from jetcar_mujoco import model_builder as mb
from jetcar_mujoco import sdf_world

# Expected from src/jetcar_sim/worlds/room_with_obstacles.sdf: centre, half-size
WALLS_AND_OBSTACLES = {
    "wall_front/link/c": ((2.5, 0, 0.5), (0.05, 2.5, 0.5)),
    "wall_back/link/c": ((-2.5, 0, 0.5), (0.05, 2.5, 0.5)),
    "wall_left/link/c": ((0, 2.5, 0.5), (2.5, 0.05, 0.5)),
    "wall_right/link/c": ((0, -2.5, 0.5), (2.5, 0.05, 0.5)),
    "box1/link/c": ((1.0, 1.0, 0.25), (0.25, 0.25, 0.25)),
}


@pytest.fixture(scope="module")
def world_model():
    robot = mb.build_robot_spec(mb.run_xacro(mb.default_xacro_path()))
    sdf_world.add_world(robot.spec, sdf_world.default_world_path())
    model = robot.spec.compile()
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    return model, data


def test_walls_and_box_match_sdf(world_model):
    model, data = world_model
    for name, (pos, half) in WALLS_AND_OBSTACLES.items():
        g = model.geom(name)
        assert g.type[0] == mujoco.mjtGeom.mjGEOM_BOX
        assert np.allclose(data.geom_xpos[g.id], pos, atol=0.01), name
        assert np.allclose(g.size, half, atol=0.01), name
        assert g.group[0] == 0 and g.contype[0] == 1


def test_cylinder_matches_sdf(world_model):
    model, data = world_model
    g = model.geom("cylinder1/link/c")
    assert g.type[0] == mujoco.mjtGeom.mjGEOM_CYLINDER
    assert np.allclose(data.geom_xpos[g.id], (-1.0, -1.0, 0.25), atol=0.01)
    assert np.allclose(g.size[:2], (0.3, 0.25), atol=0.01)   # radius, half-length


def test_ground_and_light(world_model):
    model, _ = world_model
    g = model.geom("ground_plane/link/collision")
    assert g.type[0] == mujoco.mjtGeom.mjGEOM_PLANE
    assert model.nlight == 1 and model.light_type[0] == mujoco.mjtLightType.mjLIGHT_DIRECTIONAL
    assert np.allclose(model.light_dir[0] / np.linalg.norm(model.light_dir[0]),
                       np.array([-0.5, 0.1, -0.9]) / np.linalg.norm([-0.5, 0.1, -0.9]), atol=1e-6)


def test_colours_from_sdf_diffuse(world_model):
    model, _ = world_model
    assert np.allclose(model.geom("wall_front/link/c").rgba, (0.1, 0.1, 0.7, 1))
    assert np.allclose(model.geom("box1/link/c").rgba, (0.2, 0.6, 0, 1))


def test_robot_spawns_at_gazebo_pose(world_model):
    model, data = world_model
    assert np.allclose(data.xpos[model.body("base_link").id], (0, 0, 0.1))


def test_unsupported_geometry_is_rejected(tmp_path):
    sdf = tmp_path / "mesh.sdf"
    sdf.write_text("""<sdf version="1.8"><world name="w"><model name="chair"><static>true</static>
      <link name="link"><collision name="c"><geometry><mesh><uri>chair.dae</uri></mesh></geometry></collision>
      </link></model></world></sdf>""")
    with pytest.raises(sdf_world.UnsupportedSdf, match="unsupported SDF geometry <mesh>"):
        sdf_world.add_world(mujoco.MjSpec(), sdf)


def test_dynamic_model_is_rejected(tmp_path):
    sdf = tmp_path / "dyn.sdf"
    sdf.write_text("""<sdf version="1.8"><world name="w"><model name="ball"><static>false</static>
      <link name="link"><collision name="c"><geometry><box><size>1 1 1</size></box></geometry></collision>
      </link></model></world></sdf>""")
    with pytest.raises(sdf_world.UnsupportedSdf, match="only static models"):
        sdf_world.add_world(mujoco.MjSpec(), sdf)
