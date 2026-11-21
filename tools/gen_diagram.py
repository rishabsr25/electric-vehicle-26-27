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
            "attrs": {},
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
    print("bb2 is the empty breadboard to the right of bb1.")
    print("Buck breakout is further right. IN+ top-left, IN- top-right, OUT+ bottom-left, OUT- bottom-right.")
    print("Diode on bb2: plain end hole c8, band end hole c12. Band wire goes to VSYS.")
    print("Pico GP0 is hole h1. Pico 3V3 is hole d5. Pico pin 3 GND is hole h3.")
    print("TB6612 top pin row is photo row 22. PWMA is b22. VCC is g23.")
    print("I could not open the Wokwi editor, so the picture may need a drag.")


if __name__ == "__main__":
    main()
