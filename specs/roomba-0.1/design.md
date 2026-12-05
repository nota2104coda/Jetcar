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
