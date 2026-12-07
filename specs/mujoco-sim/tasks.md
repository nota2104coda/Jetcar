# MuJoCo simulation — Tasks

Status: APPROVED (user, 2026-12-06: "complete phase 1"). All tasks done 2026-12-06.
Design: [specs/mujoco-sim/design.md](design.md)

Work happens on the PC first, with no ROS needed for phases 2–3. The Jetson is used for the
performance checks (task 1.2 and phase 5). Gazebo stays untouched throughout.

## Phase 1: Environment and go/no-go

- [x] 1.1 Create the MuJoCo venv on both machines, and add it to the setup script
  - Files: `scripts/setup-env.sh`
  - Steps:
    1. Create `$HOME/.venvs/jetcar-mujoco` with `--system-site-packages`.
    2. `pip install mujoco`, constrained to the system numpy version.
    3. Run the same steps on the PC and the Jetson.
  - Done when: on both machines, `~/.venvs/jetcar-mujoco/bin/python -c "import mujoco, numpy, rclpy"`
    works and numpy is still 1.26. On the Jetson, an EGL render reports "NVIDIA Tegra Orin". The
    throwaway `~/mjtest` venv on the Jetson is deleted.
  - Verify on: build (PC + Jetson)
  - Requirements: MJSIM-7.1, MJSIM-7.4

- [x] 1.2 Performance spike: can Python publish the sim's data within the budget?
  - Files: `scratchpad` only (throwaway script, not committed)
  - Steps: on the Jetson, write a script that:
    - steps a trivial MuJoCo model at 500 Hz;
    - renders 4 cameras at 424×240, 15 Hz each;
    - publishes them as `sensor_msgs/Image` through rclpy, with a subscriber attached;
    - publishes a 360-ray LaserScan at 10 Hz and `/clock` at 100 Hz.
  - Done when: CPU and RSS of the script are measured over 60 s and written into design.md under
    *Results*, together with a decision:
    - **Go:** Python, if it uses ≤ 25 % of one core. MJSIM-6.1 allows 35 % for all sim processes, and `sim_mcu_node` plus `robot_state_publisher` took about 10 % with Gazebo.
    - **No-go:** C++. Then update design.md first and tell the user, before phase 2.
  - Verify on: sim (Jetson)
  - Requirements: MJSIM-6.1, MJSIM-6.2

## Phase 2: Robot and world model (Python builder, no ROS)

Revised 2026-12-06 for the design's C++ split: phase 2 is the Python model builder; phases 3–4 are the C++ node.

- [x] 2.1 Create the `jetcar_mujoco` package skeleton (C++ and Python)
  - Files: `src/jetcar_mujoco/` (`package.xml`, `CMakeLists.txt` with `ament_cmake_python`, `jetcar_mujoco/__init__.py`,
    `src/sim_node.cpp` placeholder, `config/mujoco_sim.yaml`, `test/`)
  - Steps: `CMakeLists.txt` finds MuJoCo's headers and `libmujoco.so` in the venv's `mujoco` package (`JETCAR_MUJOCO_VENV`,
    default `$HOME/.venvs/jetcar-mujoco`), sets an RPATH, and fails clearly if it's missing. The placeholder node prints the
    MuJoCo version.
  - Done when: `colcon build --packages-select jetcar_mujoco` succeeds on the PC and the Jetson; the placeholder node prints
    MuJoCo 4.1.0; `colcon test` runs an empty pytest and an empty gtest.
  - Verify on: build (PC + Jetson)
  - Requirements: MJSIM-1, MJSIM-7.1

- [x] 2.2 Add the colour optical frame to the URDF
  - Files: `src/jetcar_description/urdf/jetcar.urdf.xacro`
  - Change: add `camera_color_frame` (child of `camera_link`, offset 0) and `camera_color_optical_frame`
    (`rpy = -1.5708 0 -1.5708`), outside the `sim_mode` block.
  - Done when: `xacro` output contains both links, and `check_urdf` passes. Gazebo still launches and
    spawns the robot, as a regression check.
  - Verify on: build
  - Requirements: MJSIM-1.1, MJSIM-2.1

- [x] 2.3 Build the robot model from the URDF
  - Files: `src/jetcar_mujoco/jetcar_mujoco/model_builder.py`, `test/test_model.py`
  - Steps:
    - Run `xacro` with `sim_mode:=true`, strip the `<gazebo>` and `<ros2_control>` elements, and insert
      the `<mujoco><compiler .../>` element.
    - Load the result with `MjSpec`, then add:
      - a free joint and the spawn pose;
      - 4 motor actuators in the order fr, fl, rr, rl;
      - wheel damping, frictionloss and `mu`;
      - collision and visual geom settings, with robot geoms in group 3;
      - sites for the lidar, sonars and IMU, and cameras on the 4 optical-frame bodies (`quat = 0 1 0 0`,
        `fovy` from the horizontal FOV).
    - Read the sensor parameters from the `<sensor>` elements into a typed structure.
  - Done when the pytests pass:
    - **Mass and dimension check:** body masses, wheel positions and sensor-frame positions match the
      URDF (≤ 1 mm, ≤ 1 g).
    - **Actuator order check:** `ctrl[i]` drives the expected joint.
    - **Sensor parameters:** the parsed values equal the URDF's, e.g. lidar 360 samples, 10 Hz, 0.1–12 m.
    - **Cameras:** each camera's frame looks along its optical body's +z (checked from the compiled model's
      camera orientation), and `fovy` is 42.5° ± 0.1°.
  - Verify on: unit test
  - Requirements: MJSIM-1.1, MJSIM-1.2, MJSIM-2.1, MJSIM-4.1, MJSIM-4.2, MJSIM-4.3

- [x] 2.4 Build the world from the SDF
  - Files: `src/jetcar_mujoco/jetcar_mujoco/sdf_world.py`, `test/test_world.py`
  - Steps: parse the static models' box, cylinder and plane geoms, poses, diffuse colours, and the
    directional light. Raise an error naming any other geometry type.
  - Done when the pytests pass:
    - the 4 walls, the box and the cylinder match the SDF (≤ 1 cm);
    - the robot spawns at (0, 0, 0.1);
    - a test SDF with a mesh is rejected with a clear error.
  - Verify on: unit test
  - Requirements: MJSIM-3.1, MJSIM-3.2

- [x] 2.5 Write the model files: `build_model.py`
  - Files: `src/jetcar_mujoco/jetcar_mujoco/build_model.py`, `test/test_build_model.py`
  - Steps: `python -m jetcar_mujoco.build_model --out <dir> [--world <sdf>]` writes `model.xml` (`MjSpec.to_xml()`)
    and `sensors.yaml` (sensor parameters plus MuJoCo site and camera names). Exit non-zero with the reason on failure.
  - Done when the pytests pass: the written `model.xml` loads with `MjModel.from_xml_path` and has the same body,
    geom, actuator, site and camera counts as the in-memory model; `sensors.yaml` round-trips to the same values;
    a bad world path gives a non-zero exit and a readable message.
  - Verify on: unit test
  - Requirements: MJSIM-1.3, MJSIM-2.1, MJSIM-3.1

- [x] 2.6 Check driving behaviour and tune contacts
  - Files: `test/test_driving.py`. If tuning is needed, the contact or friction settings in `model_builder.py`.
  - Steps: load the built model, apply efforts the way `sim_mcu_node` does (5 Nm scale) and step it with no ROS.
    (Physics is the same MuJoCo library in Python and C++, so this tests the C++ node's physics too.)
  - Done when the pytests pass:
    - forward 2 m: sideways drift < 5 %;
    - 360° tank turn: centre moves < 5 cm;
    - drive into the box: the robot stops at its face, and robot and box geoms never overlap by more than 5 mm.

    Also record top speed at full effort next to Gazebo's, from a `/gz/odom` recording, in design.md
    *Results* for reference.
  - Verify on: unit test
  - Requirements: MJSIM-2.2, MJSIM-2.3, MJSIM-2.4

## Phase 3: C++ sensors (no ROS publishing)

- [x] 3.1 Load the model files and run physics in C++
  - Files: `src/jetcar_mujoco/src/model_loader.{hpp,cpp}` (loads `model.xml` and parses `sensors.yaml` with yaml-cpp),
    `test/test_model_loader.cpp` (gtest)
  - Done when the gtests pass: a model built by 2.5 loads; the sensor config matches `sensors.yaml`; 1 s of stepping
    with zero efforts leaves the robot at rest on the floor (z change < 1 mm).
  - Verify on: unit test
  - Requirements: MJSIM-1.3, MJSIM-2.1

- [x] 3.2 Ray sensors: lidar and sonars
  - Files: `src/jetcar_mujoco/src/ray_sensors.{hpp,cpp}`, `test/test_ray_sensors.cpp` (gtest)
  - Steps: cast with `mj_multiRay` from the lidar and sonar sites, excluding geom group 3. Angle increment
    `(max − min)/(samples − 1)`; out of range gives +inf. Fill a `sensor_msgs::msg::LaserScan` (no publishing yet).
  - Done when the gtests pass:
    - with the robot 1.00 m from a wall, the lidar beam facing it reads 1.00 ± 0.01 m (allowing for the
      lidar's −90° yaw), and so does the front sonar;
    - no ray ever hits the robot's own body;
    - an empty direction reads +inf.
  - Verify on: unit test
  - Requirements: MJSIM-4.1, MJSIM-4.2

- [x] 3.3 IMU, odometry and joint-state readers
  - Files: `src/jetcar_mujoco/src/state_sensors.{hpp,cpp}`, `test/test_state_sensors.cpp` (gtest)
  - Steps: fill `Imu` (world orientation, gyro, accelerometer at `imu_link`), `Odometry` (ground-truth pose, twist in
    the body frame) and `JointState` (wheel position, velocity, effort) messages.
  - Done when the gtests pass:
    - at rest, the accelerometer reads +9.81 m/s² on z (±0.05);
    - during a tank turn, the gyro z matches the base's yaw rate;
    - odometry twist x is positive when driving forward.
  - Verify on: unit test
  - Requirements: MJSIM-1.1, MJSIM-4.2

- [x] 3.4 EGL context and camera renderer
  - Files: `src/jetcar_mujoco/src/egl_context.{hpp,cpp}`, `src/camera_renderer.{hpp,cpp}`, `test/test_cameras.cpp` (gtest)
  - Steps:
    - EGL context on the first EGL device that initialises, no vendor named (as in the task 1.2 spike).
    - Offscreen rendering; colour and depth from one render when their optical frames share a pose (checked at
      start-up), else separate renders.
    - Fill `Image` messages: `rgb8`, `32FC1` metres (linearised depth), `mono8`; flip rows. Build `camera_info` from the FOV.
  - Done when the gtests pass, headless:
    - **Orientation:** a red marker 1 m along each optical frame's +z appears at the image centre ±2 px.
      A marker above the camera appears in the top half, and one to the right in the right half.
    - **Depth:** depth to a wall 1.00 m ahead reads 1.00 ± 0.01 m.
    - **Intrinsics:** `camera_info` gives fx = fy ≈ 308.55 and a centred principal point.
    - **Stereo baseline:** infra1 and infra2 optical frames are 50 mm apart.
  - Verify on: unit test (PC, then Jetson)
  - Requirements: MJSIM-1.1, MJSIM-4.3, MJSIM-4.4

## Phase 4: C++ ROS node

- [x] 4.1 Sim node core: loop, clock, effort input with watchdog, state topics
  - Files: `src/jetcar_mujoco/src/sim_node.cpp`, `config/mujoco_sim.yaml`
  - Steps:
    - A 10 ms wall-clock loop: `spin_some`, then 5 physics steps.
    - `/effort_controller/commands` input:
      - reject messages that don't have exactly 4 values;
      - after 0.5 s of sim time with no command, set efforts to 0.
    - Publish `/clock` (100 Hz), `/gz/odom` (50 Hz), `/gz/imu` (50 Hz) and `/joint_states` (50 Hz), with
      the design's frame IDs.
    - Reset to spawn on physics instability.
  - Done when:
    - `ros2 run jetcar_mujoco mujoco_sim_node --ros-args -p model_dir:=<dir>` starts, and the four topics publish at their rates;
    - publishing `[2,2,2,2]` on `/effort_controller/commands` moves `/gz/odom` forward;
    - stopping the publisher stops the robot within 0.5 s of sim time (watchdog check).
  - Verify on: sim (PC)
  - Requirements: MJSIM-1.1, MJSIM-1.2, MJSIM-5.1, MJSIM-4.2

- [x] 4.2 Publish ray sensors and cameras from the node
  - Files: `sim_node.cpp`
  - Steps:
    - Publish `/scan` (10 Hz), `/gz/range/front_scan` and `/gz/range/rear_scan` (5 Hz).
    - Publish the 4 camera image topics and their `camera_info` (15 Hz), rendering only while a topic has subscribers.
    - Add the `render_always` parameter and the `enable_depth`, `enable_infra1` and `enable_infra2` parameters.
  - Done when:
    - every topic in the design's output table exists with the right type and frame ID;
    - with `enable_infra1:=false`, the infra1 topics are absent;
    - with no subscriber, the render count stays 0, checked with a debug counter.
  - Verify on: sim (PC)
  - Requirements: MJSIM-1.1, MJSIM-4.1, MJSIM-4.2, MJSIM-4.3, MJSIM-4.5

- [x] 4.3 Real-time factor: measuring and falling behind
  - Files: `sim_node.cpp`
  - Steps: measure the real-time factor over a 10 s window and log it every 10 s. Warn when it's below
    0.95. Never drop physics steps.
  - Done when:
    - the log shows a real-time factor of about 1.0 on the PC;
    - with the CPU artificially loaded (`stress-ng`, or a `cpu_hog` parameter in a test), the real-time
      factor drops, the warning appears, and `/clock` still increases at 2 ms steps with no gaps or jumps.
  - Verify on: sim (PC)
  - Requirements: MJSIM-5.2, MJSIM-5.3

- [x] 4.4 Optional viewer
  - Files: `src/jetcar_mujoco/src/viewer.{hpp,cpp}`, `sim_node.cpp`
  - Steps: when `headless` is false, open a GLFW window (1280×720), draw the free camera at 30 Hz, with mouse
    orbit, pan and zoom. The window's context also renders the offscreen cameras. Closing it leaves the sim running headless.
  - Done when: on the PC with a display, a viewer window shows the robot in the room and follows it
    during teleop, while the camera topics still publish.
  - Verify on: sim (PC, **user checks the window**)
  - Requirements: MJSIM-7.2
  - Verified 2026-12-06 by a screenshot on the PC: the window shows the robot in the room and follows it while
    it turns. The user waived the hands-on check of the mouse controls.

## Phase 5: Launch and integration

- [x] 5.1 Launch file
  - Files: `src/jetcar_mujoco/launch/mujoco.launch.py`
  - Steps:
    - Arguments: `headless` (default true when there's no `DISPLAY`), `enable_depth`, `enable_infra1`,
      `enable_infra2` and `world`.
    - Run the builder first with the venv's python (`-m jetcar_mujoco.build_model --out <dir>`); start
      `mujoco_sim_node` with `model_dir:=<dir>` when it exits successfully; stop the launch with its error otherwise.
      Fail with a clear message if the venv is missing.
    - Start `robot_state_publisher` and `sim_mcu_node`, with the same parameters as `gazebo.launch.py`.
  - Done when:
    - `ros2 launch jetcar_mujoco mujoco.launch.py` starts all three nodes on the PC;
    - `/mcu/odom` and `/mcu/imu` publish;
    - publishing `/cmd_vel_manual` with `/stop_button` false and `/auto_mode_button` false drives the robot.
  - Verify on: sim (PC)
  - Requirements: MJSIM-1.3, MJSIM-1.2

- [x] 5.2 Interface parity with Gazebo
  - Files: `test/integration/check_parity.py`; findings go into design.md
  - Steps: run Gazebo and MuJoCo one after the other. Diff `ros2 topic list -t` and each topic's
    `frame_id`; the camera optical frames are the expected difference. Compare the `/gz/odom` convention
    at spawn: pose origin and twist frame (design open question).
  - Done when: the only differences are the intended ones (camera frames, depth `camera_info` now present),
    listed in design.md, and the odometry open question is answered.
  - Verify on: sim (PC)
  - Requirements: MJSIM-1.1

- [x] 5.3 Headless on the Jetson: sensor rates and cameras
  - Files: none (test only)
  - Steps: over SSH with no display, run `mujoco.launch.py` and check `ros2 topic hz` for 30 s on every
    sensor topic. Check image size and encoding.
  - Done when:
    - every rate is within 10 % of nominal;
    - the images are 424×240 with the right encodings;
    - `tegrastats` GR3D > 0 while an image topic is subscribed.
  - Verify on: sim (Jetson)
  - Requirements: MJSIM-4.3, MJSIM-4.4, MJSIM-4.6, MJSIM-6.3, MJSIM-7.1

- [x] 5.4 Full stack on the Jetson: real-time factor and resource budget
  - Files: `specs/mujoco-sim/design.md` (*Results*)
  - Steps: run `mujoco.launch.py headless:=true` plus `sim_robot.launch.py` on the Jetson, with the
    Foxglove colour image panel open. Measure for 60 s:
    - CPU and RSS of the sim processes, using `top` and `ps`;
    - real-time factor from the log;
    - `tegrastats` GR3D.
  - Done when the results are recorded next to the Gazebo baseline, and they show:
    - CPU ≤ 35 % of one core;
    - RSS ≤ 400 MB;
    - real-time factor ≥ 0.95.

    If a target is missed, record by how much, and propose a fix to the user before going on.
  - Verify on: sim (Jetson)
  - Requirements: MJSIM-5.2, MJSIM-6.1, MJSIM-6.2, MJSIM-6.3, MJSIM-6.4

- [x] 5.5 Teleop and Nav2 from Foxglove
  - Files: none
  - Steps: with the 5.4 setup, use the existing Foxglove layout:
    - drive with the teleop buttons;
    - check that the colour, depth and infra camera panels show images, the right way up;
    - set a Nav2 goal in the 3D panel.
  - Done when: the robot drives under teleop, and Nav2 reaches a goal across the room, with no changes to
    `sim_robot.launch.py`, Nav2 parameters or the Foxglove layout.
  - Verify on: sim (Jetson + Foxglove, **user**)
  - Requirements: MJSIM-1.4, MJSIM-4.3

## Phase 6: Both machines and docs

- [x] 6.1 Distributed run: MuJoCo on the PC, Nav2 on the Jetson
  - Files: none
  - Steps: run `mujoco.launch.py` on the PC with the viewer, and `sim_robot.launch.py` on the Jetson,
    through the Zenoh routers.
  - Done when: the Jetson receives `/clock`, `/scan` and the images at their rates, and teleop from
    Foxglove moves the robot in the PC's viewer.
  - Verify on: sim (PC + Jetson, **user checks the viewer**)
  - Requirements: MJSIM-7.2, MJSIM-7.3
  - Result 2026-12-06: over Wi-Fi, raw images cut every topic to 30–70 % of its rate. The user chose compressed
    images plus documenting the limit (task 6.4). Re-run with compressed images: every topic at its nominal rate
    on the Jetson. Teleop from the Jetson moved the PC's robot. The user waived the viewer check (as for 4.4).

- [x] 6.4 Compressed images for remote viewing (added 2026-12-06, user)
  - Files: `src/jetcar_mujoco/src/sim_node.cpp`, `CMakeLists.txt`, `package.xml`, `README.md`, `design.md`
  - Steps: publish the camera images through `image_transport`, so `/compressed`, `/compressedDepth`, `/theora`
    and `/zstd` appear next to each raw topic, as with Gazebo's image bridge. Count subscribers on any transport
    for render-on-demand. Publish images from a separate thread so encoding never delays physics. Document the
    Wi-Fi limit and the compressed topics in the README.
  - Done when: all 4 compressed streams reach 15 Hz with the real-time factor ≥ 0.99, raw streams are unchanged,
    and 6.1 passes over Wi-Fi with compressed images.
  - Verify on: sim (PC, Jetson)
  - Requirements: MJSIM-4.3, MJSIM-6.3, MJSIM-7.3

- [x] 6.2 Fresh-setup check of `setup-env.sh`
  - Files: `scripts/setup-env.sh`, `scripts/setup-mujoco-venv.sh` (fixes only)
  - Steps: remove `~/.venvs/jetcar-mujoco` on one machine, re-run `scripts/setup-mujoco-venv.sh`, then
    build and launch.
  - Done when: the sim builds and launches with no manual steps.
  - Verify on: build (PC or Jetson)
  - Requirements: MJSIM-7.4

- [x] 6.3 Documentation
  - Files: `README.md` (sections 5 and 6), `specs/architecture.md` (package diagram)
  - Steps: add the MuJoCo launch option next to Gazebo; add `jetcar_mujoco` to the architecture diagram.
  - Done when: the README commands work as written on both machines; set design.md *Status* to IMPLEMENTED.
  - Verify on: build
  - Requirements: MJSIM-7, MJSIM-6.4

## Requirement coverage

All MJSIM requirements appear in at least one task:

| Requirement | Tasks |
|---|---|
| MJSIM-1 | 2.1, 2.2, 2.3, 2.5, 3.1, 3.3, 3.4, 4.1, 4.2, 5.1, 5.2, 5.5 |
| MJSIM-2 | 2.2, 2.3, 2.5, 2.6, 3.1 |
| MJSIM-3 | 2.4, 2.5 |
| MJSIM-4 | 2.3, 3.2, 3.3, 3.4, 4.1, 4.2, 5.3, 5.5, 6.4 |
| MJSIM-5 | 4.1, 4.3, 5.4 |
| MJSIM-6 | 1.2, 5.3, 5.4, 6.3 |
| MJSIM-7 | 1.1, 2.1, 4.4, 5.3, 6.1, 6.2, 6.3, 6.4 |
