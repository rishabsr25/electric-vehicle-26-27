"""Pin map for the car. This matches AGENTS.md.

Wokwi's name for the Pico 3V3(OUT) pin is 3V3.
GND.8 is physical pin 38, the ground next to VSYS.
"""

SIGNALS = {
    "tb6612_stby": "GP5",
    "motor_a_in1": "GP2",
    "motor_a_in2": "GP3",
    "motor_a_pwm": "GP4",
    "motor_b_in1": "GP6",
    "motor_b_in2": "GP7",
    "motor_b_pwm": "GP8",
    "encoder_a_a": "GP10",
    "encoder_a_b": "GP11",
    "encoder_b_a": "GP12",
    "encoder_b_b": "GP13",
    "imu_sda": "GP14",
    "imu_scl": "GP15",
    "tb6612_vcc": "3V3",
    "vsys": "VSYS",
    "gnd_by_vsys": "GND.8",
    # Pin 3, the ground on the GP0 header.
    "gnd_header": "GND.1",
    # Pin 23, the ground between GP18 and GP17. The black wire uses this one.
    "gnd_pin23": "GND.5",
}

# Confirmed on https://docs.wokwi.com/parts/board-pi-pico-2
# The 2 W page says it uses this same pin-out.
WOKWI_PICO_PINS = {
    *(f"GP{n}" for n in range(0, 23)),
    "GP26",
    "GP27",
    "GP28",
    *(f"GND.{n}" for n in range(1, 9)),
    "VSYS",
    "VBUS",
    "3V3",
    "TP4",
    "TP5",
}
