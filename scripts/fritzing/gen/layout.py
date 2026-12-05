# Layout + wiring (exec'd from build.py).
def L(n): return f'connector{n-1}'          # ESP32-S3-Pico header pin n -> connector id

# ============================ POWER CHAIN ==================================
# BT1 -> F1 -> X1 (XT30, both poles) -> SW1 master -> Nilight panel -> F2/F3/F4 -> PS1/PS2/PS4
place('BATT', 'batt', 0, 0, 'BT1 Roomba battery tap')
bp = pos('BATT', 'BAT+')
place('F1', 'fuse', 0, 0, 'F1 MAIN 3A');            align('F1', 'connector0', bp[0] + 72, bp[1])
f1 = pos('F1', 'connector1')
place('X1', 'xt30', 0, 0, 'X1 XT30');                          align('X1', 'B+', f1[0] + 12, f1[1])
place('SW1', 'toggle', 0, 0, 'SW1 MASTER');                    align('SW1', 'COM', f1[0] + 99, f1[1] - 36)
sw1 = pos('SW1', 'L2'); BX = sw1[0] + 72
place('PANEL', 'panel', 0, 0, 'PN1 Nilight 5-gang panel');      align('PANEL', 'S2 MCU', BX + 92, sw1[1] - 9)
place('F2', 'fuse', 0, 0, 'F2 5A');                            align('F2', 'connector0', BX + 117, sw1[1] - 189)
f2 = pos('F2', 'connector1')
place('BBST', 'bbst', 0, 0, 'PS1 buck-boost 19V');              align('BBST', 'VIN+', f2[0] + 54, f2[1])
vo = pos('BBST', 'VOUT+')
place('JACK', 'jack', 0, 0, 'J1 DC plug -> Jetson J16');        align('JACK', 'PWR', vo[0] + 90, vo[1] - 54)
place('JET', 'jetson', 0, 0, 'Jetson Orin Nano Dev Kit  (40-pin header shown; part art = Jetson Nano, same header)')
align('JET', 'connector0', 1100, -216)
place('F3', 'fuse', 0, 0, 'F3 1A');                              align('F3', 'connector0', BX + 107, sw1[1] - 9)
f3 = pos('F3', 'connector1')
place('BUCK', 'lm2596', 0, 0, 'PS2 LM2596 buck module, set to 5.1V (3A)'); align('BUCK', 'Pin 1', f3[0] + 54, f3[1])

# ---- SO-ARM101 arm branch: panel S3 -> F4 -> PS4 12 V -> servo bus adapter -> 6 x STS3215 (lower left)
place('F4', 'fuse', 0, 0, 'F4 5A');                              align('F4', 'connector0', BX + 117, sw1[1] + 207)
place('PS4', 'buck12', -630, 300, 'PS4 buck 12V')
place('ADP', 'svadp', -420, 440, 'SA1 servo bus adapter')
_sx, _sy = -213, 444.5                                           # servo grid: 3 rows x 2, chain runs left to right
for _n in range(1, 7):
    _r, _c = (_n - 1) // 2, (_n - 1) % 2
    place(f'S{_n}', f'sts{_n}', _sx + 162 * _c, _sy + 144 * _r, f'SV{_n} servo ID{_n} {SO101_JOINTS[_n - 1]}')

# ============================ SIGNAL SIDE (existing) =======================
place('ESP', 'esp32', 0, 0, 'ESP32-S3-Pico (Waveshare)');  align('ESP', L(1), 1260, 72)
e1 = pos('ESP', L(1)); XL, XR = pos('ESP', L(1))[0], pos('ESP', L(40))[0]
place('LD2450', 'ld2450', 967.5, 36.0, 'LD2450 radar')       # position as edited in Fritzing
place('LS', 'shifter', 0, 0, 'LS1 BSS138 shifter', rot=90)
e34 = pos('ESP', L(34)); align('LS', 'LV1', e34[0] + 126, e34[1])
hv2 = pos('LS', 'HV2')
place('OI', 'din7', 1658.8, 99.0, 'Roomba OI mini-DIN 7', rot=-90)   # position as edited in Fritzing
place('MPU', 'mpu', 0, 0, 'MPU6050 (GY-521 breakout)')
e27 = pos('ESP', L(27)); align('MPU', 'SCL', e27[0] + 216, e27[1] + 72)
place('CP', 'cp2104', 877.5, -463.5, 'CP2104 USB-UART')
place('LD06', 'ld06', 643.5, -463.5, 'LD06 LiDAR')

# ============================ NEW / MOVED ==================================
# D1 now sits right next to VSYS; its anode is fed by a riser from the +5V bus.
place('D1', 'diode', 0, 0, 'D1 1N5817');   vs = pos('ESP', L(39)); align('D1', 'cathode', vs[0] + 27, vs[1])
# Display directly under the ESP32: its pins take ESP header pins 6-12 (left) and 24/25 (right).
place('TFT', 'tft', 0, 0, 'TFT 2.4in ILI9341');   align('TFT', 'CS', 1116, 630)
# Rear sensors to the right
place('SONAR', 'sonar', 0, 0, 'Rear sonar 3.3V')
align('SONAR', 'VCC', 1458, 495)
place('TOF', 'tof', 0, 0, 'VL53L5CX ToF')
align('TOF', 'connector4', 1665, 495)                         # header GND pin
place('CLIFF', 'cliff', 0, 0, 'Rear cliff (TBD)')
align('CLIFF', 'pin1', 1800, 315)                              # OUT pin
# Buses and the new 3.3 V regulator along the bottom
place('V5', 'v5', 0, 0, '+5V bus');      align('V5', '5V1', 820, 810)
place('LDO', 'ldo', 0, 0, 'PS3 3.3V reg'); align('LDO', 'VIN', 1098, 870)
place('V33', 'v33', 0, 0, '+3V3 bus');   align('V33', '3V1', 1530, 666)
place('GND', 'gnd', 0, 0, 'GND bus');    align('GND', 'G1', 760, 1080)
place('GNDB', 'gndb', 0, 0, 'GND bus B'); align('GNDB', 'B1', 1692, 666)

# ============================ WIRES: power (unchanged topology) ============
connect(('BATT', 'BAT+'), ('F1', 'connector0'), COL['vbat'], mils=THICK)
connect(('F1', 'connector1'), ('X1', 'B+'), COL['vbat'], mils=THICK)
connect(('BATT', 'BAT-'), ('X1', 'B-'), COL['gnd'], mils=THICK)
connect(('X1', 'P+'), ('SW1', 'COM'), COL['vbat'], hv, mils=THICK)
connect(('SW1', 'L2'), ('PANEL', 'IN+'), COL['vbat'], vh, mils=THICK)
connect(('PANEL', 'S1 JETSON'), ('F2', 'connector0'), COL['vbat'], lambda a, b: [(a[0] + 9, a[1]), (a[0] + 9, b[1])], mils=THICK)
connect(('F2', 'connector1'), ('BBST', 'VIN+'), COL['vbat'], mils=THICK)
connect(('BBST', 'VOUT+'), ('JACK', 'PWR'), COL['v19'], lambda a, b: [(a[0] + 27, a[1]), (a[0] + 27, b[1] - 18), (b[0], b[1] - 18)], mils=THICK)
connect(('BBST', 'VOUT-'), ('JACK', 'GND'), COL['gnd'], lambda a, b: [(a[0] + 18, a[1]), (a[0] + 18, b[1] + 18), (b[0], b[1] + 18)], mils=THICK)
connect(('PANEL', 'S2 MCU'), ('F3', 'connector0'), COL['vbat'], mils=THICK)
connect(('F3', 'connector1'), ('BUCK', 'Pin 1'), COL['vbat'], mils=THICK)
# every payload power return joins at the GND bus and goes back to the battery through X1
connect(('X1', 'P-'), ('GND', 'G1'), COL['gnd'], lambda a, b: [(a[0] + 9, a[1]), (a[0] + 9, 81), (184.5, 81), (184.5, b[1] - 36), (b[0], b[1] - 36)], mils=THICK)
connect(('PANEL', 'IN-'), ('GND', 'G5'), COL['gnd'], lambda a, b: [(a[0], 108), (193.5, 108), (193.5, b[1] - 45), (b[0], b[1] - 45)], mils=THICK)
connect(('BBST', 'VIN-'), ('GND', 'G2'), COL['gnd'], lambda a, b: [(a[0] - 18, a[1]), (a[0] - 18, b[1] - 27), (b[0], b[1] - 27)], mils=THICK)
connect(('BUCK', 'Pin 2'), ('GND', 'G3'), COL['gnd'], lambda a, b: [(a[0], b[1] - 18), (b[0], b[1] - 18)], mils=THICK)
connect(('BUCK', 'Pin 4'), ('GND', 'G4'), COL['gnd'], lambda a, b: [(a[0], a[1] + 36), (b[0] - 9, a[1] + 36), (b[0] - 9, b[1] - 9), (b[0], b[1] - 9)], mils=THICK)
connect(('BUCK', 'Pin 3'), ('V5', '5V1'), COL['v5'], lambda a, b: [(a[0] + 18, a[1]), (a[0] + 18, b[1] - 27), (b[0], b[1] - 27)], mils=THICK)

# ---- SO-ARM101 arm branch
connect(('PANEL', 'S3 ARM'), ('F4', 'connector0'), COL['vbat'], lambda a, b: [(a[0] + 9, a[1]), (a[0] + 9, b[1])], mils=THICK)
connect(('F4', 'connector1'), ('PS4', 'VIN+'), COL['vbat'], lambda a, b: [(a[0] + 9, a[1]), (a[0] + 9, 290), (b[0] - 15, 290), (b[0] - 15, b[1])], mils=THICK)
# heavy servo return to the GND bus (X1 side), never straight to the battery
connect(('PS4', 'VIN-'), ('GND', 'G1'), COL['gnd'], lambda a, b: [(a[0] - 24, a[1]), (a[0] - 24, 860), (171, 860), (171, b[1] - 18), (b[0], b[1] - 18)], mils=THICK)
connect(('PS4', 'VOUT+'), ('ADP', 'VIN+'), COL['v12'], lambda a, b: [(a[0] + 27, a[1]), (a[0] + 27, b[1])], mils=THICK)
connect(('PS4', 'VOUT-'), ('ADP', 'VIN-'), COL['gnd'], lambda a, b: [(a[0] + 18, a[1]), (a[0] + 18, b[1])], mils=THICK)
SV = [('connector0', 'connector3', COL['v12']), ('connector1', 'connector4', COL['gnd']), ('connector2', 'connector5', COL['sbus'])]
for (pin_in, _, colr), ap in zip(SV, ('V+', 'GND', 'DATA')):
    connect(('ADP', ap), (f'S1', pin_in), colr, mils=THICK if colr != COL['sbus'] else NORMAL)
for _n in range(1, 6):
    for k, (pin_in, pin_out, colr) in enumerate(SV):
        m_ = THICK if colr != COL['sbus'] else NORMAL
        if _n % 2:                                               # same row: straight across
            connect((f'S{_n}', pin_out), (f'S{_n + 1}', pin_in), colr, mils=m_)
        else:                                                    # next row: out right, down between rows, back left
            rb = pos(f'S{_n}', 'connector2')[1] + 63 - 9 * k
            connect((f'S{_n}', pin_out), (f'S{_n + 1}', pin_in), colr,
                    lambda a, b, k=k, rb=rb: [(a[0] + 9 * (3 - k), a[1]), (a[0] + 9 * (3 - k), rb), (b[0] - 9 * (k + 1), rb), (b[0] - 9 * (k + 1), b[1])], mils=m_)

# ============================ 5 V / 3.3 V / GND distribution ===============
connect(('V5', '5V2'), ('LD2450', '5V'), COL['v5'], lambda a, b: [(a[0], a[1] - 117), (b[0], a[1] - 117)])
connect(('LD2450', 'GND'), ('GND', 'G6'), COL['gnd'], lambda a, b: [(a[0], b[1] - 90), (b[0], b[1] - 90)])
connect(('V5', '5V8'), ('LDO', 'VIN'), COL['v5'], lambda a, b: [(a[0], a[1] - 9), (b[0] - 18, a[1] - 9), (b[0] - 18, b[1])])
connect(('LDO', 'GND'), ('GND', 'G10'), COL['gnd'], lambda a, b: [(a[0], b[1] - 18), (b[0], b[1] - 18)])
connect(('LDO', 'VOUT'), ('V33', '3V1'), COL['v33'], lambda a, b: [(XR + 117, a[1]), (XR + 117, b[1] - 18), (b[0], b[1] - 18)])
# riser on the far right feeds the right-hand 5 V loads (LS1 HV, MPU, cliff) and D1 -> VSYS
RX5 = 1890
connect(('V5', '5V7'), ('D1', 'anode'), COL['v5'], lambda a, b: [(a[0], a[1] - 45), (RX5, a[1] - 45), (RX5, b[1] - 36), (b[0] + 9, b[1] - 36), (b[0] + 9, b[1])])
connect(('D1', 'cathode'), ('ESP', L(39)), COL['v5'])                                        # VSYS (pin 39)
connect(('V5', '5V6'), ('LS', 'HV'), COL['v5'], lambda a, b: [(a[0], a[1] - 36), (RX5 - 9, a[1] - 36), (RX5 - 9, b[1] - 54), (b[0] + 27, b[1] - 54), (b[0] + 27, b[1])])
connect(('V5', '5V5'), ('MPU', 'VCC'), COL['v5'], lambda a, b: [(a[0], a[1] - 27), (RX5 - 18, a[1] - 27), (RX5 - 18, b[1] - 27), (b[0] - 18, b[1] - 27), (b[0] - 18, b[1])])
connect(('V5', '5V4'), ('CLIFF', 'pin3'), COL['v5'], lambda a, b: [(a[0], a[1] - 18), (RX5 - 27, a[1] - 18), (RX5 - 27, b[1] + 27), (b[0], b[1] + 27)])
# grounds
connect(('ESP', L(23)), ('GND', 'G12'), COL['gnd'], lambda a, b: [(a[0] + 45, a[1]), (a[0] + 45, b[1] - 45), (b[0], b[1] - 45)])   # ESP pin 23 GND
connect(('MPU', 'GND'), ('GNDB', 'B4'), COL['gnd'], lambda a, b: [(a[0] - 9, a[1]), (a[0] - 9, b[1] - 36), (b[0], b[1] - 36)])
connect(('LS', 'connector9'), ('OI', '6'), COL['gnd'])                                        # LS1 GND -> OI GND
connect(('OI', '6'), ('GNDB', 'B5'), COL['gnd'], lambda a, b: [(a[0] - 18, a[1]), (a[0] - 18, b[1] - 45), (b[0], b[1] - 45)])
connect(('ESP', L(8)), ('JET', 'connector5'), COL['gnd'], hv)                                 # ESP pin 8 GND -> Jetson pin 6 GND

# ============================ existing signals ==============================
connect(('ESP', L(36)), ('LS', 'LV'), COL['v33'], lambda a, b: [(a[0] + 72, a[1]), (a[0] + 72, b[1])])   # 3V3 ref
connect(('LD2450', 'TX'), ('ESP', L(1)), COL['uart2'])
connect(('LD2450', 'RX'), ('ESP', L(2)), COL['uart'], hvh(e1[0] - 63))
connect(('ESP', L(4)), ('JET', 'connector9'), COL['uart'], hv)                                # GPIO13 -> Jetson pin 10
connect(('ESP', L(5)), ('JET', 'connector7'), COL['uart2'], hv)                               # GPIO14 <- Jetson pin 8
connect(('ESP', L(34)), ('LS', 'LV1'), COL['roomba'])                                         # GPIO9 TX
connect(('ESP', L(32)), ('LS', 'LV2'), COL['roomba'], hvh(e34[0] + 36))                       # GPIO8 RX
connect(('ESP', L(31)), ('LS', 'LV3'), COL['misc'], hvh(e34[0] + 54))                         # GPIO7 BRC
connect(('LS', 'HV1'), ('OI', '3'), COL['roomba'], lambda a, b: [(a[0] + 18, a[1]), (a[0] + 18, a[1] - 36), (b[0] + 18, a[1] - 36), (b[0] + 18, b[1])])
connect(('LS', 'HV2'), ('OI', '4'), COL['roomba'])
connect(('LS', 'HV3'), ('OI', '5'), COL['misc'], hvh(hv2[0] + 72))
connect(('ESP', L(27)), ('MPU', 'SCL'), COL['i2c'], hvh(e34[0] + 117))                        # GPIO5 SCL
connect(('ESP', L(26)), ('MPU', 'SDA'), COL['i2c'], hvh(e34[0] + 99))                         # GPIO4 SDA
connect(('LD06', 'P5V'), ('CP', '5V'), COL['v5'])
connect(('LD06', 'GND'), ('CP', 'GND'), COL['gnd'])
connect(('LD06', 'TX'), ('CP', 'RXD'), COL['uart2'])
connect(('LD06', 'PWM'), ('LD06', 'GND'), COL['gnd'], lambda a, b: [(a[0] + 18, a[1]), (a[0] + 18, b[1])])

# ============================ NEW: rear cliff via LS1 channel 4 ===========
connect(('ESP', L(29)), ('LS', 'LV4'), COL['sens'])                                           # GPIO6 -> LV4 (straight)
connect(('LS', 'HV4'), ('CLIFF', 'pin1'), COL['sens'], lambda a, b: [(a[0] + 9, a[1]), (a[0] + 9, b[1] + 18), (b[0], b[1] + 18)])
connect(('CLIFF', 'pin2'), ('GNDB', 'B8'), COL['gnd'], lambda a, b: [(a[0], b[1] - 54), (b[0], b[1] - 54)])
connect(('GNDB', 'B1'), ('GND', 'G16'), COL['gnd'], lambda a, b: [(a[0], a[1] - 9), (a[0] - 18, a[1] - 9), (a[0] - 18, b[1] - 9), (b[0], b[1] - 9)])

# ============================ NEW: TFT (ESP pins 6-12 left, 24/25 right) ===
tft_left = [(6, 'CS'), (7, 'T_CS'), (9, 'SCK'), (10, 'SDI'), (11, 'SDO'), (12, 'DC')]
for k, (pin, tp) in enumerate(tft_left):
    cx = XL - 90 + 9 * k                       # outer pin -> outer channel
    jy = 540 + 9 * k
    connect(('ESP', L(pin)), ('TFT', tp), COL['spi'] if k % 2 == 0 else COL['spi2'],
            lambda a, b, cx=cx, jy=jy: [(cx, a[1]), (cx, jy), (b[0], jy)])
for a_, b_ in (('SCK', 'T_CLK'), ('SDI', 'T_DIN'), ('SDO', 'T_DO')):                         # shared SPI jumpers
    connect(('TFT', a_), ('TFT', b_), COL['misc'], lambda a, b: [(a[0], a[1] - 9), (b[0], b[1] - 9)])
connect(('ESP', L(24)), ('TFT', 'RESET'), COL['spi'], lambda a, b: [(a[0] + 18, a[1]), (a[0] + 18, 594), (b[0], 594)])   # GPIO1
connect(('ESP', L(25)), ('TFT', 'LED'), COL['spi2'], lambda a, b: [(a[0] + 27, a[1]), (a[0] + 27, 603), (b[0], 603)])    # GPIO2 PWM
connect(('TFT', 'VCC'), ('LDO', 'VOUT'), COL['v33'], lambda a, b: [(a[0], a[1] + 27), (b[0] + 9, a[1] + 27), (b[0] + 9, b[1])])
connect(('TFT', 'GND'), ('GND', 'G11'), COL['gnd'], lambda a, b: [(a[0], b[1] - 27), (b[0], b[1] - 27)])

# ============================ NEW: sonar + ToF (ESP pins 14-16) ============
# corridor below the sensors at y = 520..540; wires come up into the sensor header pins
connect(('ESP', L(14)), ('SONAR', 'ECHO'), COL['sens'], lambda a, b: [(XL - 27, a[1]), (XL - 27, 521), (b[0], 521)])     # GPIO35
connect(('ESP', L(15)), ('SONAR', 'TRIG'), COL['sens'], lambda a, b: [(XL - 18, a[1]), (XL - 18, 512), (b[0], 512)])     # GPIO36
connect(('ESP', L(16)), ('TOF', 'connector8'), COL['sens'], lambda a, b: [(XL - 9, a[1]), (XL - 9, 530), (b[0], 530)])   # GPIO37 -> INT
connect(('MPU', 'SDA'), ('TOF', 'connector6'), COL['i2c'], lambda a, b: [(a[0] - 27, a[1]), (a[0] - 27, 539), (b[0], 539)])
connect(('MPU', 'SCL'), ('TOF', 'connector7'), COL['i2c'], lambda a, b: [(a[0] - 36, a[1]), (a[0] - 36, 548), (b[0], 548)])
connect(('SONAR', 'VCC'), ('V33', '3V3'), COL['v33'], lambda a, b: [(a[0], 602), (b[0], 602)])
connect(('TOF', 'connector5'), ('V33', '3V4'), COL['v33'], lambda a, b: [(a[0], 620), (b[0], 620)])
connect(('SONAR', 'GND'), ('GNDB', 'B2'), COL['gnd'], lambda a, b: [(a[0], 593), (b[0], 593)])
connect(('TOF', 'connector4'), ('GNDB', 'B3'), COL['gnd'], lambda a, b: [(a[0], 611), (b[0], 611)])
