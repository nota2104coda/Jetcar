# MuJoCo simulation — Design

Status: IMPLEMENTED (2026-12-06). APPROVED by the user 2026-12-06; revised after task 1.2 (the sim node is C++, the model builder stays Python) and in task 6.4 (compressed images, image thread, user)
Requirements: [specs/requirements.md § 4 MuJoCo simulation](../requirements.md#4-mujoco-simulation)

## Overview

A new ROS 2 package, `jetcar_mujoco`, replaces everything `gazebo.launch.py` starts except
`sim_mcu_node` and `robot_state_publisher`. It has two parts:
- a **Python model builder** that runs once at launch and writes the MuJoCo model and sensor settings to files;
- one **C++ node**, `mujoco_sim_node`, which loads them and:
- runs MuJoCo physics on the CPU;
- renders the cameras on the GPU through EGL (OpenGL without a display);
- casts rays for the lidar and sonars;
- publishes the same topics the Gazebo bridges publish today.

The robot model and the world are built at start-up from the existing sources, `jetcar.urdf.xacro`
and `room_with_obstacles.sdf`, so the robot and room are defined in one place.

The split follows the task 1.2 spike (see *Results*). The same workload took 34 % of one core in Python
and 15 % in C++. Building the model is a one-off job that suits MuJoCo's Python `MjSpec` API and pytest.
The per-frame work suits C++.

```mermaid
flowchart LR
    subgraph sources["Existing sources (unchanged)"]
        XACRO["jetcar_description/urdf/jetcar.urdf.xacro"]
        SDF["jetcar_sim/worlds/room_with_obstacles.sdf"]
    end
    subgraph jetcar_mujoco["jetcar_mujoco (new)"]
        BUILD["model_builder (Python, once at launch)<br/>URDF + SDF → MjSpec → model.xml + sensors.yaml"]
        NODE["mujoco_sim_node (C++)<br/>physics loop · ray sensors · IMU/odom · joint states · /clock"]
        RENDER["camera renderer (C++)<br/>EGL / GPU"]
        VIEW["viewer (optional,<br/>headless:=false)"]
    end
    subgraph existing["Existing nodes (unchanged)"]
        RSP["robot_state_publisher"]
        MCU["sim_mcu_node"]
        NAV["sim_robot.launch.py<br/>EKF · SLAM · Nav2 · HMI · Foxglove"]
    end
    XACRO --> BUILD
    SDF --> BUILD
    BUILD --> NODE
    NODE <--> RENDER
    NODE -.-> VIEW
    NODE -- "/gz/odom, /gz/imu, /gz/range/*_scan" --> MCU
    MCU -- "/effort_controller/commands" --> NODE
    NODE -- "/clock, /scan, /joint_states, /camera/camera/*" --> NAV
    NODE -- "/joint_states" --> RSP
    MCU -- "/mcu/*" --> NAV
```

## Components

### 1. `jetcar_mujoco` package  (serves MJSIM-1, MJSIM-7)
- **Location:** new package `src/jetcar_mujoco/` (`ament_cmake` with `ament_cmake_python`). It's kept
  separate from `jetcar_sim`, so that removing Gazebo later is just deleting files.
- **Layout:**
  - Python (model building, run once at launch): `jetcar_mujoco/model_builder.py`, `jetcar_mujoco/sdf_world.py`,
    `jetcar_mujoco/build_model.py` (command-line entry point)
  - C++ (run time): `src/sim_node.cpp`, `src/ray_sensors.{hpp,cpp}`, `src/state_sensors.{hpp,cpp}`,
    `src/camera_renderer.{hpp,cpp}`, `src/egl_context.{hpp,cpp}`, `src/viewer.{hpp,cpp}`
  - `launch/mujoco.launch.py`, `config/mujoco_sim.yaml`
  - `test/` (pytest for the builder, gtest for the C++ sensors)
- **Dependencies:**
  - ROS: `rclcpp`, `sensor_msgs`, `nav_msgs`, `rosgraph_msgs`, `std_msgs`, `xacro`, `robot_state_publisher`,
    and `jetcar_sim` (for `sim_mcu_node` and the world file).
  - MuJoCo: the pip package in `$HOME/.venvs/jetcar-mujoco`, used both by the Python builder and, through its
    bundled `libmujoco.so` and headers, by the C++ node. One install, so the builder and the node always
    use the same MuJoCo version.
  - System: `libegl-dev`, `libopengl-dev` and `libglfw3-dev` for building the C++ node.

### 2. Model builder  (serves MJSIM-2, MJSIM-3, MJSIM-4)
- **Responsibility:** build the model at launch, from the URDF and SDF, and write it to files for the C++
  node. It never uses a hand-written MJCF copy of the robot.
- **Output:** `build_model.py --out <dir>` writes `model.xml` (from `MjSpec.to_xml()`) and `sensors.yaml`
  (the sensor parameters below, plus the MuJoCo names of the sites and cameras they use). `<dir>` is a fresh
  per-launch directory under `$XDG_RUNTIME_DIR`, or `/tmp` if that isn't set. A failure exits non-zero
  with the reason, and the launch stops.
- **Robot:**
  1. Run `xacro jetcar.urdf.xacro sim_mode:=true`. This is the same command `gazebo.launch.py` and
     `sim_robot.launch.py` use.
  2. Remove the `<gazebo>` and `<ros2_control>` elements. Insert
     `<mujoco><compiler fusestatic="false" discardvisual="false"/></mujoco>`, which keeps the sensor frames
     as bodies and keeps the visuals for the cameras and viewer.
  3. Load the result with `mujoco.MjSpec.from_string`.
- **Additions through `MjSpec`:**
  - A free joint on `base_link`. MuJoCo's URDF import fixes the root link to the world otherwise.
  - Spawn pose (0, 0, 0.1) and yaw 0, the same as the `create -z 0.1` call in `gazebo.launch.py`.
  - 4 `motor` actuators on `joint_wheel_fr`, `_fl`, `_rr` and `_rl`, in that order: the order of
    `sim_controllers.yaml` and `sim_mcu_node`.
    - gear 1, with no control limit. Gazebo has no effort limit either, because the URDF defines none.
  - Wheel joint `damping 0.3` and `frictionloss 0.1`, taken from the URDF `<dynamics>`.
  - Wheel friction `mu = 1.0`, read from the `<gazebo reference="wheel_*">` blocks.
  - Collision geoms take part in contacts. Visual geoms are set to `contype = conaffinity = 0`.
    - Robot visual geoms go in geom group 3 and robot collision geoms in group 4 (world geoms stay in 0).
      The ray sensors skip groups 3 and 4, so they never hit the robot. Rendering shows group 3 and hides
      group 4, so cameras and the viewer don't draw the robot's plain collision boxes over its visuals.
      (Refined in task 2.3; the first draft put all robot geoms in group 3.)
  - Cameras, ray sensors and the IMU are attached as MuJoCo cameras or sites on the bodies named by
    each sensor's `<gazebo reference=...>`.
- **Sensor parameters:** read from the `<sensor>` elements in the same URDF: rate, field of view,
  resolution, samples, angle and range limits, image format and topic. The URDF stays the single source
  for them.
- **World (`sdf_world.py`):**
  - Parse `room_with_obstacles.sdf` and add each static model's box, cylinder or plane geoms, with
    their poses and diffuse colours, to the world body.
  - Add the directional light.
  - Any other SDF geometry type stops start-up with an error naming it, rather than being skipped silently.
- **Physics options:**
  - `timestep = 0.002` s and `integrator = implicitfast`.
  - Gravity −9.81 m/s².
  - Default `condim = 3`.

### 3. Sim node `mujoco_sim_node`  (serves MJSIM-1, MJSIM-4, MJSIM-5)
- **Location:** `src/sim_node.cpp` (rclcpp). It loads `model.xml` and `sensors.yaml` from the `model_dir`
  parameter. One loop owns MuJoCo, the GL context and all publishing except camera images. Rendered images go
  to a second thread through a one-slot mailbox (newest frame wins, drops counted), which publishes them, so
  image encoding (task 6.4) never holds up the physics tick.
- **Loop:** each iteration:
  1. Run `spin_some()`.
  2. Step physics until sim time catches up with the target (5 steps of 2 ms per 10 ms iteration).
  3. Publish whichever outputs are due by sim time.
  4. Sleep until the next 10 ms wall-clock tick.
- **Outputs** (names, types and frame IDs match the Gazebo bridges, except that cameras use optical frames, MJSIM-1.1):

| Topic | Type | Rate | Frame | Source |
|---|---|---|---|---|
| `/clock` | rosgraph_msgs/Clock | 100 Hz | – | `data.time` |
| `/scan` | sensor_msgs/LaserScan | 10 Hz | `ld06_lidar` | 360 rays, −π…π, 0.1–12 m, out of range = +inf |
| `/gz/range/front_scan`, `/gz/range/rear_scan` | sensor_msgs/LaserScan | 5 Hz | `front_sonar`, `rear_sonar` | 5 rays, ±0.15 rad, 0.02–4 m |
| `/gz/imu` | sensor_msgs/Imu | 50 Hz | `imu_link` | world orientation; gyro; accelerometer (includes gravity, as Gazebo's does) |
| `/gz/odom` | nav_msgs/Odometry | 50 Hz | `odom` → `base_link` | ground-truth pose; twist in the body frame |
| `/joint_states` | sensor_msgs/JointState | 50 Hz | – | 4 wheels: position, velocity, effort |
| `/camera/camera/color/image_raw` | sensor_msgs/Image `rgb8` | 15 Hz | `camera_color_optical_frame` | renderer |
| `/camera/camera/depth/image_rect_raw` | sensor_msgs/Image `32FC1` (m) | 15 Hz | `camera_depth_optical_frame` | renderer, depth buffer |
| `/camera/camera/infra{1,2}/image_rect_raw` | sensor_msgs/Image `mono8` | 15 Hz | `camera_infra{1,2}_optical_frame` | renderer, grey |
| `/camera/camera/{color,depth,infra1,infra2}/camera_info` | sensor_msgs/CameraInfo | 15 Hz | as image | pinhole from FOV |
| each image topic + `/compressed`, `/compressedDepth`, `/theora`, `/zstd` | sensor_msgs/CompressedImage etc. | 15 Hz | as image | `image_transport` plugins (task 6.4), as Gazebo's `image_bridge` provided; encoded only while subscribed. Colour and infra as JPEG (`/compressed`), depth as PNG (`/compressedDepth`) |

- **Ray sensors:** use one `mj_multiRay` call per sensor per update. The geomgroup filter excludes groups 3
  and 4 (the robot).
  - The lidar is cast from the `ld06_lidar` site, which has the URDF's −90° yaw.
  - Angle increment is `(max − min) / (samples − 1)`, as in Gazebo.
- **Input:** `/effort_controller/commands` (std_msgs/Float64MultiArray, 4 values) sets `data.ctrl`.
  - A message without exactly 4 values, or with a non-finite value, is rejected with a throttled warning.
  - If no command arrives for 0.5 s of sim time, efforts go to 0 (see Timing & safety).
- **Real-time factor:**
  - Measured over a sliding 10 s window and logged every 10 s.
  - When the loop falls behind, it keeps stepping physics in order and doesn't drop steps, so sim time
    runs slower (MJSIM-5.3).
  - It logs a warning when the factor is below 0.95.

### 4. Camera renderer  (serves MJSIM-4.3, MJSIM-4.4, MJSIM-4.5, MJSIM-6.3)
- **Location:** `src/camera_renderer.{hpp,cpp}` and `src/egl_context.{hpp,cpp}`.
- **Context:** one OpenGL context, and one MuJoCo `mjvScene` and `mjrContext`, shared by all cameras.
  Rendering goes to MuJoCo's offscreen buffer (`mjFB_OFFSCREEN`, sized 424×240).
  - Headless: an EGL context on the first EGL device that initialises (`eglQueryDevicesEXT` +
    `eglGetPlatformDisplayEXT`, no display needed). The code doesn't name a GPU vendor, so the system's
    EGL driver is used: NVIDIA on the Jetson and the GTX 1050, Mesa elsewhere. Verified in the task 1.2
    spike on the Jetson.
  - With the viewer: the viewer's GLFW window context, which renders both the window and the offscreen cameras.
- **Rendering:** `mjv_updateScene` → `mjr_render` → `mjr_readPixels`, one render per camera position.
  - **Colour and depth come from one render** when `camera_color_optical_frame` and
    `camera_depth_optical_frame` have the same pose (true today, component 8). Otherwise they render
    separately; the code checks the poses at start-up.
  - Rows are flipped while copying into the message (OpenGL stores the bottom row first).
- **Images:**
  - Colour: RGB.
  - Depth: the depth buffer is linearised to metres with the model's near and far planes, as `32FC1`.
  - Infra1/2: grey from the RGB render with integer weights. It's a plain image with no IR projector
    dots, as in Gazebo.
- **Camera geometry:**
  - Each MuJoCo camera sits on its optical-frame body: `camera_color_optical_frame`,
    `camera_depth_optical_frame`, `camera_infra1_optical_frame` or `camera_infra2_optical_frame`.
  - An optical frame has z forward, x right and y down. A MuJoCo camera looks along −Z with Y up, so
    each camera is rotated 180° about its x axis (`quat = "0 1 0 0"`). The image then matches the frame
    ID it's published with, which is what Isaac ROS Visual SLAM and nvblox need.
  - The infra1 and infra2 optical frames are 50 mm apart in the URDF (y = ±0.025 m), which gives Isaac
    VSLAM the stereo baseline through TF. The right camera's `camera_info` has `P[3] = 0`, and the
    extrinsics come from TF.
  - `fovy = 2·atan(tan(hfov/2)·H/W)`. For hfov 1.204 rad and 424×240 this gives 42.5°.
  - `camera_info`: `fx = fy = (W/2)/tan(hfov/2)`, about 308.6 (exactly 212 / tan(0.602) = 308.55). `cx = (W−1)/2`, `cy = (H−1)/2`,
    no distortion. The near/far clip planes come from the URDF (0.1 m / 10 m).
- **Saving work:** a camera renders only when its image topic has at least one subscriber on any transport
  (raw or compressed), unless the `render_always` parameter is true. `camera_info` is always published.
- **Switches:** `enable_depth`, `enable_infra1` and `enable_infra2` launch arguments, all true by default
  (requirements open question: infra cameras on, for future Isaac VSLAM). A disabled camera creates no
  publisher (MJSIM-4.5).
- **Failure:** if the GL context can't be created while any camera is enabled, the node exits with an error
  that says so, rather than running without images.

### 5. Viewer  (serves MJSIM-7.2)
- **Location:** `src/viewer.{hpp,cpp}`.
- When `headless:=false`, the node opens a GLFW window (1280×720) and draws into it at 30 Hz (wall clock),
  between physics ticks. Its camera tracks `base_link`, starting behind the robot, so it follows the robot
  during teleop. Vsync is off, so drawing never blocks the sim loop.
- The window's GL context replaces the EGL context, and the camera renderer re-binds its offscreen
  buffer before every render, since the viewer draws to the window in between.
- Controls: mouse drag to orbit, right-drag to pan, scroll to zoom, as in MuJoCo's sample viewer.
- Closing the window doesn't stop the sim; it carries on headless. The window is hidden rather than
  destroyed, because its GL context still renders the cameras.
- The `headless` default is the same as `gazebo.launch.py`: true when `DISPLAY` is unset.

### 6. Launch file `mujoco.launch.py`  (serves MJSIM-1.3, MJSIM-7)
- **Arguments:** `headless`, `enable_depth`, `enable_infra1`, `enable_infra2`, `world` (default
  `room_with_obstacles.sdf`).
- **Starts:**
  1. `robot_state_publisher`, with the same parameters as in `gazebo.launch.py`.
  2. `sim_mcu_node`, with the same parameters as in `gazebo.launch.py` (`stop_button_state: False`).
  3. `mujoco_sim_node`.
- **Not started:** Gazebo, `parameter_bridge`, `image_bridge`, `create`, the controller spawners and
  `controller_manager`.
- **Order:**
  1. The model builder runs first as a process, `<venv>/bin/python -m jetcar_mujoco.build_model --out <dir>`.
  2. `mujoco_sim_node` starts when the builder exits successfully, with `model_dir:=<dir>`. If the
     builder fails, the launch stops with its error.
- **Python environment:**
  - The venv is `$HOME/.venvs/jetcar-mujoco` (task 1.1), created with `--system-site-packages`, so it sees
    the system numpy and the ROS Python packages.
  - If the venv is missing, the launch fails with a message pointing to `scripts/setup-mujoco-venv.sh`.
  - It's kept outside the repo so moving the repo can't break it.
- **Model directory:** a fresh `/tmp/jetcar_mujoco_model_*` per launch (a few kB), so two launches never share files.
- **Usage:** `ros2 launch jetcar_mujoco mujoco.launch.py [headless:=true]`, then `sim_robot.launch.py`
  as today, on the same machine or on the other machine through Zenoh.

### 7. Setup and docs  (serves MJSIM-7.4, MJSIM-6.4)
- **`scripts/setup-env.sh`**, on both architectures:
  - Create `$HOME/.venvs/jetcar-mujoco` with `--system-site-packages`.
  - `pip install mujoco`, constrained to the system numpy version so ROS's numpy 1.26 isn't upgraded.
  - Done by `scripts/setup-mujoco-venv.sh` (task 1.1), which also installs the GL/GLFW build libraries.
- **C++ build:** `CMakeLists.txt` takes MuJoCo's headers and `libmujoco.so` from the venv's `mujoco`
  package (path from `JETCAR_MUJOCO_VENV`, default `$HOME/.venvs/jetcar-mujoco`), with an RPATH to it.
  It fails with a clear message if the venv is missing.
- **README.md:** add a MuJoCo option next to the Gazebo steps in sections 5 and 6.
- **specs/architecture.md:** add the `jetcar_mujoco` package to the package diagram.
- **Results:** record CPU, RAM and real-time-factor measurements in this file under *Results*, next to the
  Gazebo baseline.

### 8. Colour optical frame in the URDF  (serves MJSIM-1.1, MJSIM-2.1)
- **Location:** `src/jetcar_description/urdf/jetcar.urdf.xacro`, outside the `sim_mode` block, because the
  real camera needs the same frames.
- **Change:** add `camera_color_frame`, a child of `camera_link`, and `camera_color_optical_frame`, a
  child of that with `rpy = "-1.5708 0 -1.5708"`. That's the same pattern and naming the URDF already uses
  for depth and infra, and the names the RealSense driver uses.
- **Offset:** `camera_color_frame` sits at `camera_link`'s origin (offset 0). That's where Gazebo
  renders colour today. The real D435 colour sensor's offset from the depth origin is TBD (see Open questions).
- **Gazebo:** keeps its body frame IDs. It's left unchanged and is due for removal.

### 9. Cliff sensors (deferred)
Left out of this feature (user, 2026-12-05). The room has no drop-offs yet, so worlds with stairs or
drops come first. When this comes back, the plan is:
- downward rays from `cliff_front` and `cliff_rear`, published as LaserScan;
- `sim_mcu_node` turning them into the existing, currently silent, `/mcu/cliff/*` topics.

The previous draft of this component is kept below for reference.

<details><summary>Earlier draft</summary>

The requirements answer asks for simulated cliff sensors "if possible", but they have no MJSIM ID yet
(see Open questions). If approved:
- **In `mujoco_sim_node`:** cast one downward ray each from `cliff_front` and `cliff_rear` at 20 Hz.
  Publish them as `sensor_msgs/LaserScan` on `/gz/range/cliff_front_scan` and `/gz/range/cliff_rear_scan`,
  range 0.005–0.5 m.
- **In `sim_mcu_node`:** add two subscriptions that convert them to `sensor_msgs/Range` on the existing
  `/mcu/cliff/front` and `/mcu/cliff/rear` publishers, which are declared today but never publish.
  This is additive, and with Gazebo the topics are simply absent.
- **Testing:** the room has no drop-off, so testing needs a world with a step-down. TBD.

</details>

## Hardware

None: this is simulation only, with no wiring or pins.

Hardware it relies on:
- **Jetson Orin Nano 8 GB GPU,** through the NVIDIA EGL driver (`/usr/share/glvnd/egl_vendor.d/10_nvidia.json`,
  driver 595.113 on R39.2.2). Verified on 2026-12-05.
- **PC's GTX 1050** through EGL. Verified on 2026-12-06 (task 1.1). GLFW (viewer) not yet verified.

## Timing & safety

| Item | Value | Note |
|---|---|---|
| Physics step | 2 ms (500 Hz) | Gazebo used 10 ms. MuJoCo contacts are more stable at 2 ms, and the cost is small. |
| Loop tick | 10 ms wall clock | 5 physics steps, `/clock` and due sensors per tick |
| Command latency | ≤ 10 ms + transport | from `/effort_controller/commands` to `data.ctrl` |
| Effort watchdog | 0.5 s sim time → efforts 0 | Gazebo's `forward_command_controller` holds the last command forever. This is safer and doesn't affect normal use, since `sim_mcu_node` publishes every 50 ms. |
| Falling behind | sim time slows, no steps dropped | MJSIM-5.3; warn when real-time factor < 0.95 |

**Failure modes:**
- **Physics instability** (NaN, or a MuJoCo bad-qpos/qvel/qacc warning): reset the robot to its spawn pose and log an error.
  MuJoCo itself zeroes any control above 1e10 (a warning, no reset).
  Sim time keeps increasing, so Nav2 never sees a clock jump backwards.
- **No GL context:** exit with an error (component 4).
- **Unsupported SDF geometry:** exit with an error (component 2).

**Safety requirements:**
- The safety logic under test stays in `sim_mcu_node` (forward and rear stop at 0.3 m, command
  timeouts), unchanged. So simulated tests of SR-03 behaviour are as valid as with Gazebo.
- The lidar and depth outputs feed SR-01 obstacle-detection testing.

## Testing strategy

| Req | How it's verified | Where |
|---|---|---|
| MJSIM-1.1 | Launch test: start `mujoco.launch.py` headless, check each topic's type and frame ID against the table, compare with `ros2 topic list -t` from a Gazebo run | PC and Jetson |
| MJSIM-1.1 (optical frames) | gtest: render a red box placed 1 m along each optical frame's +z; check it appears at the image centre, and that "up" in the world is towards row 0. Launch test: `tf2_echo base_link camera_infra2_optical_frame` vs infra1 gives a 50 mm baseline | PC |
| MJSIM-1.2 | pytest: set the 4 ctrl values, check each wheel's joint torque sign and order | PC |
| MJSIM-1.3, 1.4 | Manual: one launch command; teleop from the Foxglove layout and a Nav2 goal with `sim_robot.launch.py` | Jetson + Foxglove |
| MJSIM-2.1 | pytest: compare body masses and positions in the built `MjModel` with the parsed URDF (≤ 1 mm, ≤ 1 g) | PC |
| MJSIM-2.2, 2.3 | pytest, no ROS: drive straight 2 m, check sideways drift < 5 %; tank-turn 360°, check centre moves < 5 cm | PC |
| MJSIM-2.4 | pytest: drive into the 0.5 m box, check the robot stops at the box face and never overlaps it | PC |
| MJSIM-3.1, 3.2 | pytest: compare world geoms with the parsed SDF (≤ 1 cm); spawn pose check | PC |
| MJSIM-4.1, 4.2 | gtest: the robot at a known distance from a wall gives the correct lidar and sonar range (±1 cm) | PC |
| MJSIM-4.3, 4.4 | Launch test on the Jetson over SSH (no display): image size, encoding, rate; `camera_info` fx and fy | Jetson |
| MJSIM-4.5 | Launch with `enable_infra1:=false`: the topic is absent | PC |
| MJSIM-4.6 | `ros2 topic hz` on every sensor topic for 30 s | Jetson |
| MJSIM-5.1–5.3 | Log check: real-time factor ≥ 0.95 over 60 s with `sim_robot.launch.py` running; check the warning and slowdown by loading the CPU | Jetson |
| MJSIM-6.1–6.4 | `top` and `ps` RSS over 60 s for the sim processes (sim node + RSP + `sim_mcu_node`), GR3D from `tegrastats`; record under Results | Jetson |
| MJSIM-7.1–7.4 | Fresh `setup-env.sh` run on both machines; viewer on the PC; PC sim with Jetson Nav2 over Zenoh | PC + Jetson |

## Decisions

| Decision | Options considered | Choice & reason |
|---|---|---|
| Build or reuse (added 2026-12-06, after implementation) | `mujoco_ros2_control` (ros-controls); MVSim; build our own | **Built our own.** This option was not weighed at design time; it should have been. Weighed afterwards (see *Prior art*): `mujoco_ros2_control` would have covered cameras, lidar, `/clock`, odometry and a better viewer, but not mono infra stereo, render-on-demand, or a URDF + SDF model build (its converter is "experimental"). It also adds a controller manager the real robot doesn't use, and has no published Jetson CPU figures. Ours is measured within budget (task 5.4). Re-evaluate with the new URDF. |
| Physics | MuJoCo CPU; MJX; MuJoCo Warp | **MuJoCo CPU.** Warp ran 71 steps/s for one robot on the Jetson, against about 95,000 on the CPU (2026-12-05 benchmark). |
| Robot model source | Hand-written MJCF; convert the URDF offline; build from the URDF at launch | **Build from the URDF at launch with `MjSpec`.** It can't drift from `jetcar_description`, and the URDF is also the source of the sensor parameters. |
| World source | Hand-written MJCF; parse the SDF | **Parse the SDF** (boxes, cylinders, planes only). It keeps one room for both sims while Gazebo exists. |
| Language | Python; C++; Python builder + C++ node | **Python builder + C++ node** (revised 2026-12-06, user chose C++ after task 1.2). The same spike workload took 34 % of one core in Python and 15 % in C++ (RSS 350 → 286 MB). The model builder stays Python: it runs once, and `MjSpec` and pytest make it easy to write and test. |
| MuJoCo C library | Official release tarball; build from source; the pip wheel's bundled library | **The pip wheel's `libmujoco.so` and headers.** It's already installed by task 1.1 on both machines, it's the same version the Python builder uses, and it needs no second install. |
| Colour and depth rendering | Separate renders; one render | **One render** while the two optical frames share a pose: it saves a quarter of the rendering. |
| Package | Extend `jetcar_sim`; new package | **New `jetcar_mujoco`.** `jetcar_sim` is ament_cmake; a separate package makes removing Gazebo later clean. |
| Python environment | Repo `.venv`; `pip --user --break-system-packages`; dedicated venv with system site packages | **`$HOME/.venvs/jetcar-mujoco` with `--system-site-packages`.** It uses ROS's numpy 1.26 and rclpy, doesn't touch system Python, and survives moving the repo. Since the C++ revision it's needed only by the builder and for the MuJoCo library. |
| Remote image viewing (task 6.4, user 2026-12-06) | Raw only; Ethernet; compressed transports | **Compressed transports through `image_transport`,** plus documenting the limit. Raw images (about 110 Mbit/s for all four) saturate a Wi-Fi-to-Wi-Fi link; compressed ones are about 2.7 Mbit/s. Ethernet stays the user's option. |
| Where images are encoded | In the sim loop; in a separate thread | **Separate thread.** Encoding in the loop dropped the real-time factor to 0.94 on the PC with all four compressed streams; with the thread it stays at 1.000. |
| Rendering when nobody listens | Always (like Gazebo); only when subscribed | **Only when subscribed,** with `render_always` to override. It saves GPU and CPU when Foxglove's image panels are closed. |
| `robot_state_publisher` in the sim launch | Drop it (`sim_robot.launch.py` has its own); keep it | **Keep it,** matching `gazebo.launch.py`, so the sim launch on its own gives the full TF tree, for example when it runs on the PC. |
| Joint state rate | 100 Hz (Gazebo controller rate); 50 Hz | **50 Hz.** Wheel TFs are only used for display. |
| Depth `camera_info` | Copy Gazebo's remapping; publish properly | **Publish it properly.** `gazebo.launch.py` remaps the colour `camera_info` source twice, so depth probably gets no `camera_info` today. |
| Camera frame IDs | Copy Gazebo's body frames; optical frames | **Optical frames** (user, 2026-12-05), so Isaac ROS VSLAM and nvblox work without changes later. |
| Colour frame | Reuse `camera_depth_optical_frame`; add a colour optical frame to the URDF | **Add `camera_color_optical_frame`** with the RealSense driver's naming. Colour and depth then keep separate frames, as on the real camera. |
| Cliff sensors | Build now; defer | **Defer** (user, 2026-12-05) until there's a world with drops. |

## Prior art
Survey of open-source work, 2026-12-06, after implementation. Each project links to its own repo or docs;
only facts stated by each project's own docs are given.

| Project | What it covers | Gaps for Jetcar |
|---|---|---|
| [`mujoco_ros2_control`](https://github.com/ros-controls/mujoco_ros2_control) (ros-controls) | ros2_control interface wrapping MuJoCo's Simulate app. RGB-D cameras (EGL headless), 3D lidar plugin (LaserScan / PointCloud2; the rangefinder lidar is "not recommended"), IMU through ros2_control broadcasters, free-joint odometry, `/clock`, headless mode. Humble, Jazzy, Kilted, Rolling; apt binaries documented for Rolling. MuJoCo from `mujoco_vendor` (3.x). | Needs MJCF; its URDF converter is "hacky and highly experimental"; scenes, not SDF. No mono infra cameras. Render-on-demand not stated. Adds a controller manager (the real robot has none). Demos are arms and humanoids. |
| [dfki-ric fork](https://github.com/dfki-ric/mujoco_ros2_control) | Builds the MJCF from the xacro at launch (`xacro2mjcf.py`), like our builder. IMU, force-torque, pose. Humble and Jazzy. | Camera and lidar claimed but not documented. |
| [MVSim](https://github.com/MRPT/mvsim) (MRPT) | 2.5D vehicle simulator: differential, 2/3/4-wheel skid-steer, Ackermann. 2D/3D lidar, RGB and RGB-D cameras, IMU, GNSS. Headless. `apt install ros-jazzy-mvsim`, arm64 builds. URDF import tool. | Mono stereo, GPU camera rendering and CPU use not stated. 2.5D physics probably can't model drops (cliff sensors). |
| [`sdformat_mjcf`](https://pypi.org/project/sdformat-mjcf/) (Open Robotics) | Official SDF ↔ MJCF converter. | Last release 0.1.2, 2022; needs gz-math 7 / sdformat 13 bindings (Garden, not Harmonic). Our small SDF reader is the safer choice. |
| URDF → MJCF converters (`urdf2mjcf`, `urdf-to-mjcf`, `mujoco-urdf-loader`) | Standalone converters. | No mapping of URDF sensors to ROS topics, which our builder needs. |
| [Nav2 loopback sim](https://docs.ros.org/en/jazzy/p/nav2_loopback_sim), [vehicle_dynamics_sim](https://discourse.openrobotics.org/t/vehicle-dynamics-sim-accurately-and-easily-simulate-actuation-limits/51212) | Very light: no physics, or vehicle dynamics only. | No sensors, so no SLAM or VSLAM testing. |
| Isaac Sim | Full GPU simulator. | Does not run on Orin (NVIDIA forum); their setup runs it on a workstation with the Jetson running Isaac ROS. |

Sensors with no existing simulation anywhere: HC-SR04 sonar (everyone uses a few-ray lidar converted to `Range`,
as here), VL53L5CX 8×8 ToF (ROS 2 drivers exist, publishing `PointCloud2`; no simulator plugin), cliff sensors
(always a short downward ray), LD2450 radar (not searched). These stay ours to build on `RaySensor`.

## Results

Gazebo baseline, Jetson, 2026-12-05, headless with `sim_robot.launch.py` running:

| Process | CPU (% of one core) | RSS |
|---|---|---|
| Gazebo server | 50 | 930 MB |
| `parameter_bridge` + `image_bridge` | 20 | 170 MB |
| GPU (GR3D) | 0–6 % | – |

### Task 1.2 performance spike (Jetson, 2026-12-06)
A throwaway Python node (not in the repo) does all of the following, with a subscriber attached to every
topic, over rmw_zenoh:
- steps a stand-in robot in the room at 500 Hz;
- renders 4 cameras at 424×240, 15 Hz;
- casts a 360-ray lidar at 10 Hz;
- publishes everything plus `/clock` at 100 Hz.

All rates were met, and the real-time factor was 1.000. The GPU (GR3D) averaged about 3 %.

| Variant | CPU (% of one core) | RSS |
|---|---|---|
| Physics + lidar + `/clock` only (no cameras) | 12 | 341 MB |
| + render 4 cameras with `mujoco.Renderer`, no messages | 29 | 349 MB |
| + build Image messages, not published | 31 | 349 MB |
| Full (as above, published) | 34 | 349–370 MB |
| Full, shadows/reflections/skybox off | 32 | 369 MB |
| Full, low-level `mjr_render`/`mjr_readPixels`, colour + depth from one render (45 renders/s) | 35 | 348 MB |
| Same, NVIDIA `__GL_YIELD=USLEEP` | 32 | – |

**Findings:**
- **Camera rendering is about half the cost.** In the loop a render costs about 2.8–5 ms of CPU, but only
  0.8–1.4 ms in a tight benchmark loop. Nearly all of it is reading pixels back from the GPU
  (0.17 ms without the readback). The difference is most likely CPU and GPU clocks dropping between the
  bursty 15 Hz renders. The language would not change this cost.
- **The Python loop itself** (physics, rays, `/clock`, rclpy spin) is about 12 %. A C++ loop would be a few percent.
- **Building and publishing images** costs about 5 %.
- **Memory:** about 350 MB RSS. Most of it is shared libraries (MuJoCo, NVIDIA GL, rclpy, numpy), so it's
  counted again in each process.

**Against MJSIM-6** (35 % CPU and 400 MB for all sim processes, including about 10 % and 90 MB for
`sim_mcu_node` + `robot_state_publisher`), Python as-is comes to about 45 % and 440 MB. **No-go for
Python as-is** (task 1.2 threshold: ≤ 25 % for the node).

**C++ spike** (same workload, rclcpp, EGL device context, colour and depth from one render; user chose this, 2026-12-06):

| | Python | C++ |
|---|---|---|
| CPU (% of one core, 50 s average) | 34–35 | **15.4** |
| RSS | about 350 MB | **286 MB** (PSS 79 MB: 41 MB private, the rest shared libraries) |
| Rates, real-time factor | all met, 1.000 | all met, 1.000 |
| GPU (GR3D) | about 3 % | about 3 % |

With `sim_mcu_node` and `robot_state_publisher` (about 10 % and 90 MB), the estimate is about 25 % and
375 MB, inside MJSIM-6 (35 %, 400 MB). **Decision: go, with a C++ sim node.** The design above is revised
to match.


### Task 2.6 driving (PC, 2026-12-06)
Efforts made as `sim_mcu_node` makes them; no contact tuning was needed.

| Check | Result |
|---|---|
| Forward 2 m | sideways drift < 5 % (pass); reverse 1 m also passes |
| 360° tank turn | centre moved < 5 cm (pass) |
| Drive into box1 at full effort | stops at the face, penetration < 5 mm (pass) |
| Top speed at full effort (4 Nm/wheel) | MuJoCo 0.454 m/s; Gazebo 0.416 m/s (`/gz/odom`, same `sim_mcu_node` path), MuJoCo about 9 % faster |

### Phase 4 node (PC, 2026-12-06)
`mujoco_sim_node` with the full room, `ROS_DOMAIN_ID=42`, GTX 1050.

| Check | Result |
|---|---|
| Topic rates | `/clock` 100 Hz in exact 10 ms steps; `/gz/odom`, `/gz/imu`, `/joint_states` 50 Hz; `/scan` 10 Hz; sonars 5 Hz; cameras and `camera_info` 15 Hz |
| Types and frames | All 16 topics have the types and frame IDs in the output table (the side-by-side check against a Gazebo run is task 5.2) |
| Driving | `[2,2,2,2]` for 2 s: 0.44 m forward; a 3-value command is ignored with a warning |
| Watchdog | Efforts 0 at +0.51 s of sim time after the last command (0.5 s + up to 20 ms sampling); robot below 1 cm/s at +0.55 s |
| Instability | Efforts of 1e9 N·m: robot reset to spawn, error logged, `/clock` kept increasing |
| Render on demand | No image subscriber: 0 renders per 10 s; all 4 subscribed: 45 renders/s (3 per frame, colour and depth shared) |
| `enable_infra1:=false` | No infra1 topics at all |
| Real-time factor | 1.001 idle; 0.999 rendering all cameras; 0.975 with the viewer open and all cameras rendering |
| CPU starved (node + 8 busy loops pinned to one core) | Factor 0.82, then 0.50, with the warning; `/clock` advanced in 1238 steps of exactly 10 ms, none skipped |

### Task 5.2 interface parity (PC, 2026-12-06)
Recorded with `test/integration/check_parity.py`, each simulator launched on its own (`gazebo.launch.py` or
`mujoco.launch.py`, headless), driving through `sim_mcu_node`.

| Difference | Gazebo | MuJoCo | Intended? |
|---|---|---|---|
| Camera image and `camera_info` frame IDs | `camera_binoc` | `camera_{color,depth,infra1,infra2}_optical_frame` | Yes (MJSIM-1.1, Isaac VSLAM) |
| `/camera/camera/depth/camera_info` | absent | published | Yes |
| Infra1/2 images and `camera_info` | topics exist, no messages | published | Yes (MJSIM-4.3) |
| `/controller_manager/*`, `/dynamic_joint_states`, `/diagnostics`, `*/transition_event` | present | absent | Yes: no ros2_control in MuJoCo |
| `/model/jetcar/sensor/*/{compressed,compressedDepth,theora,zstd}` | present (image_bridge transports) | absent | Yes: nothing uses them, including the Foxglove layout |
| `/joint_states` frame ID | `base_link` | was empty | No: fixed to `base_link` |

All other topics (`/clock`, `/scan`, `/gz/odom`, `/gz/imu`, `/gz/range/*`, `/joint_states`, `/mcu/*`, `/tf`,
`/tf_static`, `/robot_description`, `/esc_telemetry`) have the same types and frame IDs.

Driving through `sim_mcu_node` (`/cmd_vel_manual`):

| Command | Gazebo | MuJoCo |
|---|---|---|
| Turn in place, wz 0.5 rad/s for 4 s | 0.86 rad/s, drifted 0.12 m | 1.19 rad/s, drifted 0.01 m |
| Forward, vx 0.3 m/s for 3 s | 0.089 m/s | 0.128 m/s |

### Task 5.3 headless sensors (Jetson, 2026-12-06)
`mujoco.launch.py headless:=true` over SSH (no display), `ROS_DOMAIN_ID=42`, one subscriber on every topic for 30 s.
Every sensor topic was within 1 % of nominal: `/clock` 100 Hz; `/gz/odom`, `/gz/imu`, `/joint_states` 50 Hz;
`/scan` 10 Hz; sonars 5 Hz; all 4 images and `camera_info` 15 Hz. Images 424×240: `rgb8`, `32FC1`, `mono8`, `mono8`.
Rendering on "NVIDIA Tegra Orin (nvgpu)/integrated"; `tegrastats` GR3D 0 % with no image subscriber, 3–14 % while rendering.
Real-time factor 0.997–1.001. (This SSH session used the default RMW; task 5.4 ran with Zenoh.)

### Task 5.4 resource budget (Jetson, 2026-12-06)
`mujoco.launch.py headless:=true` plus `sim_robot.launch.py` (Nav2, SLAM, EKF, HMI, foxglove_bridge), with
`rmw_zenoh_cpp`, as used day to day. A plain image subscriber stood in for the Foxglove image panel (it causes the
same rendering). CPU averaged over 60 s from `/proc`; "sim" = the processes `mujoco.launch.py` starts
(`sim_robot.launch.py`'s own `robot_state_publisher`, 3.9 %, belongs to the stack, not the sim).

| | CPU (% of one core) | RSS | PSS | Real-time factor | GR3D |
|---|---|---|---|---|---|
| Gazebo + bridges (baseline above) | ~70 | ~1.1 GB | – | – | 0–6 % |
| MuJoCo, colour image subscribed | **25.1** (sim node 14.9, `sim_mcu_node` 5.6, RSP 4.6) | **240 MB** | 125 MB | 1.000 | avg 0.9 %, max 4 % |
| MuJoCo, all 4 image streams subscribed | **34.6** (sim node 24.3, `sim_mcu_node` 5.7, RSP 4.6) | 246 MB | 129 MB | 0.992–0.997 | avg 5.4 %, max 9 % |

Both meet MJSIM-6 (≤ 35 %, ≤ 400 MB, real-time factor ≥ 0.95), the all-streams case only just. The rest of the stack
for reference (5 s sample): foxglove_bridge 12 %, EKF 7 %, controller_server 7 %, slam_toolbox 7 %, planner 3 %.

### Task 5.5 Foxglove (Jetson, user, 2026-12-06)
With the 5.4 setup, the user confirmed in Foxglove: teleop drives the robot, the camera panels show images, and
Nav2 works, with no changes to `sim_robot.launch.py`, the Nav2 parameters or the Foxglove layout.

### Task 6.1 distributed run (PC sim + Jetson stack, 2026-12-06)
`mujoco.launch.py headless:=false` on the PC (viewer open, real-time factor 1.000 throughout),
`sim_robot.launch.py` on the Jetson, Zenoh routers. **Both machines are on Wi-Fi** (Jetson: 5 GHz, 80 MHz
channel; PC: `wlo1`), through the same access point.

| Measured on the Jetson | `/clock` (100 Hz) | `/gz/odom` (50 Hz) | `/scan` (10 Hz) | images (15 Hz) |
|---|---|---|---|---|
| Colour only (a Foxglove panel) | 62-70 Hz | 31-34 Hz | 6-7 Hz | – |
| All 4 image streams | 30-36 Hz | 15-18 Hz | 3-4 Hz | 4-6 Hz |

- The sim kept real time, so the loss is in transport: raw images are about 37 Mbit/s for colour and 110 Mbit/s
  for all four streams, and every packet crosses the Wi-Fi twice (PC → access point → Jetson). When the link
  saturates, every topic loses messages, `/clock` included.
- A Foxglove panel on the PC, connected to the Jetson's bridge, doubles the colour traffic: PC → Jetson → PC.
- Teleop from the Jetson reached the PC's sim (odometry moved); the viewer showed the robot.
- The README (steps 5 and 6) already noted that video needs Ethernet. Not ticked: see the open question.

### Task 6.2 fresh venv (PC, 2026-12-06)
Moved `~/.venvs/jetcar-mujoco` aside, re-ran `scripts/setup-mujoco-venv.sh` (no `sudo` needed, all apt packages
present): MuJoCo 4.1.0, system numpy 1.26.4, EGL on the GTX 1050. Then a clean rebuild of `jetcar_mujoco`, all
52 tests pass, and `mujoco.launch.py` runs (real-time factor 1.001). `setup-env.sh` itself, which calls the venv
script but also runs `sudo apt` for many packages, was not re-run end to end.

### Task 6.4 compressed images and 6.1 re-run (2026-12-06)
- **PC, all 4 compressed streams subscribed:** 15.0 Hz each. Colour JPEG 8.0 kB/frame (0.95 Mbit/s), infra JPEG
  6.4 kB (0.76 Mbit/s each), depth PNG 1.9 kB (0.23 Mbit/s): about 2.7 Mbit/s in all, against about 110 Mbit/s raw.
  Encoding in the sim loop first cut the real-time factor to 0.94 and frames to 13.8 Hz; after moving image
  publishing to its own thread it stays at 0.995–1.000 with no frames dropped. Raw streams unchanged (all topics at nominal rate).
- **6.1 re-run over Wi-Fi** (PC sim with viewer, Jetson stack): with all 4 compressed streams subscribed on the
  Jetson, every topic arrives at its nominal rate there: `/clock` 99.8 Hz, `/gz/odom` and `/gz/imu` 49.9 Hz,
  `/scan` 10.0 Hz, sonar 5.0 Hz, images 15.0 Hz. The PC held a real-time factor of 0.995–1.000.
- **Jetson CPU cost of compression** (sim node only, colour camera subscribed, 30 s): raw 10.5 % of a core and
  179 MB RSS; JPEG 14.0 % and 190 MB. So compressing on the Jetson costs about 3.5 % of a core per stream.

## Open questions
- [x] **REQ-050:** approved and added to section 1 of specs/requirements.md (user, 2026-12-05).
- [x] **Cliff sensors:** deferred until the sim has worlds with stairs or drops (user, 2026-12-05). See component 9.
- [x] **Camera frame IDs:** optical frames from the start, for Isaac VSLAM (user, 2026-12-05). MJSIM-1.1 updated; see components 4 and 8.
- [ ] Real D435 colour-sensor offset from the depth origin, for `camera_color_frame` (component 8). Use 0 for now; take the real value from the D435 datasheet or the RealSense driver's TF when the camera is connected.
- [ ] For later VSLAM work, not this feature: `sim_robot.launch.py` sets Isaac VSLAM `input_imu_frame_rate: 200`, but the sim IMU, like Gazebo's, runs at 50 Hz.
- [x] Does `mujoco` 4.1 install and run against the system numpy 1.26? Yes (task 1.1): the venv pins numpy to the system 1.26.4. Checked in task 1.
- [x] Gazebo's `OdometryPublisher`: is the pose relative to the world or to the spawn pose, and is the twist in the body frame? Answered in task 5.2: both simulators report the pose at the origin with z ≈ 0 once the robot rests at spawn, and the twist in the body frame (vx > 0, vy ≈ 0 while driving forward at any heading). Gazebo's z is always 0 (2-D odometry); MuJoCo's is the true height, which stays within 1 mm of 0 on the flat floor.
- [x] PC rendering: the GTX 1050 renders through EGL (tasks 3.4 and 4.2).
- [x] **Low-speed driving differs from Gazebo** (task 5.2): with the same `sim_mcu_node` efforts, MuJoCo drives about 40 % faster at low commands (see *Results*). No tuning: physics parity with Gazebo isn't required, and the robot will move to a different URDF later (user, 2026-12-06).
- [x] **Distributed run over Wi-Fi (task 6.1):** **(b) + (c)** chosen (user, 2026-12-06): compressed transports (task 6.4) and the limit documented in the README; Ethernet if the user wants it later. Original note: raw camera images saturate a Wi-Fi-to-Wi-Fi link, and then every topic loses messages. Options were: (a) use Ethernet on at least one machine and re-run 6.1; (b) also publish compressed images (JPEG/PNG through `image_transport`, as Gazebo's image bridge did) for remote viewing; (c) document distributed mode as "cameras off or one camera" and recommend running the sim on the Jetson, which the 5.4 budget now allows.
