"""Write the MuJoCo model and sensor settings for mujoco_sim_node (specs/mujoco-sim/design.md, component 2).

Usage: python -m jetcar_mujoco.build_model --out DIR [--xacro FILE] [--world FILE]

Writes DIR/model.xml (MJCF) and DIR/sensors.yaml. Exits non-zero with the reason if anything fails, so
the launch file can stop instead of starting the node with a broken model.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import asdict
from pathlib import Path

import yaml

from jetcar_mujoco import model_builder as mb
from jetcar_mujoco import sdf_world

MODEL_FILE = "model.xml"
SENSORS_FILE = "sensors.yaml"


def sensors_to_dict(sensors: list[mb.SensorSpec]) -> dict:
    """Plain-data form of the sensor settings, with the derived values the C++ node needs."""
    out = []
    for s in sensors:
        d = asdict(s)
        if s.camera is not None:
            d["camera"]["fovy_deg"] = s.camera.fovy_deg
            d["camera"]["focal_px"] = s.camera.focal_px
        if s.ray is not None:
            d["ray"]["angle_increment"] = s.ray.angle_increment
        out.append(d)
    return {
        "sensors": out,
        "wheel_actuators": [f"motor_{j.removeprefix('joint_')}" for j in mb.WHEEL_JOINTS],
        "wheel_joints": list(mb.WHEEL_JOINTS),
        "ray_skip_groups": [mb.GROUP_ROBOT_VISUAL, mb.GROUP_ROBOT_COLLISION],
        "render_hide_groups": [mb.GROUP_ROBOT_COLLISION],
        "base_body": "base_link",
    }


def build(out_dir: str | Path, xacro_path: str | Path | None = None, world_path: str | Path | None = None) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    robot = mb.build_robot_spec(mb.run_xacro(xacro_path or mb.default_xacro_path()))
    world = Path(world_path) if world_path else sdf_world.default_world_path()
    if not world.is_file():
        raise FileNotFoundError(f"world file not found: {world}")
    sdf_world.add_world(robot.spec, world)
    mb.set_clip_planes(robot.spec, robot.sensors)
    robot.spec.compile()  # catches model errors here, with MuJoCo's message, before anything is written
    (out_dir / MODEL_FILE).write_text(robot.spec.to_xml())
    with open(out_dir / SENSORS_FILE, "w") as f:
        yaml.safe_dump(sensors_to_dict(robot.sensors), f, sort_keys=False)
    return out_dir


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, help="directory to write model.xml and sensors.yaml into")
    ap.add_argument("--xacro", help="robot xacro (default: jetcar_description/urdf/jetcar.urdf.xacro)")
    ap.add_argument("--world", help="SDF world (default: jetcar_sim/worlds/room_with_obstacles.sdf)")
    args = ap.parse_args(argv)
    try:
        out = build(args.out, args.xacro, args.world)
    except Exception as e:  # report any failure as one readable line for the launch log
        print(f"build_model: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    print(f"build_model: wrote {out / MODEL_FILE} and {out / SENSORS_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
