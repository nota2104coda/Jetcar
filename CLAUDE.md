# Jetcar — instructions for Claude

Jetcar is a ROS 2 Jazzy mobile robot (Ubuntu 24.04): Jetson Orin Nano (high-level, non-realtime) + an MCU
(ESP32-S3-Pico, realtime safety layer) talking MAVLink over USB-UART.
Two platforms exist: the original 4WD tank-drive car, and a Roomba-based variant (branch `roomba_0.1`).
See [README.md](README.md) for hardware, package layout and launch commands.

## Spec-driven workflow

Work is planned in markdown before code is written, in this order:

1. **Requirements**: *what* the system must do, in the feature's section of `specs/requirements.md`
2. **Design**: *how* it will do it, in `design.md`
3. **Tasks**: a numbered checklist of small steps, in `tasks.md`
4. **Implement**: one task at a time, ticking each off

### Where specs live

| File | Contents |
|---|---|
| [specs/requirements.md](specs/requirements.md) | **All** requirements, one section each: Project (`REQ-xxx`), Safety (`SR-xx`), then one section per feature (e.g. `ROOMBA-x`) |
| [specs/architecture.md](specs/architecture.md) | Whole-system hardware and software architecture |
| `specs/<feature>/design.md` | How one feature is built |
| `specs/<feature>/tasks.md` | Step-by-step checklist for one feature |

The hazard analysis behind the SR-xx requirements stays in [docs/safety_analysis.md](docs/safety_analysis.md). `docs/` holds datasheets, images, wiring and guides, not specs.

Active feature specs:
- [specs/roomba-0.1/](specs/roomba-0.1/): Roomba platform with ESP32-S3-Pico + Jetson

### Commands
- `/spec-requirements <feature>`: create or refine a feature's section in specs/requirements.md
- `/spec-design <feature>`: write design.md from approved requirements
- `/spec-tasks <feature>`: write tasks.md from approved design
- `/spec-implement <feature> [task-number]`: do the next (or given) unticked task

### Rules
- **Read before acting.** Before changing code for a feature, read its section of `specs/requirements.md`, plus its `design.md` and `tasks.md`.
- **Stop at each gate.** After writing requirements, design or tasks, stop and ask the user to review. Do not move to the next phase until they approve. Approval is recorded by setting `Status: APPROVED` at the top of the feature's requirements section, design.md or tasks.md.
- **Trace everything.** Feature requirement IDs use a short feature prefix (`ROOMBA-1`, `NAV-1`, ...). Each feature requirement lists the `REQ-xxx` / `SR-xx` it traces to, and every design section and task names the requirement IDs it serves. All IDs are defined in specs/requirements.md and nowhere else.
- **Keep specs in sync.** If implementation forces a design change, update `design.md` in the same change and tell the user. Never silently diverge from the spec.
- **One task at a time.** Tick a task (`- [x]`) only after it is done and verified (built, tested, or checked on hardware by the user). If verification needs the physical robot, say so and leave it unticked.
- **Don't invent hardware facts.** Pin numbers, voltages and part numbers come from the code ([src/mcu/include/RobotCarPinDefinitionsAndMore.h](src/mcu/include/RobotCarPinDefinitionsAndMore.h)), the wiring files in `docs/designs/wiring/`, or datasheets in `docs/`. If unknown, write `TBD` and list it under Open questions.

## Project conventions
- MCU code: C++, non-blocking and deterministic, MISRA-leaning (no dynamic allocation in loops, no blocking delays in control paths).
- MCU pin maps are selected by `#define` (e.g. `ROOMBA_MCU_ESP32S3_40PIN`) in `src/mcu/include/RobotCarPinDefinitionsAndMore.h`.
- ROS 2 packages: `jetcar_bringup` (launch), `jetcar_real` (C++ real-robot nodes), `jetcar_sim` (Gazebo), `jetcar_nav` (Nav2), `jetcar_description` (URDF), `python_pkg` (Python nodes), `robot_msgs` (custom messages).
- Build: `colcon build` from the repo root, then `source install/setup.bash`.
