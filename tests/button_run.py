"""Press the button, let go, and both motors run for 10 seconds.

The Pico has to stay powered. The button is only a signal on GP27.
Both motors run at full duty the whole time. Motor B is reversed
so the two wheels push the car the same way.
"""

from machine import Pin, PWM
import time

STBY = Pin(5, Pin.OUT)
A_IN1 = Pin(2, Pin.OUT)
A_IN2 = Pin(3, Pin.OUT)
A_PWM = PWM(Pin(4))
B_IN1 = Pin(6, Pin.OUT)
B_IN2 = Pin(7, Pin.OUT)
B_PWM = PWM(Pin(8))
# Pull-up makes GP27 read 1 while the button is up.
# Pressing ties GP27 to ground, so it reads 0.
BUTTON = Pin(27, Pin.IN, Pin.PULL_UP)
LED = Pin("LED", Pin.OUT)

A_PWM.freq(20000)
B_PWM.freq(20000)

RUN_MS = 10000
# 65535 is 100 percent on the Pico PWM scale.
FULL = 65535


def stop():
    A_PWM.duty_u16(0)
    B_PWM.duty_u16(0)
    A_IN1.off()
    A_IN2.off()
    B_IN1.off()
    B_IN2.off()
    STBY.off()


def run_once():
    started = time.ticks_ms()
    # The motors face opposite ways on the axle, so B is opposite A.
    # This pair is the forward direction. The other pair drove in reverse.
    A_IN1.off()
    A_IN2.on()
    B_IN1.on()
    B_IN2.off()
    STBY.on()
    A_PWM.duty_u16(FULL)
    B_PWM.duty_u16(FULL)
    LED.on()
    print("run full")
    try:
        while time.ticks_diff(time.ticks_ms(), started) < RUN_MS:
            time.sleep_ms(10)
        print("done")
    finally:
        stop()
        LED.off()
        print("motors off, STBY low")


def wait_for_release():
    # Ignore a finger that is already down when the Pico boots.
    while BUTTON.value() == 0:
        LED.toggle()
        time.sleep_ms(10)
    while True:
        LED.toggle()
        time.sleep_ms(200)
        if BUTTON.value() == 1:
            continue
        # Still down after 40 ms, so this is a real press.
        held = time.ticks_ms()
        real = True
        while time.ticks_diff(time.ticks_ms(), held) < 40:
            if BUTTON.value() == 1:
                real = False
                break
            time.sleep_ms(10)
        if not real:
            continue
        while BUTTON.value() == 0:
            time.sleep_ms(10)
        print("button released")
        return


def connect_wifi():
    # The Pico 2 W radio is 2.4 GHz only. This computer is on the
    # 5 GHz name, so the board joins the 2.4 GHz name of that router.
    # A failed join must not stop the button from working.
    try:
        import network
        import secrets
    except ImportError:
        print("no wifi")
        return
    try:
        network.country("US")
    except Exception:
        pass
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(secrets.SSID, secrets.PASSWORD)
    started = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), started) < 15000:
        LED.toggle()
        if wlan.isconnected():
            print("wifi", wlan.ifconfig()[0])
            return
        time.sleep_ms(200)
    print("wifi failed", wlan.status())


def main():
    stop()
    connect_wifi()
    print("waiting for button")
    while True:
        try:
            wait_for_release()
            run_once()
        except Exception as error:
            stop()
            print("stopped:", error)


main()
