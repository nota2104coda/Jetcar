# Roomba 0.1 — Design
Status: NOT STARTED      <!-- run /spec-design roomba-0.1 after requirements are APPROVED -->
Requirements: [specs/requirements.md § 3 Roomba 0.1](../requirements.md#3-roomba-01)

The full design will be written by `/spec-design roomba-0.1` once the Roomba 0.1 section of specs/requirements.md is approved.
These facts already exist in the repo and will be used as inputs:

## Existing inputs
- **Power circuit:** "Roomba circuit" Mermaid diagram in [specs/architecture.md](../architecture.md): battery → 15 A switch → 10 A fuse → 72 W 14.4→12 V converter → 6 A fuse → Jetson, and 3 A fuse → 12→5 V buck → ESP32-S3-Pico VBUS.
- **Wiring:** [docs/designs/wiring/wiring-Roomba-Jetson-esp32.fzz](../../docs/designs/wiring/wiring-Roomba-Jetson-esp32.fzz)
- **MCU pin map:** `ROOMBA_MCU_ESP32S3_40PIN` in [src/mcu/include/RobotCarPinDefinitionsAndMore.h](../../src/mcu/include/RobotCarPinDefinitionsAndMore.h): rear sonar trig 36 / echo 35, rear cliff 16, I2C0 SDA 4 / SCL 5, Jetson UART1 RX 14 / TX 13, LD2450 UART0 RX 11 / TX 12. Roomba OI UART and BRC pins not yet assigned. Note that sonar pins 35/36 clash with the SPI display pins if `CAR_HAS_SPI_DISPLAY` is defined.
- **Roomba OI notes:** [docs/remote_launch_guide.md](../../docs/remote_launch_guide.md) (mini-DIN pinout, 5 V TXD divider, BRC wake pulse, PTC fuse limit).
- **OI specs:** [docs/roomba/](../../docs/roomba/) (Roomba 600 and Create 2 Open Interface PDFs).
- **Existing MCU firmware:** `src/mcu/esp32-PlatformIO/` (MAVLink bridge, 50 Hz loop, `kLoopPeriodMs = 20`).

## Prior art (survey 2026-12-06)
Open-source work to reuse or learn from; details in [specs/mujoco-sim/design.md § Prior art](../mujoco-sim/design.md#prior-art).
- **[AutonomyLab `create_robot` / `libcreate`](https://github.com/autonomylab/create_robot):** tested Open Interface
  implementation (BSD) and ROS 2 driver: bumpers, cliffs, light sensors, omni IR, wheel drops, odometry. Lists
  Roomba 600 as "Yes \*", meaning *not verified* by its maintainers; `libcreate` has a workaround for 600-series
  robots that misreport their OI mode. A reference for the ESP32's OI code, and possibly for the 19200 baud and
  `0xB1` byte open questions.
- **`create_description` (same repo):** URDFs and meshes. The Create 2 is iRobot's educational version of the
  Roomba 600 series, so its model is the closest ready-made body for the 690 (files not yet inspected).
- **[iRobot `create3_sim`](https://github.com/iRobotEducation/create3_sim):** official ROS 2 Jazzy + Gazebo
  Harmonic sim of the Create 3 (a different, newer robot), with bumper, cliff and IR intensity nodes. Sensor code
  to learn from; not a model of the 690.
- **[Create 2 Gazebo simulation (nnarain, 2021)](https://nnarain.github.io/2021/01/03/iRobot-Create-2-Simulation.html):**
  ROS 1 / Gazebo Classic, but models exactly the 600-series sensors: 4 cliff sensors as single downward rays,
  6 light-bump sensors as rays turned into a fake intensity, bumpers as contact sensors.
- **VL53L5CX 8×8 ToF:** ROS 2 drivers exist ([`tof_imager_micro_ros`](https://github.com/adityakamath/tof_imager_micro_ros),
  micro-ROS, `PointCloud2`; `tof_VL53L5CX_ROS2`, Jazzy). No simulator plugin exists anywhere.
- **No ready-made Roomba 690 simulation** was found in ROS 2.
