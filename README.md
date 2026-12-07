# Jetcar Project

## Overview
Jetcar is a 4-wheel differential drive robot system using Jetson Orin Nano and an MCU(Pi Pico W RP2040 or ESP32S3-Pico). It uses a Realsense 435 camera, LD06 lidar and other sensor data for autonomous navigation and object search, controlled via a web interface. It uses ROS 2 Jazzy on Ubuntu 24.04.
![Jetcar latest look](docs/images/jetcar20260305.jpg)
![Foxglove look](docs/images/foxglove20260305.png)

## Use Cases: 
when the user asks to navigate to the red football, it scans the room by spinning the body, until the object is found. It then navigates to the ball around obstacles and stops at a safe distance. If the path is below a chair, it should intelligently see the height and go below or around. 

## What Works 
5-Mar-2026: Teleoperation using Foxglove GUI works. Gathering VSLAM data using ISAAC ROS and 2D lidar data using LD06 library works. 
31-May-2026: Teleop using foxglove works in both sim mode as well as real_robot mode. nav2 navigation also causes displacement, just not in the expected trajectory. CPU util for jetson is now down to 65% in both sim and real robot case. GPU still zero., and this is to be fixed in forthcoming changes.network traffic is high at 100+ MB/s due to video feed. Can only be managed via ethernet. /camera topic rate is measly at 6.5fps in sim mode, with massive variation of 0.03sec to 1.34 sec per frame.
## and what's next
see `docs/training_plan.md`
## Learning Objectives
-Learn use of FreeRTOS or Zephyr on Pi Pico, with concurrent processes on both cores.
-Learn considerations for safe use of C++ code and aligning as close as possible to MISRA concepts. Use non-blocking, deterministic code.
-Learn to configure a robot in ROS 2 Jazzy. 
-Learn to apply LLM/VLM for mobile robots. 
-Learn to test unit/integration/system level using test frameworks and Isaac Sim, without having to actually drive the robot
-Learn to apply industrial functional safety standards and cybersecurity standard(IEC62443) to this robot

## Hardware 
**Jetson Orin Nano 8GB**: runs ROS2 nodes, web server, connects to MCU via USB-UART, reads Realsense D435 camera, reads LD06 Lidar via USB-UART. USB-UART is via CP2104 adapters. Comm between MCU and Jetson uses mavlink protocol.
**MCU = Raspberry Pi Pico W or ESP32S3-Pico**: Controls motors, reads cliff sensors, front and rear sonar, IMU 6050 and wheel encoders.It can override motor commands to prevent collision and it will stop motors in case Jetson commands are timed out.
**Sensors**: The sensors it has are : front - realsense D435 depth camera via USB, LD2450 human tracking lidar. Front and Rear: HC-SR04 sonar. On body:  MPU6050 acceleration sensor and LD06 lidar. 
**Actuators**: 4x 370 type DC brushed motors with encoders. gear ratio 46, pulses per rev 11, hall encoder with forward and reverse sensor pickups. Waveshare Pico motor driver to drive 4 motors.

## Quick Start
All commands run from the repo root, `~/devspace/Jetcar`, on Ubuntu 24.04 with ROS 2 Jazzy and `rmw_zenoh_cpp`.

### 1. Set up each machine (PC and Jetson)
1. **Clone:** copy `scripts/setup-repo.sh` to the machine on its own, set `EMAIL` and `GIT_USER` at its top, and run
   it with `bash setup-repo.sh`. It clones the repo over SSH into `~/devspace/Jetcar` (so the machine needs a GitHub
   SSH key) and sets up the repo's Python `.venv`.
2. **Install dependencies:** set `JETSON_IP` at the top of `scripts/setup-env.sh`, then:
   ```bash
   cd ~/devspace/Jetcar
   bash scripts/setup-env.sh
   ```
   It installs ROS 2, Gazebo, the Zenoh router service, the MuJoCo venv (`~/.venvs/jetcar-mujoco`) and the `.bashrc`
   aliases. Open a new terminal afterwards.
To (re)create only the MuJoCo venv: `bash scripts/setup-mujoco-venv.sh`.

### 2. Build (each machine)
```bash
cd ~/devspace/Jetcar
colcon build
source install/setup.bash
```
`jetcar_mujoco` needs the MuJoCo venv from step 1; on a machine without it, add `--packages-skip jetcar_mujoco`.

### 3. Run
Run only one of these at a time: the real robot, the MuJoCo sim and the Gazebo sim all publish the same topics.
After `source install/setup.bash` in each terminal, connect Foxglove to `ws://<JETSON_IP>:8765`
(`docs/jetcar-foxglove-layout.json` is a ready-made layout).

**a. Real robot** (on the Jetson, with the MCU, LD06 lidar and RealSense connected):
```bash
ros2 launch jetcar_bringup real_robot.launch.py
```
This starts the hardware nodes (LD06, RealSense, `hw_mcu_node` talking MAVLink to the MCU), `robot_state_publisher`,
the HMI, Nav2 with SLAM, and the Foxglove bridge.

**b. Simulation on one machine** (PC or Jetson), two terminals.
Terminal 1, the simulator. **MuJoCo** (recommended: CPU physics, GPU cameras, about a third of Gazebo's CPU on the Jetson):
```bash
ros2 launch jetcar_mujoco mujoco.launch.py
```
or **Gazebo**:
```bash
ros2 launch jetcar_sim gazebo.launch.py
```
Terminal 2, the robot software (HMI, Nav2 with SLAM, Foxglove bridge; Isaac ROS VSLAM/nvblox are currently commented out):
```bash
ros2 launch jetcar_bringup sim_robot.launch.py
```
- Both simulators open a viewer window when there is a display, and run headless otherwise; force with `headless:=true`.
- `mujoco.launch.py` also takes `enable_depth:=false`, `enable_infra1:=false`, `enable_infra2:=false` and
  `world:=<file.sdf>` (default `room_with_obstacles.sdf`). It renders a camera only while something subscribes to it.
- On the Jetson, the MuJoCo sim uses about 25 % of one core and 240 MB with the colour camera viewed in Foxglove,
  against about 70 % and 1.1 GB for Gazebo and its bridges. Gazebo and Nav2 together are heavy for the 8 GB Orin Nano;
  watch `tegrastats`. Spec and measurements: `specs/mujoco-sim/`.

**c. Distributed simulation** (simulator on the PC, robot software on the Jetson). Both machines need the Zenoh router
service from step 1 running (the PC's router connects to `JETSON_IP`).
On the PC:
```bash
ros2 launch jetcar_mujoco mujoco.launch.py
```
(or `ros2 launch jetcar_sim gazebo.launch.py`). On the Jetson:
```bash
ros2 launch jetcar_bringup sim_robot.launch.py
```
**Use the compressed image topics across the network.** Raw camera images are large (about 110 Mbit/s for all four
MuJoCo streams); over Wi-Fi on both machines, even the raw colour stream alone cuts every topic, including `/clock`, to
60-70 % of its rate. MuJoCo also publishes each image as `<topic>/compressed` (JPEG; `/compressedDepth` PNG for depth),
about 1 Mbit/s per stream, which keeps every topic at full rate over Wi-Fi. In Foxglove, point the Image panels at
`/camera/camera/color/image_raw/compressed` etc. instead of the raw topics. Nodes that need raw images, such as Isaac
VSLAM, should run on the same machine as the sim, or use Ethernet.

### Where things live
- **Bringup launch files:** `src/jetcar_bringup/`
- **Python nodes (Rpi5/Jetson):** `src/python_pkg/`
- **C++ real-robot nodes (Jetson):** `src/jetcar_real/`
- **Gazebo simulation:** `src/jetcar_sim/` (also `sim_mcu_node`, used by both simulators)
- **MuJoCo simulation:** `src/jetcar_mujoco/`
- **Navigation parameters and logic:** `src/jetcar_nav/`
- **Robot URDF:** `src/jetcar_description/urdf/`
- **Custom ROS messages:** `src/robot_msgs/msg/`
- **MCU code:** `src/mcu/pico-PlatformIO/` (Pi Pico W), `src/mcu/esp32-PlatformIO/` (ESP32S3-Pico), shared files in `src/mcu/include/`
- **MCU pin map:** `src/mcu/include/RobotCarPinDefinitionsAndMore.h`
- **Foxglove:** the bridge listens on `ws://<JETSON_IP>:8765`; layout in `docs/jetcar-foxglove-layout.json`

## Diagrams
See `docs/designs/wiring/wiring-withEsp32.fzz` for wiring layouts. 
See `specs/architecture.md` for system and software architecture diagrams (Mermaid format). TODO: Needs update for ROS2 node diagram considering Isaac and for Roomba

## Next Steps
**MCU**
- TODO: Interlocks to ensure MCU stops robot at least 100mm from an obstacle to prevent collision. Also avoids falling down cliff.

**Jetson**
- TODO: Implement sensor fusion and navigation logic in ROS2 nodes


---
### Docker Build/Run Instructions

For building docker for Pi5:
```
docker build -f docker/Dockerfile -t picowcar-pi5 --build-arg ENV=pi5 .
```

To build docker for dev env:
```
docker build -f docker/Dockerfile -t picowcar-dev --build-arg ENV=dev .
```

After building your Docker container for development, you can use it as follows:

#### 1. Run the Container Interactively
```
docker run -it --rm \
  --name picowcar-dev \
  -v $(pwd)/pc-src:/app/pc-src \
  -v $(pwd)/config:/app/config \
  -v $(pwd)/logs:/app/logs \
  picowcar-dev
```

#### 2. Run Your Application
If your Dockerfile’s `CMD` is set to run your app, the container will start it automatically. Otherwise, you can run commands inside the container:
```
docker exec -it picowcar-dev /bin/bash
# Then run your Python scripts or tests
```

#### 3. Use Docker Compose (Recommended for Dev)
If you have a `docker-compose.dev.yml`, start your dev environment with:
```
docker-compose -f docker/docker-compose.dev.yml up
```
This will handle volumes, ports, and environment variables for you.

---

**Summary:**  
- Use `docker run` or `docker-compose` to start your dev container.
- Mount your code as volumes for live development.
- Use `docker exec` for interactive work inside the running container.