"""Build the Jetcar MuJoCo model from the robot URDF (specs/mujoco-sim/design.md, component 2).

The URDF (jetcar_description/urdf/jetcar.urdf.xacro, sim_mode:=true) is the single source for the robot:
its links, joints, masses and visuals, and, from its <gazebo><sensor> blocks, the sensor parameters.
Nothing about the robot is written by hand here; this module only adds what MuJoCo needs on top:
a free joint, wheel motors, contact settings, sensor sites and cameras.
"""
from __future__ import annotations

import math
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import mujoco

# Geom groups. World geoms stay in group 0. Ray sensors skip groups 3 and 4 so they never hit the robot;
# rendering shows group 3 (robot visuals) and hides group 4 (robot collision shapes).
GROUP_ROBOT_VISUAL = 3
GROUP_ROBOT_COLLISION = 4

# Wheel joints in the order of sim_controllers.yaml and sim_mcu_node's effort array.
WHEEL_JOINTS = ("joint_wheel_fr", "joint_wheel_fl", "joint_wheel_rr", "joint_wheel_rl")

SPAWN_POS = (0.0, 0.0, 0.1)  # same as `create -z 0.1` in gazebo.launch.py
TIMESTEP = 0.002


@dataclass
class CameraSpec:
    hfov: float  # horizontal field of view, rad
    width: int
    height: int
    fmt: str     # SDF image format, e.g. R8G8B8 or L8
    near: float
    far: float

    @property
    def fovy_deg(self) -> float:
        """MuJoCo takes the vertical FOV in degrees."""
        return math.degrees(2 * math.atan(math.tan(self.hfov / 2) * self.height / self.width))

    @property
    def focal_px(self) -> float:
        return (self.width / 2) / math.tan(self.hfov / 2)


@dataclass
class RaySpec:
    samples: int
    min_angle: float
    max_angle: float
    range_min: float
    range_max: float

    @property
    def angle_increment(self) -> float:
        # Same as Gazebo's gpu_lidar: the first and last samples sit on min_angle and max_angle
        return (self.max_angle - self.min_angle) / (self.samples - 1) if self.samples > 1 else 0.0


@dataclass
class SensorSpec:
    """One sensor from the URDF's <gazebo reference="..."><sensor> blocks."""
    name: str                 # URDF sensor name, e.g. ld06_lidar, camera_infra1
    type: str                 # SDF type: gpu_lidar, imu, rgbd or camera
    frame: str                # the link the sensor is attached to (<gazebo reference>)
    rate: float               # Hz
    camera: Optional[CameraSpec] = None
    ray: Optional[RaySpec] = None
    site: Optional[str] = None                               # MuJoCo site (ray sensors, IMU)
    cameras: dict[str, str] = field(default_factory=dict)    # image stream -> MuJoCo camera name


def run_xacro(xacro_path: str | Path, sim_mode: bool = True) -> str:
    """Expand the robot xacro, as gazebo.launch.py and sim_robot.launch.py do."""
    out = subprocess.run(["xacro", str(xacro_path), f"sim_mode:={'true' if sim_mode else 'false'}"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"xacro failed for {xacro_path}:\n{out.stderr.strip()}")
    return out.stdout


def default_xacro_path() -> Path:
    from ament_index_python.packages import get_package_share_directory
    return Path(get_package_share_directory("jetcar_description")) / "urdf" / "jetcar.urdf.xacro"


def _float(elem: Optional[ET.Element], default: Optional[float] = None) -> float:
    if elem is None or elem.text is None:
        if default is None:
            raise ValueError("missing required numeric element in URDF sensor block")
        return default
    return float(elem.text)


def parse_sensors(urdf_root: ET.Element) -> list[SensorSpec]:
    """Read the sensor parameters from the URDF's <gazebo reference=...><sensor> blocks."""
    sensors = []
    for gz in urdf_root.findall("gazebo"):
        ref = gz.get("reference")
        for s in gz.findall("sensor"):
            spec = SensorSpec(name=s.get("name"), type=s.get("type"), frame=ref,
                              rate=_float(s.find("update_rate")))
            cam = s.find("camera")
            if cam is not None:
                img = cam.find("image")
                spec.camera = CameraSpec(
                    hfov=_float(cam.find("horizontal_fov")),
                    width=int(_float(img.find("width"))), height=int(_float(img.find("height"))),
                    fmt=img.findtext("format", "R8G8B8"),
                    near=_float(cam.find("clip/near")), far=_float(cam.find("clip/far")))
            lidar = s.find("lidar")
            if lidar is not None:
                h = lidar.find("scan/horizontal")
                spec.ray = RaySpec(samples=int(_float(h.find("samples"))),
                                   min_angle=_float(h.find("min_angle")), max_angle=_float(h.find("max_angle")),
                                   range_min=_float(lidar.find("range/min")),
                                   range_max=_float(lidar.find("range/max")))
            sensors.append(spec)
    return sensors


def parse_wheel_friction(urdf_root: ET.Element) -> dict[str, float]:
    """Sliding friction (mu) per wheel link, from <gazebo reference="wheel_*"> blocks."""
    mu = {}
    for gz in urdf_root.findall("gazebo"):
        ref = gz.get("reference", "")
        val = gz.find("collision/surface/friction/ode/mu")
        if ref.startswith("wheel_") and val is not None:
            mu[ref] = float(val.text)
    return mu


def _optical_frame(frame: str) -> str:
    """camera_infra1_frame -> camera_infra1_optical_frame."""
    return frame[: -len("_frame")] + "_optical_frame" if frame.endswith("_frame") else frame + "_optical_frame"


def _camera_bodies(sensor: SensorSpec) -> dict[str, str]:
    """Image stream -> optical-frame body the MuJoCo camera sits on (design component 4)."""
    if sensor.type == "rgbd":
        # Gazebo's rgbd sensor gives colour and depth from one camera; in ROS they have their own optical frames
        return {"color": "camera_color_optical_frame", "depth": "camera_depth_optical_frame"}
    stream = sensor.name.removeprefix("camera_") or "color"
    return {stream: _optical_frame(sensor.frame)}


@dataclass
class RobotModel:
    spec: mujoco.MjSpec
    sensors: list[SensorSpec]
    urdf_xml: str


def build_robot_spec(urdf_xml: str) -> RobotModel:
    """Turn the expanded URDF into an MjSpec with everything the sim node needs."""
    root = ET.fromstring(urdf_xml)
    sensors = parse_sensors(root)
    wheel_mu = parse_wheel_friction(root)

    for tag in ("gazebo", "ros2_control"):
        for elem in root.findall(tag):
            root.remove(elem)
    mj = ET.SubElement(root, "mujoco")
    # Keep fixed-joint links (sensor frames) as bodies, and keep the visuals for cameras and the viewer
    ET.SubElement(mj, "compiler", fusestatic="false", discardvisual="false")
    spec = mujoco.MjSpec.from_string(ET.tostring(root, encoding="unicode"))

    spec.option.timestep = TIMESTEP
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST

    base = spec.body("base_link")
    if base is None:
        raise ValueError("URDF has no base_link")
    base.pos = SPAWN_POS
    base.add_freejoint(name="base_free")

    # Robot geoms: visuals rendered but never hit by rays; collision shapes hidden from rendering
    for geom in spec.geoms:
        visual = geom.contype == 0 and geom.conaffinity == 0
        geom.group = GROUP_ROBOT_VISUAL if visual else GROUP_ROBOT_COLLISION
        body = geom.parent.name
        if not visual and body in wheel_mu:
            geom.friction = [wheel_mu[body], geom.friction[1], geom.friction[2]]

    for joint in WHEEL_JOINTS:
        if spec.joint(joint) is None:
            raise ValueError(f"URDF has no joint {joint}")
        spec.add_actuator(name=f"motor_{joint.removeprefix('joint_')}", target=joint,
                          trntype=mujoco.mjtTrn.mjTRN_JOINT, gear=[1, 0, 0, 0, 0, 0])

    offwidth = offheight = 0
    for s in sensors:
        if s.ray is not None or s.type == "imu":
            body = spec.body(s.frame)
            if body is None:
                raise ValueError(f"sensor {s.name}: no body {s.frame}")
            s.site = f"site_{s.name}"
            body.add_site(name=s.site, size=[0.005, 0, 0])
        if s.camera is not None:
            for stream, body_name in _camera_bodies(s).items():
                body = spec.body(body_name)
                if body is None:
                    raise ValueError(f"camera {s.name}: no optical frame body {body_name} in the URDF")
                cam_name = f"cam_{stream}"
                # A MuJoCo camera looks along -z with y up; an optical frame looks along +z with y down.
                # Rotating 180 degrees about x maps one onto the other.
                body.add_camera(name=cam_name, quat=[0, 1, 0, 0], fovy=s.camera.fovy_deg)
                s.cameras[stream] = cam_name
            offwidth, offheight = max(offwidth, s.camera.width), max(offheight, s.camera.height)

    if offwidth:
        getattr(spec.visual, "global_").offwidth = offwidth
        getattr(spec.visual, "global_").offheight = offheight
    return RobotModel(spec=spec, sensors=sensors, urdf_xml=urdf_xml)


def set_clip_planes(spec: mujoco.MjSpec, sensors: list[SensorSpec]) -> None:
    """MuJoCo's near/far planes are global and relative to the model extent; set them from the cameras' clips."""
    cams = [s.camera for s in sensors if s.camera is not None]
    if not cams:
        return
    extent = spec.compile().stat.extent
    spec.visual.map.znear = min(c.near for c in cams) / extent
    spec.visual.map.zfar = max(c.far for c in cams) / extent
