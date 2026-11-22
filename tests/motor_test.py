"""Spin one motor at a time so we can see which way is forward.

Put the car on a block first. The wheels must be in the air.
This file is roadmap step 2. It does not read the encoders yet.

Each motor runs at 30 percent, then 60 percent, in both directions.
IN1 high is called plus. IN2 high is called minus.
Which of those is forward on the car is what this test is for.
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

# 20 kHz is above hearing range, so the motors do not whine.
PWM_HZ = 20000
RUN_MS = 800
PAUSE_MS = 400
COUNTDOWN_MS = 5000
# The whole test has to finish. This cuts power if a loop sticks.
TIMEOUT_MS = 20000

A_PWM.freq(PWM_HZ)
B_PWM.freq(PWM_HZ)

LED = Pin("LED", Pin.OUT)


def duty_u16(percent):
    # PWM duty on the Pico is a number from 0 to 65535.
    return int(percent * 65535 / 100)


def coast(pwm, in1, in2):
    pwm.duty_u16(0)
    in1.off()
    in2.off()


def stop_all():
    coast(A_PWM, A_IN1, A_IN2)
    coast(B_PWM, B_IN1, B_IN2)
    # STBY low turns the driver off.
    STBY.off()
    LED.off()


def wait_ms(ms, started):
    # Fixed 10 ms steps. ticks_ms does not break when the clock wraps.
    end = time.ticks_add(time.ticks_ms(), ms)
    while time.ticks_diff(end, time.ticks_ms()) > 0:
        if time.ticks_diff(time.ticks_ms(), started) > TIMEOUT_MS:
            raise RuntimeError("timeout")
        time.sleep_ms(10)


def drive(name, pwm, in1, in2, direction, percent, started):
    # Only one direction pin is high. Both high would brake.
    if direction > 0:
        in1.on()
        in2.off()
        label = "plus IN1"
    else:
        in1.off()
        in2.on()
        label = "minus IN2"
    STBY.on()
    pwm.duty_u16(duty_u16(percent))
    print(name, label, percent)
    wait_ms(RUN_MS, started)
    coast(pwm, in1, in2)
    wait_ms(PAUSE_MS, started)


def main():
    stop_all()
    print("Lift the car. Wheels must be off the ground.")
    started = time.ticks_ms()
    try:
        # Blink while waiting so a plugged-in board is obvious.
        left = COUNTDOWN_MS
        while left > 0:
            LED.toggle()
            print("starting in", left // 1000, "s")
            wait_ms(500, started)
            left -= 500
        for name, pwm, in1, in2 in (
            ("motor A left", A_PWM, A_IN1, A_IN2),
            ("motor B right", B_PWM, B_IN1, B_IN2),
        ):
            for direction in (1, -1):
                for percent in (30, 60):
                    drive(name, pwm, in1, in2, direction, percent, started)
        print("done")
    except Exception as error:
        print("stopped:", error)
    finally:
        stop_all()
        print("motors off, STBY low")


main()
