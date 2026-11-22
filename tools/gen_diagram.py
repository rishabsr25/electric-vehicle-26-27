"""Build diagram.json from src/config.py.

board-pi-pico-2w pins:
https://docs.wokwi.com/parts/board-pi-pico-2w
https://docs.wokwi.com/parts/board-pi-pico-2

Breadboard hole names are {column}t.{a-e} and {column}b.{f-j}.
The parts doc page for the breadboard is not published (404).
These names are the ones Wokwi stores in diagram files.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import config  # noqa: E402

OUT = ROOT / "diagram.json"

# The photo is vertical: row 1 at the top, column a at the left.
# rotate 90 puts Wokwi column 1 at the top and the a-e strip on the left.
# Photo row R is Wokwi column R. Letters a-e are the t strip.
# Letters f-j are the b strip.
BREADBOARD_ROTATE = 90

# Fixed slots. Spacing is wide on purpose. Pixel size of each
# part was not measured, so these numbers only keep them apart.
LAYOUT = {
    "bb1": {
        "type": "wokwi-breadboard-half",
        "left": 0,
        "top": 40,
        "rotate": BREADBOARD_ROTATE,
    },
    # Second board for the remaining parts. Same rotation as bb1
    # so its a1 is also the top-left hole. The pixel width of a
    # rotated board was not measured, so this slot is a fixed gap.
    "bb2": {
        "type": "wokwi-breadboard-half",
        "left": 208,
        "top": 40,
        "rotate": BREADBOARD_ROTATE,
    },
    "pico": {
        "type": "board-pi-pico-2w",
        "left": 125,
        "top": -7,
        "rotate": 0,
    },
    "drv": {
        "type": "chip-tb6612",
        "left": 160,
        "top": 360,
        "rotate": 0,
    },
    # Four pins, counterclockwise from the top-left: IN+, OUT+, OUT-, IN-.
    # https://docs.wokwi.com/chips-api/chip-json
    "buck": {
        "type": "chip-buck",
        "left": 320,
        "top": -110,
        "rotate": 0,
    },
    # Top pin PLAIN (no band), bottom pin BAND. Same pin order as the
    # four-pin chip layout: top-left, then bottom-left.
    # https://docs.wokwi.com/chips-api/chip-json
    "diode": {
        "type": "chip-diode",
        "left": 280,
        "top": -50,
        "rotate": 0,
    },
    # Six-pin plug. Left side top to bottom matches the photo:
    # M+ red, M- black, GND green, VCC blue, A yellow, B white.
    # https://docs.wokwi.com/chips-api/chip-json
    # Wokwi has no motor. These boxes do not turn.
    # https://docs.wokwi.com/getting-started/supported-hardware
    "motor_a": {
        "type": "chip-motor",
        "left": 560,
        "top": 280,
        "rotate": 0,
    },
    "motor_b": {
        "type": "chip-motor",
        "left": 560,
        "top": 520,
        "rotate": 0,
    },
    # No Wokwi battery part. https://docs.wokwi.com/parts/wokwi-battery
    # was 404 on 2026-11-21. This box does not make a voltage.
    # https://docs.wokwi.com/chips-api/chip-json
    "bat": {
        "type": "chip-battery",
        "left": 320,
        "top": -280,
        "rotate": 0,
    },
    # https://docs.wokwi.com/parts/wokwi-pushbutton
    # Pins 1.l and 2.l are the two contacts. They connect only while pressed.
    "pwr": {
        "type": "wokwi-pushbutton",
        "left": 470,
        "top": -250,
        "rotate": 0,
        "attrs": {"color": "green", "label": "power", "bounce": "0", "key": "p"},
    },
}

# wokwi-text: https://docs.wokwi.com/parts/wokwi-text
# Wokwi has no arrow part. These labels are the arrows.
# Rishab's breadboard: his A1 is this diagram's J1.
# His + and - power rails are swapped relative to this drawing.
LABELS = {
    "note_j1": {
        "left": -100,
        "top": 20,
        "text": "J1 is your A1 -->",
    },
    "note_rails": {
        "left": -350,
        "top": 70,
        "text": "power rails: + and - are flipped on the real board --> ",
    },
    "note_diode": {
        "left": 500,
        "top": 160,
        "text": "bb2: plain end in c8, band in c12. Band goes to VSYS.",
    },
    "note_motor_a": {
        "left": 760,
        "top": 280,
        "text": "Left motor A on bb2 a16-a21. That is your j16-j21. red AO1, black AO2, green GND, blue 3V3, yellow GP10, white GP11.",
    },
    "note_motor_b": {
        "left": 760,
        "top": 520,
        "text": "Right motor B on bb2 f16-f21. That is your e16-e21. red BO1, black BO2, green GND, blue 3V3, yellow GP12, white GP13.",
    },
    "note_power": {
        "left": 470,
        "top": -330,
        "text": "Battery + goes straight to buck IN+. Button side 1 is GP27, side 2 is GND. Press and release starts the run.",
    },
}

# Photo, USB at the top. Top-left Pico pin (GP0) is hole h1.
# The other header is one hole closer than 0.7 inch, in column d.
PICO_LEFT = {
    1: "GP0",
    2: "GP1",
    3: "GND.1",
    4: "GP2",
    5: "GP3",
    6: "GP4",
    7: "GP5",
    8: "GND.2",
    9: "GP6",
    10: "GP7",
    11: "GP8",
    12: "GP9",
    13: "GND.3",
    14: "GP10",
    15: "GP11",
    16: "GP12",
    17: "GP13",
    18: "GND.4",
    19: "GP14",
    20: "GP15",
}
PICO_RIGHT = {
    1: "VBUS",
    2: "VSYS",
    3: "GND.8",
    5: "3V3",
    7: "GP28",
    8: "GND.7",
    9: "GP27",
    10: "GP26",
    12: "GP22",
    13: "GND.6",
    14: "GP21",
    15: "GP20",
    16: "GP19",
    17: "GP18",
    18: "GND.5",
    19: "GP17",
    20: "GP16",
}

# Red board in the photo, counted from the top pin row.
# Left pins in column b, right pins in column g, same as the Pico.
TB6612_TOP_ROW = 22
TB6612_LEFT = [
    "PWMA",
    "AIN2",
    "AIN1",
    "STBY",
    "BIN1",
    "BIN2",
    "PWMB",
    "GND_L",
]
TB6612_RIGHT = [
    "VM",
    "VCC",
    "GND_R1",
    "AO1",
    "AO2",
    "BO2",
    "BO1",
    "GND_R2",
]

# signal, driver pin, color, route.
# h<px> steps sideways. Each wire gets its own lane so they do not stack.
# The * tells Wokwi the next steps start at the other end.
# https://docs.wokwi.com/diagram-format
def lane(offset):
    """Same shape as the GP4 wire: sideways, down, turn in at the chip."""
    step = f"h{offset}"
    return [step, "v200", "*", step]


# 8 pixels between lanes.
COLORED = [
    ("tb6612_vcc", "VCC", "red", lane(12)),
    # Hand-set path. Stays outside the red VCC wire except where it turns in.
    ("gnd_pin23", "GND_R1", "black", ["h80", "v30", "*", "h20"]),
    ("tb6612_stby", "STBY", "orange", lane(-16)),
    ("motor_a_pwm", "PWMA", "purple", lane(-24)),
    ("motor_a_in1", "AIN1", "green", lane(-32)),
    ("motor_a_in2", "AIN2", "blue", lane(-40)),
    ("motor_b_in1", "BIN1", "green", lane(-48)),
    ("motor_b_in2", "BIN2", "blue", lane(-56)),
    ("motor_b_pwm", "PWMB", "purple", lane(-64)),
]


def hole(row, letter, board="bb1"):
    column = row
    if letter in "abcde":
        return f"{board}:{column}t.{letter}"
    if letter in "fghij":
        return f"{board}:{column}b.{letter}"
    raise SystemExit(f"bad breadboard letter {letter}")


def expected_connections():
    connections = []
    for row, pin in PICO_LEFT.items():
        if pin not in config.WOKWI_PICO_PINS:
            raise SystemExit(f"{pin} is not a documented Pico pin")
        connections.append([f"pico:{pin}", hole(row, "h"), "", ["$bb"]])
    for row, pin in PICO_RIGHT.items():
        if pin not in config.WOKWI_PICO_PINS:
            raise SystemExit(f"{pin} is not a documented Pico pin")
        connections.append([f"pico:{pin}", hole(row, "d"), "", ["$bb"]])
    for index, name in enumerate(TB6612_LEFT):
        connections.append(
            [f"drv:{name}", hole(TB6612_TOP_ROW + index, "b"), "", ["$bb"]]
        )
    for index, name in enumerate(TB6612_RIGHT):
        connections.append(
            [f"drv:{name}", hole(TB6612_TOP_ROW + index, "g"), "", ["$bb"]]
        )
    for signal, driver_pin, color, route in COLORED:
        pin = config.SIGNALS[signal]
        if pin not in config.WOKWI_PICO_PINS:
            raise SystemExit(f"{pin} is not a documented Pico pin")
        connections.append([f"pico:{pin}", f"drv:{driver_pin}", color, route])
    # Second breadboard. Plain end is row 8, band end is row 12, both column c.
    connections.append(["diode:PLAIN", hole(8, "c", "bb2"), "", ["$bb"]])
    connections.append(["diode:BAND", hole(12, "c", "bb2"), "", ["$bb"]])
    connections.append(["buck:OUT+", "diode:PLAIN", "red", ["h-30", "v40", "*", "h-20"]])
    connections.append([
        f"pico:{config.SIGNALS['vsys']}",
        "diode:BAND",
        "red",
        ["h96", "v80", "*", "h20"],
    ])
    connections.append([
        f"pico:{config.SIGNALS['gnd_by_vsys']}",
        "buck:OUT-",
        "black",
        ["h110", "v120", "*", "h20"],
    ])
    # Battery stays connected. The button is a signal, so the Pico
    # stays on after the finger comes off the button.
    connections.append(["bat:+", "buck:IN+", "red", ["h20", "v90", "*", "h-10"]])
    connections.append(["bat:-", "buck:IN-", "black", ["h90", "v70", "*", "h40"]])
    button = config.SIGNALS["button"]
    button_gnd = config.SIGNALS["button_gnd"]
    if button not in config.WOKWI_PICO_PINS or button_gnd not in config.WOKWI_PICO_PINS:
        raise SystemExit(f"{button} or {button_gnd} is not a documented Pico pin")
    connections.append(["pico:" + button, "pwr:1.l", "green", ["h-60", "v160", "*", "h-60"]])
    connections.append(["pico:" + button_gnd, "pwr:2.l", "black", ["h-80", "v180", "*", "h-80"]])
    # Right breadboard. Column a (his j) and column f (his e) are
    # different strips, so the two plugs do not short. Rows 16-21
    # stay clear of the diode in column c, rows 8 and 12.
    # Blue is 3V3(OUT). Do not land it on the buck's 5 V.
    motors = [
        ("motor_a", "a", 160, [
            ("M+", "red", "drv:AO1"),
            ("M-", "black", "drv:AO2"),
            ("GND", "green", "pico:gnd_header"),
            ("VCC", "blue", "pico:tb6612_vcc"),
            ("A", "yellow", "pico:encoder_a_a"),
            ("B", "white", "pico:encoder_a_b"),
        ]),
        ("motor_b", "f", 244, [
            ("M+", "red", "drv:BO1"),
            ("M-", "black", "drv:BO2"),
            ("GND", "green", "pico:gnd_header"),
            ("VCC", "blue", "pico:tb6612_vcc"),
            ("A", "yellow", "pico:encoder_b_a"),
            ("B", "white", "pico:encoder_b_b"),
        ]),
    ]
    for part_id, letter, lane0, wires in motors:
        for index, (pin, color, target) in enumerate(wires):
            connections.append([
                f"{part_id}:{pin}",
                hole(16 + index, letter, "bb2"),
                "",
                ["$bb"],
            ])
            if target.startswith("pico:"):
                signal = target.split(":", 1)[1]
                end_pin = config.SIGNALS[signal]
                if end_pin not in config.WOKWI_PICO_PINS:
                    raise SystemExit(f"{end_pin} is not a documented Pico pin")
                end = f"pico:{end_pin}"
            else:
                end = target
            step = f"h{lane0 + index * 12}"
            connections.append([end, f"{part_id}:{pin}", color, [step, "v240", "*", step]])
    return connections


def build():
    parts = []
    for part_id, slot in LAYOUT.items():
        parts.append({
            "id": part_id,
            "type": slot["type"],
            "left": slot["left"],
            "top": slot["top"],
            "rotate": slot["rotate"],
            "attrs": slot.get("attrs", {}),
        })
    for part_id, label in LABELS.items():
        parts.append({
            "id": part_id,
            "type": "wokwi-text",
            "left": label["left"],
            "top": label["top"],
            "attrs": {"text": label["text"]},
        })
    return {
        "version": 1,
        "author": "Rishab",
        "editor": "wokwi",
        "parts": parts,
        "connections": expected_connections(),
    }


def main():
    OUT.write_text(json.dumps(build(), indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}")
    print("bb2 is the breadboard to the right of bb1. Both motor plugs land on it.")
    print("Buck breakout is further right. IN+ top-left, IN- top-right, OUT+ bottom-left, OUT- bottom-right.")
    print("Battery + goes straight to buck IN+. Button: one side GP27, other side GND.7.")
    print("Diode on bb2: plain end hole c8, band end hole c12. Band wire goes to VSYS.")
    print("Left motor A: bb2 a16-a21 (your j16-j21). red AO1, black AO2, green GND, blue 3V3, yellow GP10, white GP11.")
    print("Right motor B: bb2 f16-f21 (your e16-e21). red BO1, black BO2, green GND, blue 3V3, yellow GP12, white GP13.")
    print("Pico GP0 is hole h1. Pico 3V3 is hole d5. Pico pin 3 GND is hole h3.")
    print("TB6612 top pin row is photo row 22. PWMA is b22. VCC is g23.")
    print("I could not open the Wokwi editor, so the picture may need a drag.")


if __name__ == "__main__":
    main()
