"""Competition run. No Wi-Fi.

Edit run.txt on the computer, then run: python tools/send_run.py
The Pico reboots, reads run.txt, and waits. Press the button and let
go to start. Press the button again during a run to stop.

One speed for both legs: (forward_m + back_m) / time_s.
7.5 m forward and 1.5 m back in 18 s is 0.5 m/s both ways.
"""

from machine import Pin, PWM
import json
import rp2
import time

STBY = Pin(5, Pin.OUT)
A_IN1 = Pin(2, Pin.OUT)
A_IN2 = Pin(3, Pin.OUT)
B_IN1 = Pin(6, Pin.OUT)
B_IN2 = Pin(7, Pin.OUT)
A_PWM = PWM(Pin(4))
B_PWM = PWM(Pin(8))
# Pull-up reads 1 while the button is up. A press ties GP27 to ground.
BUTTON = Pin(27, Pin.IN, Pin.PULL_UP)
LED = Pin("LED", Pin.OUT)
A_PWM.freq(20000)
B_PWM.freq(20000)

FULL = 65535
# Full power on this floor was about 1.05 m/s.
FULL_SPEED = 1.05
# Three 1.00 m hand rolls, 2026-11-22. Mean size 4925 counts per meter.
MM_PER_COUNT = 6000 / 4925
# Starting guess. Replaced after a real stop.
brake_a = 4.0
# Left mm minus right mm. Positive: left wheel is ahead, car curves right.
KP = 100
KI = 4
KD = 5
# The return was stopping about 8 mm past its mark.
BACK_LEAD_MM = 8
# The pusher is 22 cm ahead of the rear measurement point. forward_m is
# where the pusher should reach. The wheels measure the rear, so they
# stop 22 cm short of the number in run.txt.
PUSHER_AHEAD_M = 0.22

encoders = []
encoder_last = [0, 0]
encoder_zero = [0, 0]
leg = "out"
forward_mm = 1000.0
back_mm = 1000.0
cruise_duty = 12000
brake_until = None
brake_started = 0
brake_speed = 0.0
brake_mm = 0.0
prev_mm = None
prev_ms = None
prev_speed = 0.0
pid_i = 0.0
pid_prev = 0.0
pid_ms = 0
run_started = 0
stop_asked = False


@rp2.asm_pio()
def encoder_pio():
    # One edge of channel A. Channel B picks the sign.
    set(x, 0)
    wrap_target()
    wait(0, pin, 0)
    wait(1, pin, 0)
    jmp(pin, "down")
    mov(x, invert(x))
    jmp(x_dec, "up_done")
    label("up_done")
    mov(x, invert(x))
    jmp("store")
    label("down")
    jmp(x_dec, "store")
    label("store")
    mov(isr, x)
    push(noblock)
    wrap()


def signed32(value):
    if value >= 1 << 31:
        value -= 1 << 32
    return value


def start_encoders():
    pairs = ((10, 11), (12, 13))
    for index, (channel_a, channel_b) in enumerate(pairs):
        sm = rp2.StateMachine(
            index,
            encoder_pio,
            freq=1000000,
            in_base=Pin(channel_a, Pin.IN, Pin.PULL_UP),
            jmp_pin=Pin(channel_b, Pin.IN, Pin.PULL_UP),
        )
        sm.active(1)
        encoders.append(sm)


def update_encoders():
    for index, sm in enumerate(encoders):
        latest = None
        while sm.rx_fifo():
            latest = sm.get()
        if latest is not None:
            encoder_last[index] = signed32(latest)


def encoder_counts():
    # Right wheel counts down when the car rolls forward, so its sign is flipped.
    return [
        encoder_last[0] - encoder_zero[0],
        -(encoder_last[1] - encoder_zero[1]),
    ]


def zero_encoders():
    update_encoders()
    encoder_zero[0] = encoder_last[0]
    encoder_zero[1] = encoder_last[1]


def average_mm():
    counts = encoder_counts()
    return (counts[0] + counts[1]) / 2 * MM_PER_COUNT


def motors_off():
    A_PWM.duty_u16(0)
    B_PWM.duty_u16(0)
    A_IN1.off()
    A_IN2.off()
    B_IN1.off()
    B_IN2.off()
    STBY.off()


def motors_forward(left, right):
    # Motor A is the left wheel. This pair drove the car forward.
    A_IN1.off()
    A_IN2.on()
    B_IN1.on()
    B_IN2.off()
    STBY.on()
    A_PWM.duty_u16(left)
    B_PWM.duty_u16(right)


def motors_reverse(left, right):
    A_IN1.on()
    A_IN2.off()
    B_IN1.off()
    B_IN2.on()
    STBY.on()
    A_PWM.duty_u16(left)
    B_PWM.duty_u16(right)


def clip_duty(duty):
    if duty < 0:
        return 0
    if duty > FULL:
        return FULL
    return int(duty)


def load_run():
    # Missing file still boots. The printed line shows what will run.
    forward_m = 7.5
    back_m = 1.5
    time_s = 18.0
    try:
        with open("run.txt") as handle:
            for raw in handle:
                line = raw.split("#", 1)[0].strip()
                if not line:
                    continue
                key, value = line.split()
                number = float(value)
                if key == "forward_m":
                    forward_m = number
                elif key == "back_m":
                    back_m = number
                elif key == "time_s":
                    time_s = number
    except OSError:
        print("no run.txt, using 7.5 m, 1.5 m, 18 s")
    if forward_m < 0.1:
        forward_m = 0.1
    if forward_m > 20.0:
        forward_m = 20.0
    if back_m < 0.1:
        back_m = 0.1
    if back_m > 20.0:
        back_m = 20.0
    if time_s < 0.5:
        time_s = 0.5
    if time_s > 60.0:
        time_s = 60.0
    return forward_m, back_m, time_s


def duty_for_speed(meters_per_second):
    duty = int(FULL * meters_per_second / FULL_SPEED)
    if duty < 12000:
        duty = 12000
    if duty > FULL:
        duty = FULL
    return duty


def note_speed(mm):
    global prev_mm, prev_ms, prev_speed
    now = time.ticks_ms()
    if prev_ms is None:
        prev_mm = mm
        prev_ms = now
        return prev_speed
    dt = time.ticks_diff(now, prev_ms) / 1000
    if dt < 0.02:
        return prev_speed
    speed = (mm - prev_mm) / 1000 / dt
    if speed > 2.0:
        speed = 2.0
    elif speed < -2.0:
        speed = -2.0
    prev_speed = speed
    prev_mm = mm
    prev_ms = now
    return speed


def measure_brake():
    global brake_a
    if abs(brake_speed) <= 0.3:
        return
    end_mm = average_mm()
    rolled_m = abs(end_mm - brake_mm) / 1000
    if rolled_m <= 0.01:
        return
    measured = brake_speed * brake_speed / (2 * rolled_m)
    if 0.4 <= measured <= 40:
        brake_a = measured
        print("brake a", brake_a)


def short_motors():
    A_IN1.on()
    A_IN2.on()
    B_IN1.on()
    B_IN2.on()
    STBY.on()
    A_PWM.duty_u16(FULL)
    B_PWM.duty_u16(FULL)


def coast_motors():
    A_PWM.duty_u16(0)
    B_PWM.duty_u16(0)
    A_IN1.off()
    A_IN2.off()
    B_IN1.off()
    B_IN2.off()
    STBY.on()


def motors_brake():
    global brake_until, brake_started, brake_speed, brake_mm
    brake_mm = average_mm()
    brake_speed = prev_speed
    brake_started = time.ticks_ms()
    brake_until = time.ticks_add(brake_started, 1500)
    short_motors()


def should_brake(mm, speed):
    if brake_a <= 0:
        return False
    stop_mm = speed * speed / (2 * brake_a) * 1000
    if leg == "back":
        goal = forward_mm - back_mm
        if mm <= goal:
            return True
        if speed > -0.05:
            return False
        return mm <= goal + stop_mm + BACK_LEAD_MM
    if mm >= forward_mm:
        return True
    if speed < 0.05:
        return False
    return mm + stop_mm >= forward_mm


def steer():
    global pid_i, pid_prev, pid_ms
    now = time.ticks_ms()
    dt = time.ticks_diff(now, pid_ms) / 1000
    if dt < 0.02:
        return
    pid_ms = now
    counts = encoder_counts()
    error = (counts[0] - counts[1]) * MM_PER_COUNT
    deriv = (error - pid_prev) / dt
    pid_prev = error
    turn = KP * error + KI * pid_i + KD * deriv
    if turn > 20000:
        turn = 20000
    elif turn < -20000:
        turn = -20000
    if leg == "out":
        left = cruise_duty - turn
        right = cruise_duty + turn
    else:
        left = cruise_duty + turn
        right = cruise_duty - turn
    left = clip_duty(left)
    right = clip_duty(right)
    if (left not in (0, FULL)) and (right not in (0, FULL)):
        pid_i += error * dt
        if pid_i > 400:
            pid_i = 400
        elif pid_i < -400:
            pid_i = -400
    if leg == "out":
        motors_forward(left, right)
    else:
        motors_reverse(left, right)


def service_brake():
    # 15 ms of short brake, then 45 ms of coast, so the tire does not lock.
    if brake_until is None:
        return False
    now = time.ticks_ms()
    elapsed = time.ticks_diff(now, brake_started)
    if time.ticks_diff(now, brake_until) >= 0 or (elapsed > 200 and abs(prev_speed) < 0.05):
        measure_brake()
        return True
    if (elapsed % 60) < 15:
        short_motors()
    else:
        coast_motors()
    return False


def button_down():
    if BUTTON.value() == 1:
        return False
    held = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), held) < 40:
        if BUTTON.value() == 1:
            return False
        time.sleep_ms(5)
    return True


def wait_for_button():
    # Ignore a finger that is already down when the board boots.
    while BUTTON.value() == 0:
        LED.toggle()
        time.sleep_ms(10)
    print("waiting for button")
    while True:
        LED.toggle()
        time.sleep_ms(200)
        if button_down():
            while BUTTON.value() == 0:
                time.sleep_ms(10)
            print("button")
            return


def run_trip(forward_m, back_m, time_s):
    global leg, forward_mm, back_mm, cruise_duty
    global brake_until, prev_mm, prev_ms, prev_speed
    global pid_i, pid_prev, pid_ms, run_started, stop_asked
    speed = (forward_m + back_m) / time_s
    wheel_forward_m = forward_m - PUSHER_AHEAD_M
    if wheel_forward_m < 0.1:
        wheel_forward_m = 0.1
    print("forward", forward_m, "wheels", wheel_forward_m, "back", back_m, "time", time_s, "speed", speed)
    forward_mm = wheel_forward_m * 1000
    back_mm = back_m * 1000
    cruise_duty = duty_for_speed(speed)
    leg = "out"
    brake_until = None
    prev_mm = None
    prev_ms = None
    prev_speed = 0.0
    pid_i = 0.0
    pid_prev = 0.0
    stop_asked = False
    zero_encoders()
    run_started = time.ticks_ms()
    pid_ms = run_started
    motors_forward(cruise_duty, cruise_duty)
    # The brakes add time past the cruise, so the backup is longer than time_s.
    limit = int(time_s * 1000) + 8000
    reason = "done"
    out_s = 0.0
    out_m = 0.0
    top = 0.0
    samples = []
    sample_at = run_started
    try:
        while True:
            if button_down():
                print("button stop")
                reason = "button"
                break
            if time.ticks_diff(time.ticks_ms(), run_started) >= limit:
                print("backup stop")
                reason = "backup"
                break
            update_encoders()
            mm = average_mm()
            speed_now = note_speed(mm)
            if abs(speed_now) > top:
                top = abs(speed_now)
            now = time.ticks_ms()
            if time.ticks_diff(now, sample_at) >= 200:
                sample_at = now
                samples.append([
                    time.ticks_diff(now, run_started) / 1000,
                    mm / 1000,
                ])
                if len(samples) > 150:
                    del samples[0]
            if brake_until is not None:
                if service_brake():
                    if leg == "out":
                        out_s = time.ticks_diff(time.ticks_ms(), run_started) / 1000
                        out_m = average_mm() / 1000
                        leg = "back"
                        brake_until = None
                        motors_reverse(cruise_duty, cruise_duty)
                        print("back")
                    else:
                        print("stopped at", mm / 1000)
                        break
            elif should_brake(mm, speed_now):
                motors_brake()
            else:
                steer()
            time.sleep_ms(5)
    finally:
        motors_off()
        elapsed = time.ticks_diff(time.ticks_ms(), run_started) / 1000
        end_m = average_mm() / 1000
        counts = encoder_counts()
        save_run({
            "forward_m": forward_m,
            "wheel_forward_m": wheel_forward_m,
            "back_m": back_m,
            "time_s": time_s,
            "speed": speed,
            "out_s": out_s,
            "out_m": out_m,
            "total_s": elapsed,
            "end_m": end_m,
            "goal_m": (forward_mm - back_mm) / 1000,
            "top": top,
            "brake_a": brake_a,
            "left_m": counts[0] * MM_PER_COUNT / 1000,
            "right_m": counts[1] * MM_PER_COUNT / 1000,
            "reason": reason,
            "samples": samples,
        })
        print("motors off", elapsed, "s", end_m, "m")
        print("logged")
        LED.off()


def save_run(record):
    # Keep the log on the Pico. The dashboard reads runs.json later.
    runs = []
    try:
        with open("runs.json") as handle:
            runs = json.loads(handle.read())
    except Exception:
        runs = []
    runs.append(record)
    if len(runs) > 8:
        del runs[0]
    try:
        with open("runs.json", "w") as handle:
            handle.write(json.dumps(runs))
    except Exception as error:
        print("log failed", error)


def main():
    motors_off()
    try:
        start_encoders()
        print("encoders on")
    except Exception as error:
        print("encoders failed", error)
    forward_m, back_m, time_s = load_run()
    speed = (forward_m + back_m) / time_s
    print("ready", forward_m, "m forward,", back_m, "m back,", time_s, "s,", speed, "m/s")
    while True:
        try:
            wait_for_button()
            run_trip(forward_m, back_m, time_s)
        except Exception as error:
            motors_off()
            print("stopped:", error)


try:
    main()
finally:
    motors_off()
    print("motors off, STBY low")
