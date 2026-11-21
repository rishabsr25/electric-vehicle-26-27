---
name: wokwi-accuracy
description: Forces every Wokwi diagram.json and wokwi.toml edit for this Pico 2 W car to use documented part types and the AGENTS.md pin map. Use whenever a request mentions Wokwi, diagram.json, wokwi.toml, the simulator, wiring, or the pin map.
---

# Wokwi accuracy

Follow these rules before editing `diagram.json` or `wokwi.toml`. Read `references/parts.md` before adding a part.

## 1. Core rule

Nothing in `diagram.json` comes from memory. Confirm every part type string, pin name, and attribute from the part's page at `https://docs.wokwi.com/parts/<part-type>`, from the supported hardware list at `https://docs.wokwi.com/getting-started/supported-hardware`, or from `wokwi-cli lint` output. If a part or pin cannot be confirmed, stop and tell the user what is unknown. Do not substitute a plausible name.

## 2. Single source of truth

The pin map in `AGENTS.md` and `src/config.py` is the only definition of which Pico pin carries which signal. Never type a pin assignment straight into `diagram.json`.

- Build `diagram.json` with `tools/gen_diagram.py`. The netlist is the `NETS` list in that file. Each entry names a signal from `src/config.py`.
- Check the result with `tools/check_diagram.py`. It fails if any connection disagrees with `src/config.py`.
- Regenerate the file. Do not hand-edit it.

## 3. diagram.json format

Use only this shape:

- Top level: `version` (always 1), `author`, `editor` (`"wokwi"`), `parts`, `connections`, optional `serialMonitor`, and an optional `dependencies` section for custom chips.
- Part: `id` (unique), `type`, and optional `left`, `top` (pixels), `rotate` (degrees), `attrs`, `hide`.
- Connection: `["partId:pinName", "partId:pinName", "wireColor", [routing]]`. The routing array is optional. An empty color string hides the wire.
- Routing mini-language: `v<px>` moves vertically, `h<px>` moves horizontally, and a single `*` separates source-side moves from target-side moves (target-side moves apply in reverse). Segments are only horizontal or vertical.
- Duplicate ids can break the simulation.
- Electrical correctness comes only from `connections`. `left` and `top` are cosmetic. Never reason about wiring from coordinates.

## 4. Layout

- Give every part a fixed slot in the `LAYOUT` table inside `tools/gen_diagram.py`. Use the spacing already written there. Do not estimate part sizes from memory.
- After generating, look at the rendered diagram and compare it to the netlist. If you cannot view it, say so and rely on lint.
- The editor grid is 2.54 mm. Pasted parts can land off screen.

## 5. Parts for this project

Confirm a part on its docs page before adding it to `NETS` or `references/parts.md`.

- Pico 2 W: `board-pi-pico-2w`. Plain Pico 2 is `board-pi-pico-2`. The 2 W page says the pin-out matches `board-pi-pico-2`. Documented pins: GP0 to GP22, GP26 to GP28, GND.1 to GND.8, VSYS, VBUS, 3V3, plus hidden TP4 and TP5. `3V3_EN`, `RUN`, and `ADC_VREF` are not simulated. Do not connect them.
- MPU6050: `wokwi-mpu6050`. Pins VCC, GND, SCL, SDA, AD0, INT. XDA and XCL are unused. Address 0x68, or 0x69 with AD0 tied to VCC. Attrs: accelX, accelY, accelZ, rotationX, rotationY, rotationZ, temperature. The real IMU is an ICM-20948 or a GY-6500 (MPU-6500 type), so this part only approximates it. Ask before placing it.
- KY-040: `wokwi-ky-040`. Pins CLK, DT, SW, VCC, GND. It is a hand-turned encoder with 20 steps per revolution, so it can only stand in for a motor encoder in basic tests. Ask before placing it.
- TB6612FNG: no built-in Wokwi part exists. Do not invent `wokwi-tb6612`. Options are a custom chip declared under `dependencies` (the pattern is `https://github.com/drf5n/Wokwi-Chip-L298N`; its README links a TB6612FNG chip) or a clearly labeled stand-in. Ask which one before choosing. Real board pin order, for reference only: left side PWMA, AIN2, AIN1, STBY, BIN1, BIN2, PWMB, GND; right side VM, VCC, GND, AO1, AO2, BO2, BO1, GND.
- No motor-and-wheel physics model appears in Wokwi's supported parts list. The simulator can check pin setup, PWM output, logic, and serial output. It cannot check speed, distance, or stopping accuracy. Never claim it did.
- PIO quadrature decoding on the simulated RP2350 is unverified. Test it with a tiny script before relying on it, and state the result.
- `https://docs.wokwi.com/parts/wokwi-diode` returned 404 on 2026-11-20. Do not draw the axial diode or the buck converter until a part page confirms the type and pin names.

## 6. wokwi.toml

- Put `wokwi.toml` in the project root beside `diagram.json`. It needs a `[wokwi]` section with `version = 1`. `firmware` is a path relative to `wokwi.toml` and uses forward slashes only. Optional keys: `elf`, `vcdFile`, `gdbServerPort`, `rfc2217ServerPort`.
- Wokwi does not compile anything. `wokwi-cli init` can generate the files for supported project types.
- MicroPython: Wokwi's MicroPython guide describes templates for Pico and Pico 2 W where every project needs a `main.py` that runs on start and project files are copied into the flash filesystem. An older VS Code flow runs bare firmware and needs `mpremote connect port:rfc2217://localhost:4000 fs cp main.py :main.py` followed by a reset. The simulated filesystem is not persistent. Check which flow the installed extension uses before giving steps.

## 7. Verification loop

Run this after every edit:

1. Regenerate `diagram.json` with `python tools/gen_diagram.py`.
2. Run `python tools/check_diagram.py`.
3. Run `wokwi-cli lint`. It flags unknown part types, invalid pin connections, and duplicate ids. It needs `WOKWI_CLI_TOKEN`.
4. Run the simulation and read the serial output.
5. Report in plain words what passed, what failed, and what you could not check.

## 8. Behavior

- When unsure, write "I could not verify X" and ask. Never fill in a guess.
- Put the docs URL in a comment next to any part type or attribute you add in the Python tools. `diagram.json` has no comments; the URL lives in `tools/gen_diagram.py` and `references/parts.md`.
- Keep `references/parts.md` as a table of every part used so far, with type, pins, attrs, and source URL. Add a row only after verifying.
- Keep edits minimal. Do not move or rename existing parts unless asked.
