# Breadboard variant (exec'd from build.py with VARIANT == 'breadboard').
# Same circuit as layout.py, but the ESP32-S3-Pico, LS1, MPU6050 and D1 plug into a full-size
# 830-hole breadboard. Rails: top Z = +5V, Y = GND; bottom X = GND, W = +5V (linked at the right end).
# Every off-board part keeps the position it has in layout.py unless noted.
def L(n): return f'connector{n-1}'          # ESP32-S3-Pico header pin n -> connector id

def _section(start, end):
    src = open(os.path.join(HERE, 'layout.py')).read()
    i = src.index(start); j = src.index(end, i)
    return src[i:j]

# Power chain (fuses, switches, PS1, PS2, Jetson) is shared verbatim with layout.py.
exec(_section('# ============================ POWER CHAIN', '# ============================ SIGNAL SIDE'))

# ============================ BREADBOARD ===================================
BBX, BBY = 1330, 150
place('BB', 'bboard', BBX, BBY, 'BB1 breadboard (830 holes)')
INST['BB']['title_hidden'] = True                               # no clear spot for the label; the BREADBOARD BUILD note names it
def cx(c): return pos('BB', 'pin1A')[0] + 9 * (c - 1)          # column x; half columns allowed
def ry(r): return pos('BB', f'pin3{r}' if r in 'WXYZ' else f'pin1{r}')[1]
def hole(c, r): return ('BB', f'pin{c}{r}')
ZY, YY, XY, WY = ry('Z'), ry('Y'), ry('X'), ry('W')
BOT = BBY + P('bboard').size()[1]                                # board bottom edge

# ESP32 straddles the centre gap: pins 1-20 in row C (cols 24-43), pins 40-21 in row H (cols 24-43).
place('ESP', 'esp32', 0, 0, 'ESP32-S3-Pico (Waveshare)', rot=-90)
seat('ESP', 'BB', L(1), 'pin24C', expect=[L(1), L(20), L(21), L(40)])
def ecol(n): return 23 + n if n <= 20 else 64 - n               # ESP header pin -> breadboard column
# LS1 across the gap to the left: LV row in G (cols 14-19: LV4 LV3 GND LV LV2 LV1), HV row in E.
place('LS', 'shifter', 0, 0, 'LS1 BSS138 shifter', rot=180)
seat('LS', 'BB', 'LV4', 'pin14G', expect=['LV1', 'LV2', 'LV3', 'LV', 'HV', 'HV1', 'HV2', 'HV3', 'HV4', 'connector9'])
# MPU6050 in the top half, pins in row F (cols 47-54: INT AD0 XCL XDA SDA SCL GND VCC), board hangs down.
place('MPU', 'mpu', 0, 0, 'MPU6050 (GY-521 breakout)', rot=90)
seat('MPU', 'BB', 'INT', 'pin47F', expect=['VCC', 'GND', 'SCL', 'SDA'])
# D1 in row J: anode col 21, cathode col 25 = VSYS (ESP pin 39).
place('D1', 'diode', 0, 0, 'D1 1N5817', rot=180)
seat('D1', 'BB', 'cathode', 'pin25J', expect=['anode'])
assert ecol(39) == 25 and ecol(36) == 28

# ============================ OFF-BOARD PARTS ==============================
place('LD2450', 'ld2450', 0, 0, 'LD2450 radar', rot=90)          # moved: left of the board, UART pins face down
align('LD2450', 'TX', 1262, 330)
place('OI', 'din7', 0, 0, 'Roomba OI mini-DIN 7', rot=180)       # moved: above the board's left end
align('OI', '4', cx(9.5), 120)
place('CLIFF', 'cliff', 0, 0, 'Rear cliff (TBD)')                # moved: next to the OI connector
align('CLIFF', 'pin1', cx(19.5), 120)
place('CP', 'cp2104', 877.5, -463.5, 'CP2104 USB-UART')
place('LD06', 'ld06', 643.5, -463.5, 'LD06 LiDAR')
place('TFT', 'tft', 0, 0, 'TFT 2.4in ILI9341');   align('TFT', 'CS', 1170, 630)
place('SONAR', 'sonar', 0, 0, 'Rear sonar 3.3V'); align('SONAR', 'VCC', 1458, 560)
place('TOF', 'tof', 0, 0, 'VL53L5CX ToF', rot=180); align('TOF', 'connector8', 1739, 504)
place('V5', 'v5', 0, 0, '+5V bus');      align('V5', '5V1', 820, 810)
place('LDO', 'ldo', 0, 0, 'PS3 3.3V reg'); align('LDO', 'VIN', 1098, 870)
place('V33', 'v33', 0, 0, '+3V3 bus');   align('V33', '3V1', 1530, 666)
place('GND', 'gnd', 0, 0, 'GND bus');    align('GND', 'G1', 760, 1080)
place('GNDB', 'gndb', 0, 0, 'GND bus B'); align('GNDB', 'B1', 1692, 666)

# ============================ WIRES: power chain (shared) ==================
exec(_section('# ============================ WIRES: power (unchanged topology)', '# ============================ 5 V / 3.3 V / GND distribution'))

# ============================ rails: feeds and links =======================
JUMP = '#2a6fd6'                                                  # short on-board jumpers to rails
connect(('V5', '5V7'), hole(55, 'Z'), COL['v5'], lambda a, b: [(a[0], 765), (1939, 765), (1939, 131), (b[0], 131)])
connect(('GNDB', 'B8'), hole(57, 'Y'), COL['gnd'], lambda a, b: [(a[0], 640), (1930, 640), (1930, 140), (cx(56), 140), (cx(56), b[1])])
connect(hole(61, 'Y'), hole(61, 'X'), COL['gnd'], lambda a, b: [(cx(62.5), a[1]), (cx(62.5), b[1])])
connect(hole(61, 'Z'), hole(61, 'W'), COL['v5'], lambda a, b: [(cx(63.5), a[1]), (cx(63.5), b[1])])

# ============================ 3.3 V / sensor power (as layout.py) ==========
connect(('V5', '5V8'), ('LDO', 'VIN'), COL['v5'], lambda a, b: [(a[0], a[1] - 9), (b[0] - 18, a[1] - 9), (b[0] - 18, b[1])])
connect(('LDO', 'GND'), ('GND', 'G10'), COL['gnd'], lambda a, b: [(a[0], b[1] - 18), (b[0], b[1] - 18)])
connect(('LDO', 'VOUT'), ('V33', '3V1'), COL['v33'], lambda a, b: [(1440, a[1]), (1440, b[1] - 18), (b[0], b[1] - 18)])
connect(('GNDB', 'B1'), ('GND', 'G16'), COL['gnd'], lambda a, b: [(a[0], a[1] - 9), (a[0] - 18, a[1] - 9), (a[0] - 18, b[1] - 9), (b[0], b[1] - 9)])
connect(('TFT', 'VCC'), ('LDO', 'VOUT'), COL['v33'], lambda a, b: [(a[0], a[1] + 27), (b[0] + 9, a[1] + 27), (b[0] + 9, b[1])])
connect(('TFT', 'GND'), ('GND', 'G11'), COL['gnd'], lambda a, b: [(a[0], b[1] - 27), (b[0], b[1] - 27)])
connect(('SONAR', 'VCC'), ('V33', '3V3'), COL['v33'], lambda a, b: [(a[0], 602), (b[0], 602)])
connect(('SONAR', 'GND'), ('GNDB', 'B2'), COL['gnd'], lambda a, b: [(a[0], 593), (b[0], 593)])
tv = pos('TOF', 'connector11')                                    # VCC on the (rotated) left-side header
connect(('TOF', 'connector11'), ('V33', '3V4'), COL['v33'], lambda a, b: [(tv[0] - 12, a[1]), (tv[0] - 12, 620), (b[0], 620)])
connect(('TOF', 'connector0'), ('GNDB', 'B7'), COL['gnd'], lambda a, b: [(a[0] + 11, a[1]), (a[0] + 11, 657), (b[0], 657)])

# ============================ on-board power jumpers =======================
connect(hole(21, 'F'), hole(21, 'W'), COL['v5'], lambda a, b: [(a[0], 244.5), (cx(20.5), 244.5), (cx(20.5), WY - 4.5), (b[0], WY - 4.5)])   # D1 anode
connect(hole(17, 'A'), hole(17, 'W'), COL['v5'], lambda a, b: [(a[0], 307.5), (cx(17.5), 307.5), (cx(17.5), WY - 4.5), (b[0], WY - 4.5)])  # LS1 HV
connect(hole(16, 'A'), hole(16, 'X'), COL['gnd'])                                                       # LS1 GND
connect(hole(ecol(13), 'A'), hole(ecol(13), 'X'), COL['gnd'])                                           # ESP GND (pin 13)
connect(hole(53, 'J'), hole(53, 'Y'), COL['gnd'])                                                       # MPU GND
connect(hole(54, 'J'), hole(54, 'Z'), COL['v5'], lambda a, b: [(a[0], 190.5), (cx(54.5), 190.5), (cx(54.5), ZY + 4.5), (b[0], ZY + 4.5)])  # MPU VCC
cl3, cl2 = pos('CLIFF', 'pin3'), pos('CLIFF', 'pin2')
connect(('CLIFF', 'pin3'), hole(21, 'Z'), COL['v5'], lambda a, b: [(a[0], b[1])])                       # cliff VCC
connect(('CLIFF', 'pin2'), hole(21, 'Y'), COL['gnd'], lambda a, b: [(a[0], b[1])])                      # cliff GND
connect(('OI', '6'), hole(11, 'Y'), COL['gnd'], lambda a, b: [(a[0], b[1])])                            # OI GND
l5, lg = pos('LD2450', '5V'), pos('LD2450', 'GND')
connect(('LD2450', '5V'), hole(3, 'Z'), COL['v5'], lambda a, b: [(a[0] - 13.5, a[1]), (a[0] - 13.5, 107), (b[0], 107)])        # above the board label
connect(('LD2450', 'GND'), hole(5, 'Y'), COL['gnd'], lambda a, b: [(a[0] - 22.5, a[1]), (a[0] - 22.5, 100), (cx(4.5), 100), (cx(4.5), b[1])])

# ============================ ESP <-> LS1 (top channel above row J) ========
T1, T2, T3, T4, T5 = 172, 176, 180, 184, 188
connect(hole(ecol(29), 'J'), hole(14, 'J'), COL['sens'], vhv(T1))      # GPIO6  -> LV4 (rear cliff)
connect(hole(ecol(31), 'J'), hole(15, 'J'), COL['misc'], vhv(T2))      # GPIO7  -> LV3 (BRC)
connect(hole(ecol(32), 'J'), hole(18, 'J'), COL['roomba'], vhv(T3))    # GPIO8  <- LV2 (Roomba TXD)
connect(hole(ecol(34), 'J'), hole(19, 'J'), COL['roomba'], vhv(T4))    # GPIO9  -> LV1 (Roomba RXD)
connect(hole(ecol(36), 'J'), hole(17, 'J'), COL['v33'], vhv(T5))       # 3V3    -> LV reference

# ============================ LS1 HV side -> OI + cliff ====================
connect(hole(14, 'D'), ('CLIFF', 'pin1'), COL['sens'], lambda a, b: [(a[0], 262.5), (cx(12.5), 262.5), (cx(12.5), 140), (b[0], 140)])
connect(hole(15, 'C'), ('OI', '5'), COL['misc'], lambda a, b: [(a[0], 271.5), (b[0], 271.5)])
connect(hole(18, 'B'), ('OI', '4'), COL['roomba'], lambda a, b: [(a[0], 280.5), (b[0], 280.5)])
o3 = pos('OI', '3')
connect(hole(19, 'A'), ('OI', '3'), COL['roomba'], lambda a, b: [(a[0], 289.5), (cx(8.5), 289.5), (cx(8.5), 128), (1380, 128), (1380, b[1] - 14), (b[0], b[1] - 14)])

# ============================ I2C + MPU6050 + ToF ===========================
connect(hole(ecol(27), 'J'), hole(52, 'J'), COL['i2c'], vhv(T1))       # GPIO5 SCL -> MPU SCL
connect(hole(ecol(26), 'J'), hole(51, 'J'), COL['i2c'], vhv(T2))       # GPIO4 SDA -> MPU SDA
connect(hole(52, 'H'), ('TOF', 'connector7'), COL['i2c'], lambda a, b: [(a[0], 217.5), (cx(55.5), 217.5), (cx(55.5), 480), (b[0], 480)])
connect(hole(51, 'I'), ('TOF', 'connector6'), COL['i2c'], lambda a, b: [(a[0], 208.5), (cx(56.5), 208.5), (cx(56.5), 489), (b[0], 489)])
connect(hole(ecol(16), 'A'), ('TOF', 'connector8'), COL['sens'], lambda a, b: [(a[0], 471), (b[0], 471)])   # GPIO37 INT

# ============================ UARTs (bottom row, left) =====================
connect(hole(ecol(1), 'A'), ('LD2450', 'TX'), COL['uart2'], lambda a, b: [(a[0], 345), (b[0], 345)])     # GPIO11 RX <- LD2450 TX
connect(hole(ecol(2), 'A'), ('LD2450', 'RX'), COL['uart'], lambda a, b: [(a[0], 354), (b[0], 354)])      # GPIO12 TX -> LD2450 RX
connect(hole(ecol(3), 'A'), ('JET', 'connector13'), COL['gnd'], lambda a, b: [(a[0], 363), (b[0], 363)])  # ESP GND (pin 3) -> Jetson pin 14 GND
connect(hole(ecol(4), 'A'), ('JET', 'connector9'), COL['uart'], lambda a, b: [(a[0], 372), (b[0], 372)])  # GPIO13 TX -> Jetson pin 10
connect(hole(ecol(5), 'A'), ('JET', 'connector7'), COL['uart2'], lambda a, b: [(a[0], 381), (b[0], 381)]) # GPIO14 RX <- Jetson pin 8
connect(('LD06', 'P5V'), ('CP', '5V'), COL['v5'])
connect(('LD06', 'GND'), ('CP', 'GND'), COL['gnd'])
connect(('LD06', 'TX'), ('CP', 'RXD'), COL['uart2'])
connect(('LD06', 'PWM'), ('LD06', 'GND'), COL['gnd'], lambda a, b: [(a[0] + 18, a[1]), (a[0] + 18, b[1])])

# ============================ TFT ==========================================
for k, (pin, tp) in enumerate([(6, 'CS'), (7, 'T_CS'), (9, 'SCK'), (10, 'SDI'), (11, 'SDO'), (12, 'DC')]):
    connect(hole(ecol(pin), 'A'), ('TFT', tp), COL['spi'] if k % 2 == 0 else COL['spi2'],
            lambda a, b, y=390 + 9 * k: [(a[0], y), (b[0], y)])
for a_, b_ in (('SCK', 'T_CLK'), ('SDI', 'T_DIN'), ('SDO', 'T_DO')):
    connect(('TFT', a_), ('TFT', b_), COL['misc'], lambda a, b: [(a[0], a[1] - 9), (b[0], b[1] - 9)])
# RESET / backlight leave the top row, run right in the channel and drop through empty columns 44-46.
connect(hole(ecol(24), 'J'), ('TFT', 'RESET'), COL['spi'], lambda a, b: [(a[0], T4), (cx(44.5), T4), (cx(44.5), 453), (b[0], 453)])
connect(hole(ecol(25), 'J'), ('TFT', 'LED'), COL['spi2'], lambda a, b: [(a[0], T3), (cx(45.5), T3), (cx(45.5), 462), (b[0], 462)])

# ============================ sonar ========================================
connect(hole(ecol(14), 'A'), ('SONAR', 'ECHO'), COL['sens'], lambda a, b: [(a[0], 577), (b[0], 577)])   # GPIO35
connect(hole(ecol(15), 'A'), ('SONAR', 'TRIG'), COL['sens'], lambda a, b: [(a[0], 586), (b[0], 586)])   # GPIO36
