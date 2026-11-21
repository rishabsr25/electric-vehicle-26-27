# Pico power wire

Same orientation as the Pico 2 W pinout sheet: USB connector at the top of the page.

Pin 39, **VSYS**, is the second pin down on the right edge. Pin 40 above it is **VBUS**. Pin 38 below it is **GND**. The buck connects to pin 39 and pin 38 only.

```
                    USB
                     |
   GP0  1            40  VBUS     leave empty
   GP1  2            39  VSYS  <--+
   GND  3            38  GND   <--+--------+
                     37  3V3_EN   |        |
                     36  3V3(OUT) |        |
                                  |        |
                          diode band       |
                               |           |
   battery + --> buck IN+      |           |
   battery - --> buck IN- -----+-----------+
                               |
                    buck OUT+ --+
                    buck OUT- -----------> Pico pin 38 GND
```

The diode is the black axial rectifier from the ELEGOO kit. On the second breadboard, the plain end goes in hole **c8** and the painted band goes in hole **c12**. The band wire goes to Pico pin 39, **VSYS**. The plain end goes to buck **OUT+**.

Measure the band end before it touches the Pico. A good reading is about 4.5 V to 4.7 V. Stop if it is above 5.1 V.

On the breadboard photo, the USB cable is at the bottom, so the pinout sheet is upside down relative to that photo. Pin 39 is then the second pin up from the USB plug, on the left edge (holes a–e).

Leave these pins alone for this step:

- Pin 40 **VBUS**
- Pin 37 **3V3_EN**
- Pin 36 **3V3(OUT)**, which already feeds the TB6612 **VCC**
- TB6612 **VM** and the motor screws
