# TSINY-8370 encoder: translated data sheet notes

Source photo: `tsiny-8370-encoder-sheet.jpg` (the leaflet that came with the motors). Translated from the Chinese and English text on the leaflet.

## What it is
- Brand: TSINY, "Micro Motion Solutions" (www.tsinymotor.com).
- Part family: TSINY-8370 series, a bidirectional (dual channel) Hall effect incremental magnetic encoder.
- Each encoder has one magnetic ring and one magnetic sensing circuit. It outputs two square waves with a 90 degree phase difference (quadrature).
- The leaflet does not give the motor model. Check the motor body or gearbox label for it. Working guess: a 25 mm, 370-size gearmotor (JGA25-370 style), unconfirmed.

## Electrical
- Sensor supply (Vcc): 5 to 24 V.
- Output stage: open collector with a 10 kOhm pull-up to Vcc. The A and B outputs swing up to Vcc.
- Output waveform: channels A and B are square waves offset by 90 degrees.

## Wiring (6 wires, pin 1 to pin 6)
| Pin | Wire | Function |
|---|---|---|
| 1 | White | Hall sensor B output |
| 2 | Yellow | Hall sensor A output |
| 3 | Blue | Hall sensor Vcc |
| 4 | Green | Hall sensor GND |
| 5 | Black | Motor − |
| 6 | Red | Motor + |

Cable end order seen in `motor-6pin-connector.jpg`, left to right: red, black, green, blue, yellow, white. This matches the table above, read from pin 6 to pin 1.

## Open item: logic level
The pull-up goes to Vcc. At 5 V supply, A and B reach 5 V, and the Pico 2 W is a 3.3 V part. The RP2350 datasheet describes its GPIO as 5 V tolerant when powered. Confirm that for the chip revision in use before relying on it.

Options:
1. Power the encoder from the Pico 3V3 pin. This is below the leaflet's 5 V minimum, so test it by reading both channels while turning the wheel by hand.
2. Keep 5 V and add a level shifter on the A and B lines.

Plan: try option 1 first. If the counts are clean, update `AGENTS.md` to list 3V3 as encoder power.

## Screws (unconfirmed)
Working guess: M3 x 6 mm in the two gearbox face holes, about 17 mm apart. Measure the hole spacing and test-thread one screw before buying a bulk pack.
