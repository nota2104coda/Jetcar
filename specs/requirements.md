# Jetcar — Requirements

The single source of *what* the robot must do: whole project, safety, and every feature.
*How* each feature is built lives in `specs/<feature>/design.md`, and the steps in `specs/<feature>/tasks.md`.

| Section | IDs |
|---|---|
| [1. Project](#1-project) | `REQ-xxx` |
| [2. Safety](#2-safety) | `SR-xx` (hazard analysis: [docs/safety_analysis.md](../docs/safety_analysis.md)) |
| [3. Roomba 0.1](#3-roomba-01) | `ROOMBA-x` |
| [4. MuJoCo simulation](#4-mujoco-simulation) | `MJSIM-x` |

---

## 1. Project

A robot with vSLAM and navigation. It has 4-wheel drive and no steering, so it uses 4 independent
motors to do tank turns. It uses its RealSense D435 camera and YOLO to see and identify objects.

### Mission
- **REQ-001 Find and approach an object.** When the user asks the robot to navigate to an object (e.g. "the red football"), it shall scan the room, identify where the object is, do SLAM, navigate to it, and stop at a safe distance.
- **REQ-002 Pass under or around overhangs.** If the path goes under a chair or similar, the robot shall judge the clearance height and go under or around.
- **REQ-003 Track moving targets.** If the target object moves, the robot shall keep tracking and following it.
- **REQ-004 Avoid objects that appear in the path.** During any movement, the robot shall use the camera and YOLO to identify objects in or entering its path (e.g. a blue ball rolled across it), mark them in the SLAM costmap, and avoid colliding with them.
- **REQ-005 Avoid humans.** The robot shall use the LD2450 human-detecting radar to avoid colliding with people.

### User interface
- **REQ-010 Network UI.** User input shall be via a web page or Foxglove, served from the Jetson Orin Nano and reachable from a laptop or phone on the same home Wi-Fi.
- **REQ-011 Mode select.** The user shall be able to select manual or auto control.
- **REQ-012 Manual controls.** In manual mode, there shall be buttons for forward, back, turn left and turn right.
- **REQ-013 Auto target entry.** In auto mode, there shall be a text box to enter the name of the target object.
- **REQ-014 Emergency stop.** A red STOP button shall stop the motors immediately.

### System partitioning
- **REQ-020 Realtime safety layer on MCU.** The MCU (Pi Pico W / ESP32-S3-Pico) works in realtime and ensures basic collision avoidance and safety checks.
- **REQ-021 MCU supervises the Jetson.** The MCU shall monitor the commands from the non-realtime ROS 2 computer (Jetson Orin Nano) and stop the motors if they time out.
- **REQ-022 Jetson does perception and navigation.** The Jetson shall process sensor inputs, do SLAM and navigation, and send motion commands to the MCU.
- **REQ-023 MCU arbitrates commands.** The MCU shall arbitrate Jetson commands against its own collision logic from sonar, cliff sensors and the human radar.

### Sensor allocation
- **REQ-030** Read by both Jetson and MCU: I2C sensors such as the MPU6050 IMU and the VL53L5CX 8x8 ToF sensor.
- **REQ-031** Read by the Jetson only: LD06 lidar, RealSense camera.
- **REQ-032** Read by the MCU and shared with the Jetson: front and rear cliff sensors, rear HC-SR04 sonar, LD2450 human-sensing radar.

### Power management
- **REQ-040 Power management.** The robot shall start up and shut down from a single user switch, without corrupting the Jetson's storage, and return to its charger when switched off or low on battery.

### Simulation
- **REQ-050 Simulation.** The robot software shall be testable in simulation, without the physical robot, through the same ROS 2 interfaces as the real robot, on the PC or the Jetson.

---

## 2. Safety

Derived from the hazard analysis in [docs/safety_analysis.md](../docs/safety_analysis.md) (ISO 21448 / ISO 26262 approach).

- **SR-01** The system shall detect obstacles > 10 cm within 2 m.
- **SR-02** The system shall initiate braking within 100 ms of a confirmed collision trajectory.
- **SR-03** The MCU safety layer shall override Jetson commands if cliff sensors or sonar detect immediate danger.
- **SR-04 Battery protection.** The battery wiring shall be fused at the battery, and the system shall never deeply discharge the battery. (Added 2026-11-29 for the Roomba platform; not yet in the hazard analysis.)

---

## 3. Roomba 0.1

Status: DRAFT            <!-- change to APPROVED once reviewed -->
Design: [roomba-0.1/design.md](roomba-0.1/design.md) · Tasks: [roomba-0.1/tasks.md](roomba-0.1/tasks.md)

> First draft, written by Claude from the existing repo (pin map `ROOMBA_MCU_ESP32S3_40PIN`,
> Roomba power circuit in specs/architecture.md, wiring `docs/designs/wiring/wiring-Roomba-Jetson-esp32.fzz`,
> and docs/remote_launch_guide.md). Please correct anything wrong and answer the open questions.

### Goal
Move the Jetcar software stack (Jetson Orin Nano + ESP32-S3-Pico + ROS 2) onto an iRobot Roomba
(600 series, e.g. 690) base. The Roomba replaces the 4WD chassis, its motors and motor driver:
it provides the drive wheels, wheel encoders, bumpers, cliff sensors and battery.
The Jetson and MCU keep their existing roles (navigation on the Jetson, realtime safety on the MCU).

### Scope
**In scope**
- Powering the Jetson and ESP32-S3-Pico from the Roomba battery
- ESP32-S3-Pico controlling the Roomba through its Open Interface (OI) serial port
- Bridging Roomba sensors and odometry to ROS 2 through the existing MCU ↔ Jetson MAVLink link
- MCU safety layer (timeouts, bumper/cliff stop) on the Roomba platform
- Teleop from Foxglove on the Roomba
- Wake/shutdown switch: starting the Jetson and Roomba, and shutting them down cleanly
- Handing the Roomba back to its own firmware to return to the dock and charge (OI Seek Dock / Passive)
- Battery protection: fused battery tap, low-battery shutdown, standby drain

**Out of scope (later versions)**
- Nav2 tuning, vSLAM and object search on the Roomba (REQ-001…REQ-004)
- Docking driven by Nav2, scheduled charging, undocking automatically
- Using the Roomba's vacuum, brush or side-brush motors

### ROOMBA-1 Power from Roomba battery
**User story:** As the builder, I want the Jetson and MCU powered from the Roomba battery, so the robot runs untethered.
**Acceptance criteria:**
1. WHEN the main power switch is closed THE power system SHALL supply 12 V to the Jetson and 5 V to the ESP32-S3-Pico from the Roomba battery (Li-ion, 14.4 V nominal, 2600 mAh, about 37 Wh).
2. THE power system SHALL protect each rail with a fuse (main 3 A, provisional, see criterion 7; Jetson and 5 V rail TBD, previously 6 A and 3 A; arm TBD). (Main changed from 10 A on 2026-11-29.)
3. THE Jetson, the arm and the 5 V rail SHALL NOT be powered through the Roomba mini-DIN Vpwr pins. (Corrected 2026-11-29: the Roomba 600 OI spec, page 3, says Vpwr goes through a **200 mA** PTC fuse, 200 mA continuous and 500 mA peak. The earlier ~1–1.5 A figure was wrong.)
4. WHILE the Jetson is under full load (TBD W) THE 12 V rail SHALL stay within the Jetson's input range without brown-out resets.
5. THE payload power SHALL be taken directly from the Roomba battery pack through a solder-free tap (crimped terminal clamped under a screw or spring contact, never a loose wire end).
6. THE battery tap SHALL be fused at the tap, so that no more than TBD mm (proposed 50 mm) of unfused wire leaves the pack, and SHALL be disconnectable by a connector right after that fuse.
7. THE total continuous current drawn from the battery pack by the Roomba and the payload together SHALL NOT exceed 3.9 A (1.5C × 2.6 Ah; 1.5C is the user's assumption, 2026-11-29, not a datasheet value). A fuse alone does not enforce this, because a fuse can carry more than its rating for some time; the payload's load SHALL also be limited (method in design.md).
8. IF the SO-ARM101 is fitted THEN an arm overload SHALL NOT interrupt power to the Jetson or the MCU.

**Traces to:** REQ-022, SR-04

### ROOMBA-2 MCU controls the Roomba drive
**User story:** As the Jetson software, I want to send velocity commands that make the Roomba move, so the existing ROS 2 stack can drive it.
**Acceptance criteria:**
1. WHEN the wake switch is turned on (ROOMBA-8) THE MCU SHALL wake the Roomba (BRC pin pulse) and put the OI into **Safe** mode. (Changed 2026-11-29: previously "when the MCU boots", Safe or Full.)
2. WHEN the MCU receives a velocity command (linear m/s, angular rad/s) from the Jetson THE MCU SHALL convert it to Roomba wheel speeds and send it over the OI within 20 ms (one 50 Hz control cycle).
3. THE MCU SHALL limit wheel speeds to a configurable maximum (default TBD mm/s, Roomba limit 500 mm/s).
4. THE MCU ↔ Roomba serial link SHALL use correct voltage levels (Roomba TXD is 5 V, so it needs a level shift down to 3.3 V for the ESP32-S3).
5. THE MCU SHALL NOT put the OI into Full mode in version 0.1.

**Traces to:** REQ-022, REQ-023

### ROOMBA-3 Roomba sensors and odometry reach ROS 2
**User story:** As the navigation stack, I want wheel odometry, bumper and cliff data from the Roomba, so I can localise and avoid hazards.
**Acceptance criteria:**
1. THE MCU SHALL read the Roomba's encoder counts, bumper and wheel-drop, cliff sensors and battery state over the OI at ≥ 15 Hz (Roomba stream rate is 15 ms per packet group).
2. THE MCU SHALL forward these to the Jetson over the existing MAVLink link.
3. THE Jetson SHALL publish `/odom` (nav_msgs/Odometry) and the `odom → base_link` TF from Roomba encoder data at ≥ 15 Hz.
4. THE Jetson SHALL publish bumper, cliff and battery state on ROS 2 topics (names and types in design.md).

**Traces to:** REQ-022, REQ-032

### ROOMBA-4 Command timeout stop
**User story:** As a safety measure, I want the Roomba to stop if the Jetson stops talking, so a crashed node can't leave it driving.
**Acceptance criteria:**
1. IF no valid velocity command arrives from the Jetson for more than TBD ms (proposed 500 ms) THEN THE MCU SHALL command zero wheel speed.
2. IF the MCU stops sending to the Roomba THEN THE Roomba SHALL stop driving (relies on OI Safe-mode behaviour or an MCU-side watchdog, see design).

**Traces to:** REQ-021, SR-03

### ROOMBA-5 Hazard stop (bumper, cliff, wheel drop)
**User story:** As a safety measure, I want the MCU to stop the Roomba on bump, cliff or wheel drop regardless of Jetson commands.
**Acceptance criteria:**
1. WHEN any bumper, cliff or wheel-drop sensor triggers THE MCU SHALL command zero forward wheel speed within 100 ms, overriding the Jetson.
2. WHILE a cliff or bump is active THE MCU SHALL reject motion toward the hazard but allow reversing away from it.
3. THE MCU SHALL report every override event to the Jetson.

**Traces to:** REQ-023, SR-02, SR-03

### ROOMBA-6 Rear sonar and cliff carried over
**User story:** As the builder, I want the existing rear HC-SR04 sonar and rear IR cliff sensor to work on the Roomba, because the Roomba has no rear sensing.
**Acceptance criteria:**
1. WHILE reversing, IF the rear sonar reads below TBD mm (proposed 100 mm) or the rear cliff sensor triggers THEN THE MCU SHALL stop reverse motion.
2. THE MCU SHALL publish rear sonar range to the Jetson at ≥ 10 Hz.

**Traces to:** REQ-023, REQ-032, SR-03

### ROOMBA-7 Emergency stop and teleop
**User story:** As the user, I want to drive the Roomba from Foxglove and stop it instantly with the STOP button.
**Acceptance criteria:**
1. WHEN the user presses forward/back/left/right in Foxglove THE Roomba SHALL move accordingly.
2. WHEN the user presses STOP THE Roomba SHALL stop within 200 ms (end to end).

**Traces to:** REQ-012, REQ-014

### ROOMBA-8 Wake/shutdown switch
**User story:** As the user, I want one switch that starts the robot and, when switched off, shuts the Jetson down cleanly and sends the Roomba home to charge, so I never cut power to a running Jetson or leave the battery draining.
**Acceptance criteria:**
1. WHILE the main power switch is closed THE ESP32-S3-Pico SHALL stay powered and monitor the wake switch, whether the wake switch is on or off.
2. THE MCU SHALL debounce the wake switch and act on a change only after it has been stable for ≥ 50 ms.
3. WHILE the wake switch is off THE Jetson SHALL NOT power up by itself when the main power switch is closed (it starts only when the MCU wakes it).
4. WHEN the wake switch turns on and the Jetson is off THE MCU SHALL, within 2 s:
   a. power up the Jetson through the Jetson's power-button input (no relay or supply switching), and
   b. wake the Roomba and put the OI into Safe mode (ROOMBA-2.1).
5. THE MCU SHALL operate the Jetson's power-button input only when it has determined that the Jetson is off (method in design.md), so that a power-on pulse can never act as a shutdown request on a running Jetson.
6. WHEN the wake switch turns on THE MCU SHALL reject drive commands until the Jetson reports it is ready (link up and ROS 2 stack running).
7. WHEN the wake switch turns off THE MCU SHALL:
   a. command zero wheel speed immediately and reject further Jetson drive commands,
   b. command the Jetson to shut down 60 s later; the Jetson SHALL confirm the command and SHALL start a clean OS shutdown 60 s after receiving it,
   c. IF the SO-ARM101 is fitted THEN the Jetson SHALL move the arm to its parked pose and disable servo torque before the Roomba starts moving,
   d. send the Roomba OI Seek Dock command once the arm is parked (or straight away if no arm is fitted, or after TBD s if the arm does not report parked). Seek Dock leaves the OI in Passive mode, so the Roomba's own firmware drives to the dock and charges.
8. IF the wake switch turns on again during the shutdown sequence (from 7a until the Jetson is off) THEN THE MCU SHALL ignore it, and the shutdown SHALL complete. To start again, the user switches off and on once the Jetson is off.
9. IF the Jetson does not confirm the shutdown command within 2 s, or is still running TBD s (proposed 120 s) after the command, THEN THE MCU SHALL report the fault (e.g. on the status display).
10. WHILE the wake switch is off THE MCU SHALL NOT command the Roomba out of Passive mode.
11. IF Seek Dock does not find the dock THEN THE MCU SHALL take no further action; the Roomba's own firmware behaviour applies.

**Traces to:** REQ-020, REQ-021, REQ-040

### ROOMBA-9 Charging and OI mode on the dock
**User story:** As the builder, I want the Roomba's own charger to work with Jetcar fitted, so the battery is recharged on the dock and never deeply discharged.
**Acceptance criteria:**
1. WHILE the OI is in Passive mode and the wake switch is on THE MCU SHALL pulse BRC low often enough to stop the Roomba sleeping (the OI spec sleeps it after 5 min idle; proposed: 1 s low every 60 s).
2. WHILE the wake switch is off THE MCU SHALL let the Roomba sleep (no BRC keep-awake pulses), apart from waking it to send commands.
3. WHEN the Roomba reports the charger is connected and powered THE MCU SHALL keep the OI in Passive mode, so the battery charges. (The OI spec says charging stops in Safe and Full mode.)
4. THE MCU SHALL report the Roomba's charging state and charger presence to the Jetson at ≥ 1 Hz.
5. WHILE the robot is on the dock with the wake switch off THE payload's standby current from the battery SHALL NOT exceed TBD mA, measured at the battery tap.

**Traces to:** REQ-020, REQ-040, SR-04

### ROOMBA-10 Low-battery shutdown
**User story:** As the builder, I want the robot to shut down and go home before the battery is flat, so the Jetson isn't cut off mid-write and the pack isn't deeply discharged.
**Acceptance criteria:**
1. THE MCU SHALL monitor the battery voltage and charge level reported by the Roomba over the OI at ≥ 1 Hz.
2. WHEN the battery voltage stays below TBD V (warning threshold, proposed 13.6 V) for 10 s THE MCU SHALL warn the Jetson, and the Jetson SHALL show the warning to the user.
3. WHEN the battery voltage stays below TBD V (shutdown threshold, proposed 13.0 V) for 10 s THE MCU SHALL run the same sequence as the wake switch turning off (ROOMBA-8.7) and SHALL NOT restart it until the Roomba reports charging, or the wake switch is cycled off and on.
4. THE shutdown threshold SHALL leave enough charge for the 60 s shutdown delay, the Jetson shutdown itself, and the Roomba's Seek Dock run (margin TBD).

**Traces to:** REQ-021, REQ-040, SR-04

### Open questions
- [x] Exact Roomba model? **Roomba 690**, so the Roomba 600 OI spec applies (confirmed by the 2026-11-24 bench test and the CAD model).
- [ ] Should the LD2450 radar and VL53L5CX ToF be part of 0.1 or deferred?
- [x] OI **Safe** mode or **Full** mode? **Safe** (user, 2026-11-29). Full mode is not used in 0.1 (ROOMBA-2.5).
- [ ] Which ESP32-S3 UART/pins go to the Roomba OI and BRC? Not yet defined in `ROOMBA_MCU_ESP32S3_40PIN`.
- [ ] Jetson power mode / max expected draw on the 72 W converter?
- [ ] Command timeout value (proposed 500 ms) and max speed for indoor testing?
- [ ] Is the ESP32 CYD board from docs/remote_launch_guide.md part of this build, or replaced by the ESP32-S3-Pico?
- [ ] OI baud rate: how does the MCU establish it at boot? On 2026-11-24 bench testing (PC + CP2104), the 690 answered only at **19200**, not the 115200 default. Holding CLEAN at power-on, or 3 BRC low pulses (50–500 ms) after power-up, switches it to 19200 until a full power-off. Options: force 19200 with BRC pulses at every boot, or probe 115200 then 19200. The MCU must not assume a fixed rate.
- [ ] Unexplained extra byte `0xB1` (177) seen after most sensor query replies during the same bench test. Find out where it comes from before relying on the reply framing.
- [x] New Project and Safety requirements: REQ-040 and SR-04 added to sections 1 and 2 (user, 2026-11-29). SR-04 still needs a hazard entry in docs/safety_analysis.md.
- [x] How does the MCU wake the Jetson? **Power-button input on the devkit's button header** (user, 2026-11-29; no relay or supply switching). The carrier-board spec (SP-11324-001 v1.3, table 3-4) lists no power-on signal on the 40-pin header; the button header has SLEEP/WAKE* (5 V input, connect to GND to power on), which works only with Auto-Power-On disabled by a link on the same header. Interface circuit (the ESP32 is 3.3 V) goes in design.md.
- [x] Cut the Jetson's supply after shutdown? **No** (user). The halted Jetson, its converter and the arm supply keep drawing standby current; measure it for ROOMBA-9.5.
- [x] "Shut down in 60 s": **a 60 s delay before shutdown starts** (user). Switching back on during shutdown: **ignored** (user). See ROOMBA-8.7 and 8.8.
- [x] Dock not found: **the Roomba's normal behaviour** (user). See ROOMBA-8.11.
- [x] ROOMBA-8.7c: **park the arm and disable servo torque before the Roomba moves** (user, 2026-11-29).
- [ ] Undocking: while the Roomba sits on a powered dock, it refuses to drive in Safe mode, so it can't leave the dock by itself. Proposed for 0.1: you lift it off the dock before switching on (or before driving).
- [x] Seek Dock leaves driving to the Roomba firmware (Passive mode), so the MCU's own stops (ROOMBA-5, ROOMBA-6) can't override it. **Accepted** (user, 2026-11-29).
- [x] Battery pack: **Li-ion, 14.4 V, 2600 mAh** (user, 2026-11-29), about 37 Wh.
- [ ] Pack discharge limit: **assumed 1.5C = 3.9 A** (user, 2026-11-29). Confirm it from the pack label or datasheet before finalising the fuses (ROOMBA-1.2, 1.7).
- [ ] Roomba current while driving (vacuum and brushes off)? Measure it with OI packet 23. The 3 A main fuse leaves about 0.9 A for it. Packet 23 and the charge level (packet 25) may not count the payload, which is tapped at the pack: check this, and measure payload current separately.
- [ ] Power limits to stay within 3.9 A: Jetson power mode, servo torque limit, and whether the arm may move only while the Roomba is stopped?
- [ ] Branch fuse sizes: the drawing has Jetson F2 5 A and arm F4 5 A, both above the 3 A main fuse, so an arm overload could blow F1 and cut the Jetson (ROOMBA-1.8).
- [ ] Confirm the ROOMBA-10 thresholds: warning 13.6 V, shutdown 13.0 V (13.0 V is already in the wiring note). 14.4 V nominal suggests 4 cells in series, i.e. 3.4 V and 3.25 V per cell; check both against the pack datasheet and the voltage sag under load.
- [ ] Maximum standby current with the wake switch off (ROOMBA-9.5)?

---

## 4. MuJoCo simulation

Status: APPROVED   <!-- change to APPROVED once reviewed -->
Design: [mujoco-sim/design.md](mujoco-sim/design.md) · Tasks: [mujoco-sim/tasks.md](mujoco-sim/tasks.md)

### Goal
Simulate the current 4WD Jetcar in MuJoCo instead of Gazebo, so the whole simulation can run on the
Jetson Orin Nano next to Nav2 with much less CPU and RAM. Physics runs on the CPU (MuJoCo is fast for
a single robot); camera images are rendered on the Jetson's GPU through OpenGL/EGL, without a display.
The MuJoCo sim is a drop-in replacement: the rest of the sim stack (`sim_mcu_node`,
`sim_robot.launch.py`, Nav2, SLAM, Foxglove) must not need to change.

Baseline measured on the Jetson on 2026-12-05, Gazebo running headless with Nav2: Gazebo server about
50 % of one core and 930 MB RSS; ROS–Gazebo bridges another 20 % of one core and 170 MB.

### Scope
**In scope**
- The current 4WD tank-drive Jetcar (`jetcar_description`), in the existing `room_with_obstacles` world
- All sensors the Gazebo sim provides today: lidar, IMU, front and rear sonar, colour, depth and
  infra1/infra2 cameras, wheel joint states, ground-truth odometry, sim clock
- Running headless on the Jetson, and on the PC (optionally with a viewer window)
- Measuring CPU, RAM and real-time factor against the Gazebo baseline

**Out of scope (later)**
- The Roomba platform (after this feature meets its resource targets)
- GPU physics (MJX / MuJoCo Warp): benchmarked on 2026-12-05 at 71 steps/s for one robot, slower than real time
- Dynamic test scenarios from docs/safety_analysis.md §5 (rolling ball, injected sensor faults)
- Removing Gazebo from the repo

### MJSIM-1 Drop-in ROS 2 interface
**User story:** As a developer, I want the MuJoCo sim to publish and accept the same ROS 2 topics as
the Gazebo sim, so that `sim_mcu_node`, `sim_robot.launch.py`, Nav2 and my Foxglove layout work unchanged.
**Acceptance criteria:**
1. THE sim SHALL publish the same topic names, message types and frame IDs that `gazebo.launch.py`
   provides today: `/clock`, `/scan`, `/gz/imu`, `/gz/odom`, `/gz/range/front_scan`,
   `/gz/range/rear_scan`, `/joint_states`, and the colour, depth, infra1 and infra2 image and
   `camera_info` topics under `/camera/camera/`. Exception: camera images and `camera_info` SHALL use
   optical frame IDs (z forward, x right, y down, as Isaac ROS Visual SLAM expects), not Gazebo's
   body frames (user, 2026-12-05).
2. WHEN wheel efforts are published on `/effort_controller/commands` (4 values, same order as
   `sim_controllers.yaml`) THE sim SHALL apply them to the matching wheels.
3. THE sim SHALL start from one launch command, with the same `headless` argument as `gazebo.launch.py`.
4. WHEN `sim_robot.launch.py` runs against the MuJoCo sim THE robot SHALL be teleoperable from the
   existing Foxglove layout, and Nav2 SHALL accept and execute a goal, with no change to either.
**Traces to:** REQ-050, REQ-010, REQ-022

### MJSIM-2 Robot model
**User story:** As a developer, I want the simulated robot to match the real 4WD car, so that tuning
done in the sim carries over.
**Acceptance criteria:**
1. THE simulated robot SHALL use the dimensions, masses, wheel positions and sensor poses of the
   current `jetcar_description` model (sim_mode), within 1 mm and 1 g.
2. WHEN the 4 wheels are driven forward or backward THE robot SHALL move in a straight line, drifting
   less than 5 % of the distance travelled sideways.
3. WHEN left and right wheels are driven in opposite directions THE robot SHALL turn on the spot
   (tank turn), its centre moving less than 5 cm per full turn.
4. IF the robot drives into a wall or obstacle THEN THE sim SHALL stop it at the contact, not let it pass through.
**Traces to:** REQ-050, REQ-022

### MJSIM-3 World
**User story:** As a developer, I want the same room as the Gazebo sim, so that maps and Nav2 results are comparable.
**Acceptance criteria:**
1. THE MuJoCo world SHALL contain the walls and obstacles of `room_with_obstacles.sdf` at the same
   positions and sizes, within 1 cm.
2. THE robot SHALL spawn at the same pose as in the Gazebo sim.
**Traces to:** REQ-050

### MJSIM-4 Sensors
**User story:** As a developer, I want realistic sensor data at the real sensors' rates, so that SLAM,
Nav2 and perception can be tested in the sim.
**Acceptance criteria:**
1. THE lidar SHALL publish a 360° scan at 10 Hz with the range limits and angular resolution of the
   LD06 model in `jetcar_description`.
2. THE IMU SHALL publish at 50 Hz, and each sonar at 5 Hz, with the field of view and range limits of
   their `jetcar_description` models.
3. THE colour, depth, infra1 and infra2 cameras SHALL each publish 424 × 240 images at 15 Hz, with
   `camera_info` matching their field of view.
4. THE camera images SHALL be rendered on the GPU, and SHALL work without a display or X session.
5. THE infra1, infra2 and depth cameras SHALL each be switchable off at launch, with no output on their topics.
6. WHILE the sim runs, every sensor topic SHALL stay within 10 % of its nominal rate (measured with `ros2 topic hz` over 30 s).
**Traces to:** REQ-050, REQ-022, REQ-031, SR-01

### MJSIM-5 Time and real-time factor
**User story:** As a developer, I want the sim to keep up with real time, so that Nav2 timeouts and
controller rates behave as on the robot.
**Acceptance criteria:**
1. THE sim SHALL publish `/clock`, and all sim topics SHALL be stamped with sim time.
2. WHILE the sim runs on the Jetson with all sensors on and `sim_robot.launch.py` running, THE real-time
   factor SHALL stay at or above 0.95, averaged over 60 s.
3. IF the sim cannot keep up THEN THE sim SHALL slow down (sim time runs slower) rather than skip
   physics steps, and SHALL log the real-time factor.
**Traces to:** REQ-050, REQ-021

### MJSIM-6 Resource budget on the Jetson
**User story:** As a developer, I want the sim to use far less CPU and RAM than Gazebo, so that the
Jetson has headroom for Nav2 and, later, perception.
**Acceptance criteria:**
1. WHILE the sim runs on the Jetson with all sensors on, THE sim's processes together SHALL use at most
   **35 % of one CPU core** (Gazebo plus bridges today: about 70 %), averaged over 60 s.
2. WHILE the sim runs on the Jetson, THE sim's processes together SHALL use at most **400 MB** RSS
   (Gazebo plus bridges today: about 1.1 GB).
3. WHILE cameras are on, THE GPU load (`tegrastats` GR3D) SHALL be above 0 %, showing that rendering
   is on the GPU.
4. THE CPU, RAM and real-time factor results SHALL be recorded in the design or test notes, next to the Gazebo baseline.
**Traces to:** REQ-050, REQ-022

### MJSIM-7 Where it runs
**User story:** As a developer, I want to run the MuJoCo sim on either machine, as with Gazebo today.
**Acceptance criteria:**
1. THE sim SHALL run on the Jetson Orin Nano (aarch64, Ubuntu 24.04, ROS 2 Jazzy) and on the PC (x86-64, same OS and ROS).
2. WHEN started with `headless:=false` on a machine with a display THE sim SHALL open a viewer window showing the robot and world.
3. WHEN the sim runs on the PC and `sim_robot.launch.py` on the Jetson THE topics SHALL reach the Jetson through the existing Zenoh routers.
4. `scripts/setup-env.sh` SHALL install everything the sim needs on both machines.
**Traces to:** REQ-050

### Open questions
- [x] **New Project requirement (proposed):** *REQ-050 Simulation. The robot software shall be testable
  in simulation, without the physical robot, through the same ROS 2 interfaces as the real robot, on the
  PC or the Jetson.* No existing REQ or SR covers simulation. Add it to section 1?
- [x] ID prefix `MJSIM` for this feature: OK?
- [x] Resource targets in MJSIM-6: are 25 % of one core and 400 MB right, or do you want them tighter/looser?
- [x] Keep Gazebo as an alternative after MuJoCo works, or retire it later (currently out of scope)?. If Mujoco is better I will remove Gazebo.
- [x] Cliff sensors: `sim_mcu_node` publishes `/mcu/cliff/*` but Gazebo has no cliff sensor model. Gazebo had range sensor that converts to cliff logic later. Leave as today, but if possible add simulated cliff sensors.
- [x] Do the infra1/infra2 cameras need to be on by default? Yes because in future I will use Isaac VSLAM.
