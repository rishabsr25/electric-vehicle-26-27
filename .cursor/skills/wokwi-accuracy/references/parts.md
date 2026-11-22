# Verified Wokwi parts

Add a row only after opening the part page. Pages checked on 2026-11-20.

## Used in diagram.json

| Type | Pins | Attrs | Source |
|---|---|---|---|
| `board-pi-pico-2w` | Same pin-out as `board-pi-pico-2`: GP0–GP22, GP26–GP28, GND.1–GND.8, VSYS, VBUS, 3V3. Hidden pins TP4 (GP23) and TP5 (GP25 and the plain Pico 2 LED). `3V3_EN`, `RUN`, and `ADC_VREF` are not simulated. On the real Pico 2 W the onboard LED is WL_GPIO0, reached in MicroPython as `Pin("LED")`. | none listed on the 2 W page | https://docs.wokwi.com/parts/board-pi-pico-2w and https://docs.wokwi.com/parts/board-pi-pico-2 |
| `wokwi-text` | no pins | `text` | https://docs.wokwi.com/parts/wokwi-text |
| `chip-motor` | Left side, top to bottom: M+, M−, GND, VCC, A, B. Right side is empty. This is a connector drawing only. The wasm file is a copy of the inverter chip and does not spin a motor. | none | https://docs.wokwi.com/chips-api/chip-json |
| `wokwi-pushbutton` | `1.l`, `1.r`, `2.l`, `2.r`. Contact 1 and contact 2 connect only while the button is pressed. `1.l` is always tied to `1.r`, and `2.l` is always tied to `2.r`. | `color`, `xray`, `label`, `key`, `bounce` | https://docs.wokwi.com/parts/wokwi-pushbutton |
| `chip-battery` | `+` on the left, `-` on the right. Drawing only. `https://docs.wokwi.com/parts/wokwi-battery` was 404 on 2026-11-21. The wasm file does not produce a voltage. | none | https://docs.wokwi.com/chips-api/chip-json |

GND.1 through GND.8 are physical pins 3, 8, 13, 18, 23, 28, 33, and 38. Pin 38, next to VSYS, is GND.8.

## Checked, not placed

| Type | Pins | Attrs | Source |
|---|---|---|---|
| `wokwi-mpu6050` | VCC, GND, SCL, SDA, AD0, INT. XDA and XCL are unused. Address 0x68, or 0x69 with AD0 tied to VCC. | accelX, accelY, accelZ, rotationX, rotationY, rotationZ, temperature | https://docs.wokwi.com/parts/wokwi-mpu6050 |
| `wokwi-ky-040` | CLK, DT, SW, VCC, GND. 20 steps per revolution. | none listed | https://docs.wokwi.com/parts/wokwi-ky-040 |

## Not a Wokwi part

| Wanted part | Check | Result |
|---|---|---|
| Axial diode | https://docs.wokwi.com/parts/wokwi-diode | 404 on 2026-11-20. Do not invent a type. |
| Buck converter | no part page found | Do not draw it. |
| TB6612FNG | no built-in type | Do not invent `wokwi-tb6612`. Ask before using a custom chip. |
