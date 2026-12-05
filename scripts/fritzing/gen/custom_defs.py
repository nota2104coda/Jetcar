# Custom block parts (exec'd from build.py). Pin sides face their wiring destinations.
custom('batt', module_id='jetcar_roomba690_battery_tap', title='ROOMBA 690 BATTERY',
       lines=['Li-ion 14.4 V, 2600 mAh', '(4S: 12.0 - 16.8 V)', 'tap at pack connector', '(NOT the OI mini-DIN Vpwr)'],
       pins=[('BAT+', 'R', 'Battery positive'), ('BAT-', 'R', 'Battery negative')],
       body_w=144, body_h=72, color='#5b3a8c', label='BT',
       description='Tap on the Roomba 690 main battery pack terminals / harness, downstream of the pack BMS.')
custom('bbst', module_id='jetcar_buckboost_19v', title='PS1 DC-DC BUCK-BOOST',
       lines=['IN 8-30 V  ->  OUT 19.0 V', '>= 4 A (80 W), common GND', 'non-isolated, non-inverting'],
       pins=[('VIN+', 'L'), ('VIN-', 'L'), ('VOUT+', 'R'), ('VOUT-', 'R')],
       body_w=153, body_h=54, color='#1f6f4a', label='PS', bus=['VIN-', 'VOUT-'],
       description='Automatic buck-boost module, e.g. 8-36V in / 19V 4-5A out. Keeps Jetson at 19V over the full battery range.')
custom('ld2450', module_id='jetcar_hlk_ld2450', title='HLK-LD2450',
       lines=['24 GHz radar', 'VCC 5 V, >200 mA', 'UART 3.3 V, 256000 8N1'],
       pins=[('TX', 'R'), ('RX', 'R'), ('5V', 'B'), ('GND', 'B')],
       body_w=108, body_h=72, color='#2a2a2a', label='U',
       description='Hi-Link HLK-LD2450. 5V supply, 3.3V UART at 256000 8N1. Header order on module: 5V, GND, TX, RX.')
custom('ld06', module_id='jetcar_ldrobot_ld06', title='LDROBOT LD06',
       lines=['2D LiDAR', 'P5V 180 mA (300 mA start)', 'UART 3.3 V, 230400', 'ZH1.5-4P: 1 Tx 2 PWM 3 GND 4 P5V'],
       pins=[('P5V', 'R'), ('GND', 'R'), ('PWM', 'R'), ('TX', 'R')],
       body_w=144, body_h=81, color='#333333', label='U',
       description='LD06 ZH1.5T-4P: 1 Tx, 2 PWM, 3 GND, 4 P5V. PWM tied to GND = internal 10Hz speed control.')
custom('cp2104', module_id='jetcar_cp2104_usb_uart', title='CP2104 USB-UART',
       lines=['USB cable -> Jetson USB-A', '/dev/serial/by-id/', 'usb-Silicon_Labs_CP2104..'],
       pins=[('5V', 'L'), ('GND', 'L'), ('TXD', 'L'), ('RXD', 'L')],
       body_w=135, body_h=81, color='#7a1f1f', label='U',
       description='CP2104 USB-to-UART bridge module. 5V pin is USB VBUS from the Jetson (powers the LD06).')
custom('gnd', module_id='jetcar_gnd_bus_16', title='GND BUS  (star point, 0 V)',
       pins=[(f'G{i+1}', 'T') for i in range(16)], body_w=297, body_h=36, color='#1a1a1a', label='GND', bus=True,
       description='Common ground bus bar / WAGO blocks. Single heavy return to battery negative.')
custom('v5', module_id='jetcar_5v_bus_8', title='+5V BUS',
       pins=[(f'5V{i+1}', 'T') for i in range(8)], body_w=153, body_h=36, color='#b01c1c', label='5V', bus=True,
       description='+5V sensor/MCU rail (from LM2596, switched by panel S2).')
custom('v33', module_id='jetcar_3v3_bus_6', title='+3V3 BUS',
       pins=[(f'3V{i+1}', 'T') for i in range(6)], body_w=126, body_h=36, color='#d9661c', label='3V3', bus=True,
       description='+3.3V rail for the new 3.3 V peripherals (from PS3), so the ESP32-S3-Pico regulator only feeds the ESP32 and the LS1 reference.')
custom('ldo', module_id='jetcar_3v3_regulator', title='PS3 3.3 V REG',
       lines=['5 V -> 3.3 V, >= 800 mA', 'e.g. AMS1117-3.3 module', 'or small 3.3 V buck'],
       pins=[('VIN', 'L'), ('GND', 'B'), ('VOUT', 'R')],
       body_w=117, body_h=54, color='#a0522d', label='PS',
       description='3.3 V regulator for TFT, VL53L5CX and the 3.3 V sonar. Exact part TBD.')
custom('tft', module_id='jetcar_tft24_ili9341', title='2.4" TFT 240x320 SPI',
       lines=['ILI9341 + XPT2046 touch (assumed 14-pin module)', 'logic 3.3 V only  -  pin labels TBD, check module',
              'T_CLK/T_DIN/T_DO jumpered to SCK/SDI/SDO (shared SPI)'],
       pins=[('CS', 'T'), ('T_CS', 'T'), ('SCK', 'T'), ('T_CLK', 'T'), ('SDI', 'T', 'MOSI'), ('T_DIN', 'T'),
             ('SDO', 'T', 'MISO'), ('T_DO', 'T'), ('DC', 'T', 'DC / RS'), ('RESET', 'T'), ('LED', 'T', 'Backlight'),
             ('T_IRQ', 'T'), ('VCC', 'B'), ('GND', 'B')],
       body_w=252, body_h=81, color='#1d3557', label='DISP',
       description='2.4 inch 240x320 SPI TFT, assumed ILI9341 controller with XPT2046 resistive touch. Confirm pinout against the actual module.')
custom('gndb', module_id='jetcar_gnd_bus_b_8', title='GND BUS B (rear sensors)',
       pins=[(f'B{i+1}', 'T') for i in range(8)], body_w=171, body_h=36, color='#1a1a1a', label='GND', bus=True,
       description='Local ground bar for the rear sensors, linked to the main GND star point by one wire.')
custom('buck12', module_id='jetcar_buck_12v_arm', title='PS4 DC-DC BUCK 12 V',
       lines=['IN 12-16.8 V -> OUT 12.0 V', '>= 5 A, common GND', 'part TBD'],
       pins=[('VIN+', 'L'), ('VIN-', 'L'), ('VOUT+', 'R'), ('VOUT-', 'R')],
       body_w=153, body_h=54, color='#8a5a00', label='PS', bus=['VIN-', 'VOUT-'],
       description='Step-down converter for the SO-ARM101 servos: the 4S battery reaches 16.8 V full, above the 12 V servo rating. Non-isolated. Part TBD.')
custom('svadp', module_id='jetcar_bus_servo_adapter', title='SERVO BUS ADAPTER',
       lines=['Waveshare Bus Servo Adapter (A)', 'or Feetech FE-URT-1 (model TBD)', 'USB-C cable -> Jetson USB-A',
              'half-duplex TTL bus, 1 Mbps', 'servo V+ = DC input (pass-through)'],
       pins=[('VIN+', 'L', 'DC input +12 V'), ('VIN-', 'L', 'DC input GND'),
             ('V+', 'R', 'Servo bus V+'), ('GND', 'R', 'Servo bus GND'), ('DATA', 'R', 'Servo bus data (half duplex)')],
       body_w=162, body_h=81, color='#14505a', label='U', bus=[['VIN+', 'V+'], ['VIN-', 'GND']],
       description='USB to Feetech STS bus adapter used by the SO-ARM101 (LeRobot). Servo power comes from the DC input.')
SO101_JOINTS = ['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll', 'gripper']
for _n, _j in enumerate(SO101_JOINTS, 1):
    custom(f'sts{_n}', module_id=f'jetcar_sts3215_id{_n}', title=f'STS3215   ID {_n}',
           lines=[_j, '12 V bus servo'],
           pins=[('V+', 'L', 'Bus in V+'), ('GND', 'L', 'Bus in GND'), ('D', 'L', 'Bus in data'),
                 ('V+', 'R', 'Bus out V+'), ('GND', 'R', 'Bus out GND'), ('D', 'R', 'Bus out data')],
           body_w=117, body_h=72, color='#3a3a3a', label='M', bus=[['V+'], ['GND'], ['D']],
           description=f'Feetech STS3215 (12 V) bus servo, SO-ARM101 joint {_j}, ID {_n}. The two 3-pin ports are wired through; connector pin order TBD (check the servo).')
custom('xt30', module_id='jetcar_xt30_pair', title='X1 XT30',
       pins=[('B+', 'L', 'Battery side +, after F1'), ('B-', 'L', 'Battery side -'),
             ('P+', 'R', 'Payload side +'), ('P-', 'R', 'Payload side -')],
       body_w=54, body_h=54, color='#b8860b', label='X', bus=[['B+', 'P+'], ['B-', 'P-']],
       description='XT30 plug and socket pair (ready-made pigtails). Socket (recessed contacts) on the battery side. Drawn mated.')
custom('panel', module_id='jetcar_nilight_5gang_panel', title='NILIGHT PANEL',
       lines=['5 switches, no branch fuses shown', 'internal wiring TBD: test it'],
       pins=[('IN+', 'L', 'Common + feed (assumed, TBD)'), ('S1 JETSON', 'R', 'Switch 1 output'), ('S2 MCU', 'R', 'Switch 2 output'),
             ('S3 ARM', 'R', 'Switch 3 output'), ('S4 n/c', 'R', 'Switch 4: may feed the voltmeter/sockets (TBD)'),
             ('S5 n/c', 'R', 'Switch 5 output, spare (battery voltage)'), ('IN-', 'B', 'Common - for LEDs, voltmeter and sockets (assumed, TBD)')],
       body_w=126, body_h=162, color='#222222', label='SW',
       description='Nilight 5-gang rocker panel (Amazon UK B08H5M4XTG) with voltmeter, 2 x USB and 12 V socket. Listing not readable: internal wiring, ratings, fuses and voltage range are TBD.')
