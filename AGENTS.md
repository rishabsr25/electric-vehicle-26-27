# Science Olympiad Electric Vehicle C (2027): Pico 2 W Car

Project context for Cursor. Read this fully before writing code. The owner is Rishab, a high school senior, writing the control software himself. Keep code simple, commented, and easy for him to explain line by line.

## Goal
Build the best Electric Vehicle C car for the 2027 Div C season. The car drives a set distance, pushes a bottle past a line, reverses, and stops on a target point. Accuracy of the final stop matters most.

Rules reminder: the control program must be team-written and no AI help is allowed during the event itself. Use Cursor for development and learning only. Prefer readable code that Rishab fully understands over clever code.

## Event rules that drive the software (verify against the official 2027 rules PDF)
- Power: up to 8 AA cells (no lithium, no lead acid), individually labeled and removable, no AC power during the slot.
- Size: max 80.0 cm long, 35.0 cm wide. Rigid fixed Bottle Pusher foremost, edges rounded to about 7 mm or larger. Rearmost Measurement Point within 1 cm of the floor.
- Start with a #2 unsharpened pencil pressed vertically. No cameras or lasers.
- Run: drive past the Target Point, push the bottle over the Bottle Line, reverse to the Target Point. The run ends 3 s after the car stops.
- Parameters announced on the day: Target Distance 5 to 9 m, Bottle Line 1 to 3 m beyond the target, Target Time 10 to 20 s. Bottle placed 2 m (Regionals), 3 m (States), 4 m (Nationals).
- 8 minute event time, 2 runs, better run counts.
- Scoring (lower is better): 100 base, +2.0 per cm of rear point error, +1.0 per cm the bottle falls short of the line, +0.5 per second off Target Time, -20 if the bottle ends fully beyond the line, pusher bonus (opening - 35 cm) x 1.5.
- Consequence: 1 s late costs 0.5 points, 1 cm of stopping error costs 2 points. Optimize position first, time second.
- Software must accept Target Distance, Bottle Line, and Target Time as inputs on the day (parameter entry step in the roadmap).

## Hardware
- Controller: Raspberry Pi Pico 2 W, MicroPython. PIO state machines decode quadrature encoders.
- Motor driver: TB6612FNG. Motors run from the battery rail, never from the Pico.
- Motors on the car: 2x Bemonoc 300 RPM gearmotors with encoders, model 25GA370H-12V300RPM (12 V, 1:20 gearbox, 0.5 kg.cm rated torque, no stall torque published, 240 counts per output rev at 1x decoding, 4 mm D-shaft). Wires: red/black motor, green GND, blue encoder +5V, yellow A, white B. Some reviews mention dead units, so test each motor individually. The other Bemonoc option in the notes was 130 RPM, 1:45, about 1.2 kg.cm rated.
- IMU: ICM-20948 (gyro z for heading hold). Optional. Plan is encoders first, add the IMU if the car drifts.
- Power: 8 NiMH AA cells (about 9.6 to 11.5 V). A buck converter or BEC makes 5 V into the Pico VSYS through a Schottky diode with a 500 mA fuse. Verify 5.0 V with a multimeter BEFORE connecting the Pico. During early bring-up, power the Pico from USB only.
- Drive: differential, one motor per rear wheel, 56 mm Lego wheels, free front wheels, no steering.
- Drivetrain: 1.5:1 step-up from motor to wheel using large gears (36T drives 24T or 24T drives 16T). Wheel circumference is about 176 mm.
- Fallback drivetrain: these same 300 RPM motors direct drive at 1:1, if the 1.5:1 gears are removed.

## Proposed pin map (confirm against the real wiring before relying on it)
| Function | Pico pin |
|---|---|
| TB6612 STBY | GP5 |
| Motor A: AIN1, AIN2, PWMA | GP2, GP3, GP4 |
| Motor B: BIN1, BIN2, PWMB | GP6, GP7, GP8 |
| Encoder A (A, B channels) | GP10, GP11 |
| Encoder B (A, B channels) | GP12, GP13 |
| IMU I2C0 (SDA, SCL) | GP16, GP17 |
| Start button (other side to GND) | GP27 |
| TB6612 VCC | 3V3(OUT) |
| PWM frequency | 20 kHz |

Encoder pins must be consecutive (A on N, B on N+1) so one PIO state machine can read both with `in_base`.

## Derived numbers (double check when the hardware is measured)
- Counts per motor output rev: 240 at 1x, 960 at 4x. The encoder is on the motor shaft before the 1:20 gearbox, and 240 already includes that gear ratio (12 pulses times 20).
- With a 1.5:1 step-up, wheel rev = 1.5 x motor output rev, so about 640 counts per wheel rev at 4x decoding.
- mm per count at 4x is about 176 / 640 = 0.28 mm, still finer than the 1 cm scoring resolution.

## Roadmap (follow in order, one step per session, confirm each works on hardware)
1. Flash MicroPython (Pico 2 W build) and blink the LED with `Pin("LED")`.
2. Run each motor through the TB6612FNG, find which duty sign drives forward on each side, and find the minimum PWM that moves the car.
3. Read encoders with a PIO quadrature decoder.
4. Test the second motor and encoder.
5. Read the IMU and calibrate gyro bias.
6. Verify the 5 V rail with a multimeter, then run from battery.
7. Wheel speed PI loops with anti-windup.
8. Heading hold (encoder difference first, gyro if needed).
9. Trapezoidal motion profile so the car ramps up, cruises, and brakes to stop on the target.
10. Parameter entry for Target Distance, Bottle Line, and Target Time.

Goal for the first full milestone: drive 5 m straight and stop within a few cm, repeatably.

## Build status
- Lego chassis built with motors, Pico on a breadboard, battery holder mid-car, pusher about 10 cm wide (plan to narrow to about 8 cm).
- Measured car weight: 709 g.
- Breadboard lettering is mirrored against the Wokwi diagram: his A1 is the diagram's J1. The + and − rails on his board are flipped relative to the diagram.
- Still to do: confirm gear direction (motor drives the large gear), check rear axle alignment, add a low rear Measurement Point rod, add 7 mm sleeves on the pusher tips, brace the frame, clamp motors, tie down wires, move to a perfboard.

## Open items
- Measure the buck converter output before connecting the Pico.
- Caliper measurements of the motor and shaft.
- Decide the final converter, gear ratio, and pusher gap.
- Verify bottle and target geometry in the rules PDF.

## Dev workflow
- Language: MicroPython on RP2350 (Pico 2 W). Use the Pico 2 W firmware from micropython.org (board RPI_PICO2_W).
- Flashing firmware: hold BOOTSEL while plugging in USB, copy the .uf2 to the drive that appears. `mpremote bootloader` can reboot a running board into BOOTSEL.
- Day to day: `pip install mpremote`, then
  - `mpremote connect list` to find the port
  - `mpremote run file.py` to run without saving
  - `mpremote cp file.py :main.py` to copy to the board
  - `mpremote fs ls` to list files
  - `mpremote repl` for the REPL
- Suggested layout: `src/` (board code: `motors.py`, `encoders.py`, `imu.py`, `control.py`, `main.py`), `tests/` (single-purpose bring-up scripts, one per roadmap step), `docs/` (wiring notes, measurements, tuning logs).
- Keep tunable constants (wheel diameter, counts per rev, gains, minimum PWM, pin numbers) in one `config.py`.

## Coding rules for Cursor
- Match the roadmap step. Do not jump ahead or add features that were not requested.
- Every motor test must end with a `finally:` block that stops the motors and sets STBY low.
- Use non-blocking timing (`time.ticks_ms`, `ticks_diff`) in control loops. Fixed loop period, for example 10 ms.
- Add a hard run timeout and an emergency stop on any exception.
- Print or log measured values during tuning so results can be pasted into `docs/`.
- Comment the why behind each block. Rishab must be able to explain every line to judges.
- Ask before changing the pin map, gear ratio, or scoring assumptions.

## First task
Do roadmap step 1, then step 2. Write `tests/blink.py` and `tests/motor_test.py` (ramp each motor both directions at 30% and 60% duty with the car on a block, USB power only), run them with mpremote, and report what each motor does.
