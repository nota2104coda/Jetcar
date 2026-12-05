# Notes: carry the existing notes over (with the FIXES below), replace the pin-map note, add notes for the new devices.
HTML_HEAD = ('<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.0//EN" "http://www.w3.org/TR/REC-html40/strict.dtd">\n'
             '<html><head><meta name="qrichtext" content="1" /><meta charset="utf-8" /><style type="text/css">\n'
             'p, li { white-space: pre-wrap; }\n</style></head><body style=" font-family:\'Droid Sans\'; font-size:8pt; font-weight:400; font-style:normal;">\n')
def H(title, *paras):
    out = f'<p style="margin:0px;"><span style=" font-weight:700;">{title}</span></p>'
    out += ''.join(f'<p style="margin:0px;">{p}</p>' for p in paras)
    return HTML_HEAD + out + '</body></html>'

GENERATED_NOTES = ('ESP32-S3-PICO PIN MAP', 'REAR SENSORS + DISPLAY', '+3V3 RAIL (PS3)', 'BREADBOARD BUILD', 'SO-ARM101 ARM',
                   'WIRING METHOD', 'XT30 X', 'SWITCHES')
_src = ET.parse(glob.glob(os.path.join(SRC, '*.fz'))[0]).getroot()
# Corrections to the hand-written notes: the robot is a 690, with the pack data from its label (2026-11-29).
FIXES = (('ROOMBA 970', 'ROOMBA 690'), ('Roomba 970 base', 'Roomba 690 base'),
         ('Roomba 970 pack: Li-ion 4S, 14.4 V nominal, 12.0 V empty', 'Roomba 690 pack: Li-ion, 14.4 V nominal, 2600 mAh (about 37 Wh); 4S assumed: 12.0 V empty'),
         (' (If your pack really is 18.4 V nominal / 5S, 21 V full, everything below still works: PS1 and PS2 accept up to 30-40 V.)', ''))
# Nilight panel replaces the branch toggles; X1 moved after F1 (2026-11-30)
FIXES += (('-&gt; <b>SW1 master 10 A DC</b> -&gt; two branches:', '-&gt; X1 (XT30) -&gt; <b>SW1 master 10 A DC</b> -&gt; Nilight panel -&gt; branches (arm: see its note):'),
          ('Jetson: SW2 (5 A DC) -&gt; F2', 'Jetson: panel S1 -&gt; F2'), ('MCU/sensors: SW3 -&gt; F3', 'MCU/sensors: panel S2 -&gt; F3'),
          ('SMBJ24A TVS across PS1 input, reverse-polarity keyed connector (XT30) at the tap.', 'SMBJ24A TVS across PS1 input.'),
          ('16 AWG for BT1..SW1 and the Jetson branch, 20-22 AWG for the 5 V branch', '16 AWG for all battery-voltage power wiring, 18-20 AWG for PS2 -&gt; +5V bus'),
          ('follows SW2 (Jetson switch)', 'follows panel S1 (Jetson switch)'))
FIXES += (('F1 7.5 A', 'F1 3 A'),)   # pack limit assumed 1.5C = 3.9 A in total, Roomba included
KEPT = 0
for i in _src.find('instances'):
    if i.get('moduleIdRef') != 'NoteModuleID': continue
    g = i.find('views/breadboardView/geometry'); text = i.findtext('text') or ''
    if any(t in text for t in GENERATED_NOTES): continue   # regenerated below
    for _o, _n in FIXES: text = text.replace(_o, _n)
    note(float(g.get('x')), float(g.get('y')), float(g.get('width')), float(g.get('height')), text); KEPT += 1
assert KEPT == 6, KEPT

note(2130, -600, 440, 330, H(
    'ESP32-S3-PICO PIN MAP (header pin -&gt; GPIO)  rev 2026-11-25',
    'p1  GPIO11 UART0 RX &lt;- LD2450 TX | p2 GPIO12 UART0 TX -&gt; LD2450 RX',
    'p4  GPIO13 UART1 TX -&gt; Jetson pin 10 | p5 GPIO14 UART1 RX &lt;- Jetson pin 8',
    'p6  GPIO15 TFT CS | p7 GPIO16 TOUCH T_CS | p9 GPIO17 SPI SCK | p10 GPIO18 SPI MOSI',
    'p11 GPIO33 SPI MISO | p12 GPIO34 TFT DC',
    'p14 GPIO35 sonar ECHO | p15 GPIO36 sonar TRIG | p16 GPIO37 VL53L5CX INT',
    'p17 GPIO38 spare (VL53L5CX LPn if needed; board pull-up keeps it enabled)',
    'p24 GPIO1 TFT RESET | p25 GPIO2 TFT LED (PWM) | p35 GPIO10 TOUCH T_IRQ (optional, not wired)',
    'p26 GPIO4 SDA, p27 GPIO5 SCL -&gt; MPU6050 0x68 + VL53L5CX 0x29 (400 kHz-1 MHz)',
    'p29 GPIO6 rear cliff IN &lt;- LS1 ch4 | p31 GPIO7 BRC | p32 GPIO8 Roomba RX | p34 GPIO9 Roomba TX',
    'p36 3V3 -&gt; LS1 LV only | p39 VSYS &lt;- D1 &lt;- +5V | ' + ('p3 GND -&gt; Jetson pin 14 | p13 GND -&gt; breadboard GND rail' if VARIANT == 'breadboard' else 'p8 GND -&gt; Jetson pin 6 | p23 GND -&gt; GND bus'),
    'Matches ROOMBA_MCU_ESP32S3_40PIN in RobotCarPinDefinitionsAndMore.h.',
    'TBD: GPIO33-37 assume a quad-PSRAM ESP32-S3 (octal-PSRAM variants reserve them). Labels near pins 18-22 of the Fritzing art are unreliable.'))

note(1960, 330, 400, 230, H(
    'REAR SENSORS + DISPLAY (added 2026-11-25)',
    '<b>Rear sonar</b>: 3.3 V-capable module (RCWL-1601 / HC-SR04P class), VCC from +3V3 bus so ECHO is 3.3 V -&gt; direct to GPIO35. Do NOT power it from 5 V without a divider/shifter on ECHO.',
    '<b>Rear cliff</b> ("sailfish" part TBD, drawn as FC-51 IR module): powered from +5V, digital OUT is 5 V -&gt; LS1 channel 4 (HV4 -&gt; LV4) -&gt; GPIO6. If the module runs on 3.3 V, it could go direct instead.',
    '<b>VL53L5CX</b> (SparkFun SEN-18642): shares I2C with the MPU6050 (0x29 vs 0x68, no clash). ~86 KB firmware is loaded over I2C at every boot, so run the bus at 400 kHz-1 MHz. Both boards carry I2C pull-ups, which end up in parallel; if the combined value gets too low (stronger than ~1 k), disable one set with its solder jumper. INT -&gt; GPIO37.',
    '<b>TFT</b>: SPI2 on GPIO17/18/33, CS GPIO15, DC GPIO34, RESET GPIO1, backlight GPIO2 (PWM). Touch shares SPI (T_CLK/T_DIN/T_DO jumpered), T_CS GPIO16. Powered from +3V3 (works whether or not the module has its own regulator).'))

note(230, 470, 400, 100, H(
    '+3V3 RAIL (PS3)',
    'New 3.3 V loads (TFT ~80 mA backlight, VL53L5CX, sonar) run from PS3 on the +5V bus, not the ESP32-S3-Pico 3V3 pin, whose regulator current budget is TBD.',
    'Keep LS1 LV on the ESP32 3V3 pin so the shifter reference tracks the MCU supply.'))

note(-630, 885, 790, 175, H(
    'SO-ARM101 ARM (added 2026-11-27)',
    '<b>Power</b>: SW1 -&gt; panel S3 -&gt; F4 5 A -&gt; PS4 12 V buck -&gt; servo bus adapter DC input -&gt; servo V+. The 4S pack reaches 16.8 V full, above the 12 V servo rating, so the servos never see raw battery. Servo return is a heavy wire to the GND bus, then back through X1, so unplugging X1 disconnects it too.',
    '<b>Data</b>: 6 x Feetech STS3215 daisy-chained on one half-duplex bus, IDs 1-6 = shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper (LeRobot defaults). Adapter USB-C -&gt; Jetson USB-A (no ESP32 involvement). Servo 3-pin connector order TBD: check the servo/adapter labels.',
    '<b>Check</b>: pack limit ASSUMED 1.5C = 3.9 A for Roomba + payload (not from a datasheet), so F1 is 3 A (provisional). Jetson + 5 V rail + arm at full load exceed it: cap Jetson power and servo torque, and do not move the arm while driving. F2/F4 (5 A) are above F1, so an arm overload can blow F1 and cut the Jetson: resize F4 (TBD). Keep S3 off and do not run the arm from this pack until this is resolved.'))

note(200, 330, 470, 132, H(
    'SWITCHES (Nilight 5-gang panel, 2026-11-30)',
    'SW1 (separate, >= 10 A DC; COM in, L2 = ON) also cuts the panel. Panel: S1 Jetson | S2 MCU + sensors | S3 arm (keep off) | S4 and S5 not connected: S4 may feed the voltmeter / sockets (TBD).',
    'On: SW1, S2, S1. Off: shut the Jetson down first, then S1, S2, SW1. Panel outputs carry BATTERY voltage: never use one as the ESP32 wake signal (use a separate low-voltage switch). Leave the sockets unused.',
    '<b>Before use</b>: check it is rated for 16.8 V DC; trace its feeds with a meter.').replace('>=', '&gt;='))

note(-1240, -620, 580, 350, H(
    'WIRING METHOD (no soldering)  updated 2026-11-30',
    '<b>Thick lines</b> = power wiring, 16 AWG silicone. <b>X1 is the only XT30</b>: BT1 -&gt; F1 (inline, as close to the tap as possible) -&gt; X1 -&gt; SW1. Battery - also goes through X1. Use ready-made pigtails (XT30 contacts are solder cups), with the socket half (recessed contacts) on the battery side.',
    'All payload power returns, PS4 included, join at the GND WAGOs on the payload side of X1. The Roomba OI cable is also a ground path: switch off and unplug OI before X1; reconnect X1 before OI.',
    '<b>Fuses and joints</b>: inline holders F2, F3, F4 sit right after panel outputs S1, S2, S3, then go to the converter screw terminals with ferrules. Panel terminals TBD: use matching insulated crimp connectors. Join pigtail and fuse leads with WAGO 221 or sized butt splices. Pick PS1/PS2/PS4 modules with screw terminals.',
    '<b>WAGO 221</b>: GND, +5V and +3V3 buses. Keep + and - in separate, labelled blocks; fix the blocks to the deck, tie the wires nearby, strip to the marked length and tug-test. Do not use one as the battery disconnect. Check polarity with a meter before connecting each converter.',
    '<b>DC plugs</b>: PS1 -&gt; Jetson J16 via a 5.5 x 2.5 mm plug with screw terminals (J1). PS4 -&gt; servo adapter via a DC plug with screw terminals (jack size TBD, often 5.5 x 2.1 mm).',
    '<b>Thin lines</b> = Dupont jumper wires: everything on the breadboard, sensors, ESP32 &lt;-&gt; Jetson 40-pin header, CP2104 &lt;-&gt; LD06 (ZH1.5-to-Dupont lead). Keep Dupont to about 1 A per wire; PS2 -&gt; +5V bus (up to 3 A) is drawn thick: 18-20 AWG with ferrules.',
    '<b>Supplied cables</b>: servo chain uses the SO-ARM101 kit 3-pin servo leads; adapter -&gt; Jetson is a USB-C cable.',
    '<b>TBD</b>: solder-free tap on the Roomba 690 pack contacts, and the Roomba OI mini-DIN 7 plug (most are solder type; a ready-made mini-DIN 7 lead cut to length + ferrules avoids it).'))

if VARIANT == 'breadboard':
    note(1960, 580, 400, 275, H(
        'BREADBOARD BUILD (same circuit as wiring-Roomba-Jetson-esp32.fzz)',
        'BB1 full-size 830-hole breadboard. ESP32-S3-Pico straddles the centre gap: pins 1-20 in row C, pins 40-21 in row H (cols 24-43), leaving 2 free holes per pin (A/B and I/J).',
        'LS1 straddles the gap in cols 14-19 (LV row G, HV row E). MPU6050 in cols 47-54, pins in row F. D1 in row J, anode col 21, cathode col 25 = VSYS.',
        'Rails: top Z = +5V, Y = GND; bottom W = +5V, X = GND. Linked at the right end, fed from the +5V bus and GND bus B. LS1 HV/GND, D1, MPU, cliff, OI GND and LD2450 power come off the rails.',
        'ESP GND pins are common inside the module: pin 13 goes to the GND rail and pin 3 to Jetson pin 14 (GND) as the UART reference, instead of pins 23 and 8 in the main drawing.',
        'Jumpers above row J: GPIO6/7/8/9 + 3V3 to LS1 LV, I2C to the MPU, TFT RESET/LED (these drop through empty cols 44-46).',
        'LD2450, Roomba OI connector and cliff sensor are moved next to the board; everything else is where it is in the main drawing.'))
