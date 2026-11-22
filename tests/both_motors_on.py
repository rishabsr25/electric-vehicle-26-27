"""Turn both motors on the moment the Pico boots.

This runs only after a real power-up or reset. Plugging the battery
into VM while USB is already powering the Pico does not start it again.
The wheels should be off the ground. Both motors stop after 30 seconds.
"""

from machine import Pin, PWM
import time

# TB6612 pins. Same map as src/config.py.
STBY = Pin(5, Pin.OUT)
A_IN1 = Pin(2, Pin.OUT)
A_IN2 = Pin(3, Pin.OUT)
A_PWM = PWM(Pin(4))
B_IN1 = Pin(6, Pin.OUT)
B_IN2 = Pin(7, Pin.OUT)
B_PWM = PWM(Pin(8))

A_PWM.freq(20000)
B_PWM.freq(20000)

# Full duty, one direction. IN1 high, IN2 low.
RUN_MS = 30000


def stop():
    A_PWM.duty_u16(0)
    B_PWM.duty_u16(0)
    A_IN1.off()
    A_IN2.off()
    B_IN1.off()
    B_IN2.off()
    # STBY low turns the driver off.
    STBY.off()


def main():
    stop()
    started = time.ticks_ms()
    try:
        print("both motors ON")
        A_IN1.on()
        A_IN2.off()
        B_IN1.on()
        B_IN2.off()
        STBY.on()
        A_PWM.duty_u16(65535)
        B_PWM.duty_u16(65535)
        while time.ticks_diff(time.ticks_ms(), started) < RUN_MS:
            time.sleep_ms(10)
        print("done")
    finally:
        stop()
        print("motors off, STBY low")


main()
