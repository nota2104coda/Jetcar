#!/usr/bin/env python3
"""Bench test for the Roomba Open Interface (OI) over a USB-UART adapter (e.g. CP2104).

Wakes the Roomba via BRC (wired to the adapter's DTR), clears any leftover stream,
enters Safe mode, drives straight for a short time, checks the encoders, then dumps
every sensor (packet group 100).

Wiring (mini-DIN, see Roomba OI spec):
    Roomba pin 3 (RXD) <- adapter TXD
    Roomba pin 4 (TXD) -> adapter RXD
    Roomba pin 5 (BRC) <- adapter DTR   (optional, for wake)
    Roomba pin 6/7 (GND) - adapter GND
    Do NOT connect pins 1/2 (Vpwr, unregulated battery voltage).

Notes from bench testing (690):
    - The unit was found at 19200 baud. Switch back to 115200 with the OI Baud command
      (send 129, 11 at the current rate, wait 100 ms) or by removing the battery.
    - OI mode (packet 35) seems to read one higher than the actual mode.
    - Safe mode does NOT stop on bumps; only cliff / wheel drop / charger.

WARNING: the robot moves. Clear the area in front of it before running.
"""
import argparse
import struct
import time

import serial

FIELDS = [  # (packet id, name, struct format), packet group 100 = ids 7..58, 80 bytes
    (7, 'bumps_wheeldrops', 'B'), (8, 'wall', 'B'), (9, 'cliff_left', 'B'),
    (10, 'cliff_front_left', 'B'), (11, 'cliff_front_right', 'B'), (12, 'cliff_right', 'B'),
    (13, 'virtual_wall', 'B'), (14, 'overcurrents', 'B'), (15, 'dirt_detect', 'B'),
    (16, 'unused16', 'B'), (17, 'ir_omni', 'B'), (18, 'buttons', 'B'),
    (19, 'distance_mm', 'h'), (20, 'angle_deg', 'h'), (21, 'charging_state', 'B'),
    (22, 'voltage_mV', 'H'), (23, 'current_mA', 'h'), (24, 'temperature_C', 'b'),
    (25, 'charge_mAh', 'H'), (26, 'capacity_mAh', 'H'), (27, 'wall_signal', 'H'),
    (28, 'cliff_left_signal', 'H'), (29, 'cliff_front_left_signal', 'H'),
    (30, 'cliff_front_right_signal', 'H'), (31, 'cliff_right_signal', 'H'),
    (32, 'unused32', 'B'), (33, 'unused33', 'H'), (34, 'charging_sources', 'B'),
    (35, 'oi_mode', 'B'), (36, 'song_number', 'B'), (37, 'song_playing', 'B'),
    (38, 'stream_packets', 'B'), (39, 'req_velocity', 'h'), (40, 'req_radius', 'h'),
    (41, 'req_right_vel', 'h'), (42, 'req_left_vel', 'h'), (43, 'enc_left', 'H'),
    (44, 'enc_right', 'H'), (45, 'light_bumper', 'B'), (46, 'lb_left', 'H'),
    (47, 'lb_front_left', 'H'), (48, 'lb_center_left', 'H'), (49, 'lb_center_right', 'H'),
    (50, 'lb_front_right', 'H'), (51, 'lb_right', 'H'), (52, 'ir_left', 'B'),
    (53, 'ir_right', 'B'), (54, 'left_motor_mA', 'h'), (55, 'right_motor_mA', 'h'),
    (56, 'main_brush_mA', 'h'), (57, 'side_brush_mA', 'h'), (58, 'stasis', 'B'),
]
GROUP100_FMT = '>' + ''.join(f for _, _, f in FIELDS)
assert struct.calcsize(GROUP100_FMT) == 80

TICKS_TO_MM = 3.14159 * 72.0 / 508.8  # wheel diameter 72 mm, 508.8 counts/rev


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--port', default='/dev/ttyUSB0')
    ap.add_argument('--baud', type=int, default=115200, help='115200 (OI default) or 19200')
    ap.add_argument('--speed', type=int, default=100, help='mm/s, -500..500')
    ap.add_argument('--duration', type=float, default=1.0, help='drive time in s')
    ap.add_argument('--no-drive', action='store_true', help='only dump sensors')
    args = ap.parse_args()
    speed = max(-500, min(500, args.speed))

    s = serial.Serial()
    s.port, s.baudrate, s.timeout = args.port, args.baud, 0.6
    s.dtr = False  # deasserted = DTR pin high = BRC idle
    s.rts = False
    s.open()

    def w(*b):
        s.write(bytes(b))
        time.sleep(0.05)

    def q(pid, n):
        s.reset_input_buffer()
        s.write(bytes([142, pid]))
        return s.read(n)

    def enc():
        a, b = q(43, 2), q(44, 2)
        return (struct.unpack('>H', a)[0] if len(a) == 2 else None,
                struct.unpack('>H', b)[0] if len(b) == 2 else None)

    try:
        s.dtr = True; time.sleep(0.5); s.dtr = False; time.sleep(1.0)  # BRC low pulse -> wake
        w(173); time.sleep(0.2)   # OI Stop: clears any running stream
        w(128); time.sleep(0.2)   # Start -> Passive
        w(131); time.sleep(0.2)   # Safe
        s.reset_input_buffer()
        print('oi mode:', list(q(35, 1)), ' bumps/drops:', list(q(7, 1)),
              ' charging src:', list(q(34, 1)))

        if not args.no_drive:
            e0 = enc()
            print('encoders before:', e0)
            w(137, *struct.pack('>hH', speed, 0x8000))  # drive straight
            t = time.time()
            try:
                time.sleep(args.duration / 2)
                print('mid-drive: req vel', list(q(39, 2)),
                      ' L/R motor mA', list(q(54, 2)), list(q(55, 2)))
                time.sleep(max(0.0, args.duration - (time.time() - t)))
            finally:
                w(137, 0, 0, 0x80, 0x00)  # stop
            dt = time.time() - t
            time.sleep(0.3)
            e1 = enc()
            print(f'stopped after {dt:.2f}s; encoders after: {e1}')
            if None not in e0 + e1:
                d = [((b - a) % 65536) for a, b in zip(e0, e1)]
                d = [x - 65536 if x > 32767 else x for x in d]
                print(f'delta counts L={d[0]} R={d[1]}  ->  approx '
                      f'L={d[0] * TICKS_TO_MM:.0f} mm R={d[1] * TICKS_TO_MM:.0f} mm')

        s.reset_input_buffer()
        s.write(bytes([142, 100]))
        data = s.read(80)
        extra = s.read(8)
        print('group100', len(data), 'bytes; extra after:', list(extra))
        if len(data) == 80:
            for (pid, name, _), v in zip(FIELDS, struct.unpack(GROUP100_FMT, data)):
                print(f'  {pid:3d} {name:26s} {v}')
    finally:
        try:
            s.write(bytes([137, 0, 0, 0x80, 0x00, 128]))  # stop + back to Passive
        finally:
            s.close()


if __name__ == '__main__':
    main()
