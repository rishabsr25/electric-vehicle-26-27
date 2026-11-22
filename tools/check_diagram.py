"""Fail if diagram.json disagrees with src/config.py."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import config  # noqa: E402
import gen_diagram  # noqa: E402

DIAGRAM = ROOT / "diagram.json"
ALLOWED_TYPES = {
    "board-pi-pico-2w",
    "wokwi-breadboard-half",
    "chip-tb6612",
    "chip-buck",
    "chip-diode",
    "chip-motor",
    "chip-battery",
    "wokwi-pushbutton",
    "wokwi-text",
}


def fail(message):
    print(f"FAIL: {message}")
    raise SystemExit(1)


def main():
    if not DIAGRAM.exists():
        fail(f"missing {DIAGRAM}. Run tools/gen_diagram.py first.")
    data = json.loads(DIAGRAM.read_text(encoding="utf-8"))

    ids = [part["id"] for part in data["parts"]]
    if len(ids) != len(set(ids)):
        fail(f"duplicate part ids: {ids}")

    for part in data["parts"]:
        if part["type"] not in ALLOWED_TYPES:
            fail(f"unverified part type {part['type']!r} on {part['id']!r}")

    expected = gen_diagram.expected_connections()
    actual = data["connections"]
    if actual != expected:
        fail("connections do not match the netlist from src/config.py")

    for connection in actual:
        left = connection[0]
        if left.startswith("pico:"):
            pin = left.split(":", 1)[1]
            if pin not in config.WOKWI_PICO_PINS:
                fail(f"{left} is not a documented Pico pin")

    print("PASS: diagram.json matches src/config.py")
    print(f"parts: {ids}")
    print(f"connections: {len(actual)}")


if __name__ == "__main__":
    main()
