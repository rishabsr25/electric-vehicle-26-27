"""Print GP27 while you press the button. Motors stay off.

1 means up. 0 means pressed to ground.
"""

from machine import Pin
import time

BUTTON = Pin(27, Pin.IN, Pin.PULL_UP)
print("button pin", BUTTON.value(), "(1 is up, 0 is pressed)")
last = BUTTON.value()
started = time.ticks_ms()
while time.ticks_diff(time.ticks_ms(), started) < 45000:
    now = BUTTON.value()
    if now != last:
        if now == 0:
            print("pressed")
        else:
            print("released")
        last = now
    time.sleep_ms(20)
print("done", BUTTON.value())
