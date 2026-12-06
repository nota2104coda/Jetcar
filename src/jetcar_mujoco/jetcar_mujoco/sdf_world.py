"""Add a Gazebo SDF world's static geometry to a MuJoCo spec (specs/mujoco-sim/design.md, component 2).

Supports what the Jetcar worlds use: static models with box, cylinder and plane geometry, model/link/
collision poses, diffuse colours, and directional lights. Anything else raises an error naming it, so a
world never loads with parts silently missing.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import mujoco
import numpy as np

SUPPORTED_GEOMETRY = ("box", "cylinder", "plane")


class UnsupportedSdf(ValueError):
    pass


def _pose(elem: ET.Element | None) -> tuple[np.ndarray, np.ndarray]:
    """SDF <pose>x y z roll pitch yaw</pose> -> (pos, quat wxyz)."""
    vals = [float(v) for v in elem.text.split()] if elem is not None and elem.text else [0.0] * 6
    if len(vals) != 6:
        raise UnsupportedSdf(f"pose needs 6 values, got {elem.text!r}")
    quat = np.zeros(4)
    mujoco.mju_euler2Quat(quat, np.array(vals[3:]), "XYZ")  # SDF rpy = fixed-axis X, Y, Z
    return np.array(vals[:3]), quat


def _compose(parent: tuple[np.ndarray, np.ndarray], child: tuple[np.ndarray, np.ndarray]):
    pos, quat = np.zeros(3), np.zeros(4)
    mujoco.mju_mulPose(pos, quat, parent[0], parent[1], child[0], child[1])
    return pos, quat


def _geometry(geom_elem: ET.Element, where: str) -> tuple[int, list[float]]:
    """SDF <geometry> -> (MuJoCo geom type, size)."""
    kids = list(geom_elem)
    if len(kids) != 1:
        raise UnsupportedSdf(f"{where}: expected one geometry element")
    g = kids[0]
    if g.tag == "box":
        size = [float(v) / 2 for v in g.findtext("size").split()]
        return mujoco.mjtGeom.mjGEOM_BOX, size
    if g.tag == "cylinder":
        return mujoco.mjtGeom.mjGEOM_CYLINDER, [float(g.findtext("radius")), float(g.findtext("length")) / 2, 0]
    if g.tag == "plane":
        normal = [float(v) for v in g.findtext("normal", "0 0 1").split()]
        if normal != [0, 0, 1]:
            raise UnsupportedSdf(f"{where}: only planes with normal 0 0 1 are supported")
        sx, sy = (float(v) / 2 for v in g.findtext("size", "100 100").split())
        return mujoco.mjtGeom.mjGEOM_PLANE, [sx, sy, 0.1]
    raise UnsupportedSdf(f"{where}: unsupported SDF geometry <{g.tag}> "
                         f"(supported: {', '.join(SUPPORTED_GEOMETRY)})")


def _rgba(visual: ET.Element | None) -> list[float] | None:
    if visual is None:
        return None
    diffuse = visual.findtext("material/diffuse")
    if not diffuse:
        return None
    vals = [float(v) for v in diffuse.split()]
    return vals + [1.0] * (4 - len(vals))


def add_world(spec: mujoco.MjSpec, sdf_path: str | Path) -> list[str]:
    """Add the SDF world's static models and lights to spec.worldbody. Returns the geom names added."""
    root = ET.parse(sdf_path).getroot()
    world = root.find("world")
    if world is None:
        raise UnsupportedSdf(f"{sdf_path}: no <world>")
    added = []
    for model in world.findall("model"):
        mname = model.get("name")
        if model.findtext("static", "false").strip() != "true":
            raise UnsupportedSdf(f"model {mname}: only static models are supported")
        if model.find("include") is not None:
            raise UnsupportedSdf(f"model {mname}: <include> is not supported")
        mpose = _pose(model.find("pose"))
        for link in model.findall("link"):
            lpose = _compose(mpose, _pose(link.find("pose")))
            visuals = link.findall("visual")
            collisions = link.findall("collision")
            for i, col in enumerate(collisions):
                where = f"model {mname}, link {link.get('name')}, collision {col.get('name')}"
                gtype, size = _geometry(col.find("geometry"), where)
                # Colour from the visual with the same geometry; visuals that differ aren't supported
                vis = visuals[i] if i < len(visuals) else None
                if vis is not None and _geometry(vis.find("geometry"), where) != (gtype, size):
                    raise UnsupportedSdf(f"{where}: visual geometry differs from collision geometry")
                pos, quat = _compose(lpose, _pose(col.find("pose")))
                name = f"{mname}/{link.get('name')}/{col.get('name')}"
                geom = spec.worldbody.add_geom(name=name, type=gtype, size=size, pos=pos, quat=quat)
                geom.group = 0
                rgba = _rgba(vis)
                if rgba is not None:
                    geom.rgba = rgba
                added.append(name)
            if len(visuals) > len(collisions):
                raise UnsupportedSdf(f"model {mname}: visual-only geometry is not supported")
    for light in world.findall("light"):
        if light.get("type") != "directional":
            raise UnsupportedSdf(f"light {light.get('name')}: only directional lights are supported")
        pos, _ = _pose(light.find("pose"))
        mj_light = spec.worldbody.add_light(name=light.get("name"), type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL,
                                            pos=pos, dir=[float(v) for v in light.findtext("direction").split()])
        diffuse = light.findtext("diffuse")
        if diffuse:
            mj_light.diffuse = [float(v) for v in diffuse.split()][:3]
        mj_light.castshadow = light.findtext("cast_shadows", "false").strip() == "true"
    return added


def default_world_path() -> Path:
    from ament_index_python.packages import get_package_share_directory
    return Path(get_package_share_directory("jetcar_sim")) / "worlds" / "room_with_obstacles.sdf"
