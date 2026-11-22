"""Web page for the car, served by the Pico on the local Wi-Fi.

Open http://<the printed IP>/ on a phone or computer on NETGEAR64.
The page shows the IMU, stores the three event numbers, and can stop
the motors. Go drives the distance, brakes, then reverses to the start.
That practice run is not a scored run.

SDA is GP16. SCL is GP17.
"""

from machine import I2C, Pin, PWM
import json
import rp2
import socket
import time

STBY = Pin(5, Pin.OUT)
A_IN1 = Pin(2, Pin.OUT)
A_IN2 = Pin(3, Pin.OUT)
B_IN1 = Pin(6, Pin.OUT)
B_IN2 = Pin(7, Pin.OUT)
A_PWM = PWM(Pin(4))
B_PWM = PWM(Pin(8))
A_PWM.freq(20000)
B_PWM.freq(20000)
LED = Pin("LED", Pin.OUT)

FULL = 65535
RUN_MS = 4000
# Full power is about 1.05 m/s on this floor. The typed time picks one
# cruise duty from that. The typed distance is where the brake aims.
FULL_SPEED = 1.05
# The clock is only a backup. A normal stop is the distance brake, which
# has to start before the wheels get there. Three extra seconds covers
# the speedup at the start, so the backup does not cut a normal run.
SPARE_MS = 3000
run_target_mm = 1000
distance_run = False
brake_until = None
# Pulsed short brake. A full short locked the wheels and the car
# slid about 9 cm with the encoders frozen. 15 ms of brake in every
# 60 ms lets the wheels keep turning. a is a starting guess for that
# lighter brake and is replaced after each stop.
brake_a = 4.0
brake_speed = 0.0
brake_mm = 0.0
brake_started = 0

WHO_AM_I = 0x00
PWR_MGMT_1 = 0x06
PWR_MGMT_2 = 0x07
ACCEL_XOUT_H = 0x2D
BANK_SEL = 0x7F
GYRO_LSB = 131
ACCEL_LSB = 16384

i2c = I2C(0, sda=Pin(16), scl=Pin(17), freq=400000)
addr = None
bias = [0, 0, 0]
# Event numbers. Official ranges are noted on the page.
# Nationals: distance and bottle line use 0.01 m steps.
# Time uses 0.5 s steps at every tournament level.
# The bottle itself is always 4.00 m from the start at Nationals.
params = {"distance": 5.00, "bottle": 1.00, "time": 15.0}
SPEED_MPS = 0.84
BOTTLE_AT_M = 4.00
# Three hand rolls of 1.00 m, 2026-11-22.
# Left: 815, 833, 828. Right was negative: -798, -835, -816.
# Mean magnitude is 4925 / 6 counts per meter.
MM_PER_COUNT = 6000 / 4925
reading = {"ok": False, "ax": 0, "ay": 0, "az": 0, "gx": 0, "gy": 0, "gz": 0}
run_end = None
encoders = []
encoder_last = [0, 0]
encoder_zero = [0, 0]
encoders_ok = False
history = []
prev_mm = None
prev_ms = None
prev_speed = 0.0
run_top = 0.0
last_top = 0.0
sample_ms = 0
# Stopwatch. run_started is the Go press. run_ms freezes when the motors turn off.
run_started = 0
run_ms = 0
run_asked_s = 0.0
# "out" drives the forward distance. "back" reverses the back distance.
leg = None
cruise_duty = 0
back_duty = 0
run_back_mm = 0.0
# Heading PID. Error is left wheel mm minus right wheel mm.
# Positive means the left wheel is ahead and the car is curving right.
KP = 100
KI = 4
KD = 5
pid_i = 0.0
pid_prev = 0.0
pid_ms = 0
# out_ms is how long the drive out actually took. return_at is when to leave.
out_ms = 0
return_at = 0
# Four round trips on 2026-11-22 each spent about 1.5 s speeding up and
# braking, no matter the distance. Half of that comes out of each leg.
LEG_PAD_S = 0.75
# The return was stopping about 8 mm past the start line.
BACK_LEAD_MM = 8


@rp2.asm_pio()
def encoder_pio():
    # Count one edge of channel A. Channel B picks the sign.
    # This does not need the program to sit at PIO address 0.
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
    global encoders_ok
    # Left wheel A/B is GP10/GP11. Right wheel A/B is GP12/GP13.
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
    encoders_ok = True


def update_encoders():
    if not encoders_ok:
        return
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


def note_motion():
    # Speed and acceleration come from the wheel counts, not the gyro.
    global prev_mm, prev_ms, prev_speed, run_top, sample_ms
    update_encoders()
    counts = encoder_counts()
    mm = (counts[0] + counts[1]) / 2 * MM_PER_COUNT
    now = time.ticks_ms()
    speed = prev_speed
    accel = 0.0
    if prev_ms is None:
        prev_mm = mm
        prev_ms = now
    else:
        dt = time.ticks_diff(now, prev_ms) / 1000
        # 20 ms keeps the brake trigger close to the real speed.
        # A slower sample made the stop land late.
        if dt >= 0.02:
            speed = (mm - prev_mm) / 1000 / dt
            # Clamp a bad gap instead of throwing the speed away.
            # A thrown-away speed made the brake wait until 1.00 m, then the car slid.
            if speed > 2.0:
                speed = 2.0
            elif speed < -2.0:
                speed = -2.0
            accel = (speed - prev_speed) / dt
            prev_speed = speed
            prev_mm = mm
            prev_ms = now
    if run_end is not None and abs(speed) > run_top:
        run_top = abs(speed)
    moving = run_end is not None or abs(speed) >= 0.05
    if moving and (sample_ms == 0 or time.ticks_diff(now, sample_ms) >= 100):
        sample_ms = now
        if history:
            stamp = history[-1][0] + 0.1
        else:
            stamp = 0.0
        history.append([stamp, mm / 1000, accel])
        if len(history) > 100:
            del history[0]
    return mm


def measure_brake():
    # Distance rolled is positive either way. Speed is negative on the way back.
    global brake_a
    if abs(brake_speed) <= 0.3:
        return
    counts = encoder_counts()
    end_mm = (counts[0] + counts[1]) / 2 * MM_PER_COUNT
    rolled_m = abs(end_mm - brake_mm) / 1000
    if rolled_m <= 0.01:
        return
    measured = brake_speed * brake_speed / (2 * rolled_m)
    if 0.4 <= measured <= 40:
        brake_a = measured
        print("brake a", brake_a)


def motors_off():
    global run_end, last_top, run_top, distance_run, brake_until, brake_speed, run_ms
    global leg
    if brake_until is not None:
        measure_brake()
    A_PWM.duty_u16(0)
    B_PWM.duty_u16(0)
    A_IN1.off()
    A_IN2.off()
    B_IN1.off()
    B_IN2.off()
    STBY.off()
    if run_end is not None:
        last_top = run_top
        # Stamp the clock here, while the motors are being turned off.
        run_ms = time.ticks_diff(time.ticks_ms(), run_started)
    run_end = None
    distance_run = False
    brake_until = None
    brake_speed = 0.0
    leg = None


def coast_motors():
    A_PWM.duty_u16(0)
    B_PWM.duty_u16(0)
    A_IN1.off()
    A_IN2.off()
    B_IN1.off()
    B_IN2.off()
    STBY.on()


def short_motors():
    A_IN1.on()
    A_IN2.on()
    B_IN1.on()
    B_IN2.on()
    STBY.on()
    A_PWM.duty_u16(FULL)
    B_PWM.duty_u16(FULL)


def motors_brake():
    # Remember the speed and distance where the brake started.
    global distance_run, brake_until, brake_speed, brake_mm, brake_started
    counts = encoder_counts()
    brake_mm = (counts[0] + counts[1]) / 2 * MM_PER_COUNT
    brake_speed = prev_speed
    distance_run = False
    brake_started = time.ticks_ms()
    brake_until = time.ticks_add(brake_started, 1500)
    short_motors()


def service_brake():
    if brake_until is None:
        return
    now = time.ticks_ms()
    elapsed = time.ticks_diff(now, brake_started)
    if time.ticks_diff(now, brake_until) >= 0 or (elapsed > 200 and abs(prev_speed) < 0.05):
        brake_finished()
        return
    # One short pulse, then a longer coast, so the tire does not lock.
    if (elapsed % 60) < 15:
        short_motors()
    else:
        coast_motors()


def should_brake(mm, speed):
    # A stop from speed v needs v^2 / (2a) meters. On the way out that
    # point is before the typed distance. On the way back it is before 0.
    if brake_a <= 0:
        return False
    stop_mm = speed * speed / (2 * brake_a) * 1000
    if leg == "back":
        # Stop after the typed back distance, not at the start line.
        goal = run_target_mm - run_back_mm
        if mm <= goal:
            return True
        if speed > -0.05:
            return False
        return mm <= goal + stop_mm + BACK_LEAD_MM
    if mm >= run_target_mm:
        return True
    if speed < 0.05:
        return False
    return mm + stop_mm >= run_target_mm


def brake_finished():
    # Time the outbound stop, then hold if that leg was early.
    measure_brake()
    if leg == "out":
        hold_for_return()
        return
    motors_off()


def hold_for_return():
    # Motors are off, but the run clock stays open. If the way out was
    # shorter than the typed time, wait out the difference, then reverse.
    global leg, distance_run, brake_until, brake_speed, return_at, out_ms
    A_PWM.duty_u16(0)
    B_PWM.duty_u16(0)
    A_IN1.off()
    A_IN2.off()
    B_IN1.off()
    B_IN2.off()
    STBY.off()
    now = time.ticks_ms()
    out_ms = time.ticks_diff(now, run_started)
    remain = int(run_asked_s * 1000) - out_ms
    if remain < 0:
        remain = 0
    return_at = time.ticks_add(now, remain)
    leg = "wait"
    distance_run = False
    brake_until = None
    brake_speed = 0.0
    print("out", out_ms, "wait", remain)


def start_return():
    global distance_run, brake_until, brake_speed, leg
    leg = "back"
    distance_run = True
    brake_until = None
    brake_speed = 0.0
    motors_reverse(back_duty, back_duty)


def duty_for(meters, seconds):
    # Cruise only for the typed time minus the pad. The pad is the speedup
    # and the brake, so the leg still lands on the typed time.
    cruise_s = seconds - LEG_PAD_S
    if cruise_s < 0.4:
        cruise_s = 0.4
    duty = int(FULL * (meters / cruise_s) / FULL_SPEED)
    if duty < 12000:
        duty = 12000
    if duty > FULL:
        duty = FULL
    return duty


def clip_duty(duty):
    if duty < 0:
        return 0
    if duty > FULL:
        return FULL
    return int(duty)


def steer():
    # P looks at the wheel gap now. I adds the gap up over time so a
    # small steady curve still gets corrected. D reacts when the gap
    # is changing fast. The ahead wheel is slowed.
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
    base = cruise_duty if leg == "out" else back_duty
    if leg == "out":
        left = base - turn
        right = base + turn
    else:
        left = base + turn
        right = base - turn
    left = clip_duty(left)
    right = clip_duty(right)
    # Do not wind up the I term while a wheel is already at its limit.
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


def begin_go(meters, back_m, seconds):
    global run_end, run_top, prev_mm, prev_ms, prev_speed, sample_ms
    global distance_run, run_target_mm, run_back_mm, run_started, run_ms, run_asked_s
    global leg, cruise_duty, back_duty, out_ms
    global pid_i, pid_prev, pid_ms
    if meters < 0.1:
        meters = 0.1
    if meters > 20.0:
        meters = 20.0
    if back_m < 0.1:
        back_m = 0.1
    if back_m > 20.0:
        back_m = 20.0
    if seconds < 0.5:
        seconds = 0.5
    if seconds > 60.0:
        seconds = 60.0
    history.clear()
    run_top = 0.0
    prev_mm = None
    prev_ms = None
    prev_speed = 0.0
    sample_ms = 0
    distance_run = True
    leg = "out"
    out_ms = 0
    run_target_mm = meters * 1000
    run_back_mm = back_m * 1000
    run_asked_s = seconds
    run_ms = 0
    run_started = time.ticks_ms()
    pid_i = 0.0
    pid_prev = 0.0
    pid_ms = run_started
    cruise_duty = duty_for(meters, seconds)
    back_duty = duty_for(back_m, seconds)
    motors_forward(cruise_duty, cruise_duty)
    # Full speed is about 1.05 m/s, so a long distance can take longer
    # than the typed time. Each leg gets its own budget.
    def budget(distance):
        need = distance / FULL_SPEED + LEG_PAD_S
        if seconds > need:
            return seconds
        return need
    run_end = time.ticks_add(
        run_started,
        int((budget(meters) + budget(back_m)) * 1000) + SPARE_MS * 2,
    )


def motors_forward(left, right):
    # Motor A is the left wheel. Motor B is the right wheel.
    # Same direction pair that drove the car forward in the button test.
    A_IN1.off()
    A_IN2.on()
    B_IN1.on()
    B_IN2.off()
    STBY.on()
    A_PWM.duty_u16(left)
    B_PWM.duty_u16(right)


def motors_reverse(left, right):
    # Opposite pin pair. Left and right can differ so the PID still steers.
    A_IN1.on()
    A_IN2.off()
    B_IN1.off()
    B_IN2.on()
    STBY.on()
    A_PWM.duty_u16(left)
    B_PWM.duty_u16(right)


motors_off()


def set_bank(bank):
    i2c.writeto_mem(addr, BANK_SEL, bytes([bank << 4]))


def write_reg(bank, reg, value):
    set_bank(bank)
    i2c.writeto_mem(addr, reg, bytes([value]))


def read_bytes(bank, reg, count):
    set_bank(bank)
    return i2c.readfrom_mem(addr, reg, count)


def signed16(hi, lo):
    value = (hi << 8) | lo
    if value >= 32768:
        value -= 65536
    return value


def read_motion():
    raw = read_bytes(0, ACCEL_XOUT_H, 12)
    accel = [signed16(raw[i], raw[i + 1]) for i in (0, 2, 4)]
    gyro = [signed16(raw[i], raw[i + 1]) for i in (6, 8, 10)]
    return accel, gyro


def setup_imu():
    global addr, bias
    addr = None
    for candidate in (0x69, 0x68):
        try:
            i2c.writeto(candidate, b"")
        except OSError:
            continue
        addr = candidate
        break
    if addr is None:
        print("imu not found")
        return
    set_bank(0)
    who = read_bytes(0, WHO_AM_I, 1)[0]
    print("imu", hex(addr), hex(who))
    if who != 0xEA:
        addr = None
        return
    write_reg(0, PWR_MGMT_1, 0x01)
    time.sleep_ms(50)
    write_reg(0, PWR_MGMT_2, 0x00)
    write_reg(2, 0x01, 0x21)
    write_reg(2, 0x14, 0x21)
    set_bank(0)
    print("hold still")
    totals = [0, 0, 0]
    for _ in range(100):
        _, gyro = read_motion()
        for axis in range(3):
            totals[axis] += gyro[axis]
        time.sleep_ms(10)
    bias = [total // 100 for total in totals]


def sample():
    # One fresh reading for the page. Failures leave the last good numbers.
    if addr is None:
        reading["ok"] = False
        return
    try:
        accel, gyro = read_motion()
    except OSError:
        reading["ok"] = False
        return
    reading["ok"] = True
    reading["ax"] = accel[0] / ACCEL_LSB
    reading["ay"] = accel[1] / ACCEL_LSB
    reading["az"] = accel[2] / ACCEL_LSB
    reading["gx"] = (gyro[0] - bias[0]) / GYRO_LSB
    reading["gy"] = (gyro[1] - bias[1]) / GYRO_LSB
    reading["gz"] = (gyro[2] - bias[2]) / GYRO_LSB


def connect_wifi():
    try:
        import network
        import secrets
    except ImportError:
        print("no wifi")
        return None
    try:
        network.country("US")
    except Exception:
        pass
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(secrets.SSID, secrets.PASSWORD)
    started = time.ticks_ms()
    while not wlan.isconnected():
        if time.ticks_diff(time.ticks_ms(), started) > 15000:
            print("wifi failed", wlan.status())
            return None
        LED.toggle()
        time.sleep_ms(200)
    ip = wlan.ifconfig()[0]
    print("wifi", ip)
    return ip


def page(ip):
    # One file the phone can load. The script asks /data four times a second.
    return """<!doctype html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Electric vehicle</title>
<style>
body { font-family: sans-serif; margin: 16px; background: #f4f1ea; color: #1c1915; }
h1 { font-size: 1.4rem; margin: 0 0 8px; }
button { font-size: 1.2rem; padding: 12px 18px; margin: 6px 6px 6px 0; }
.stop { background: #9d1c1c; color: white; border: 0; }
.go { background: #1c1915; color: white; border: 0; }
label { display: block; margin-top: 8px; }
input { font-size: 1.1rem; width: 6rem; padding: 6px; }
.nums { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin: 12px 0; }
.nums div { background: white; padding: 8px; }
canvas { background: white; width: 640px; height: 140px; display: block; margin: 8px 0; }
.big { font-size: 1.4rem; }
</style>
</head>
<body>
<h1>Electric vehicle, Nationals</h1>
<p id="link">Pico address: %s</p>
<p id="state">Motors off</p>
<button class="stop" onclick="post('/stop')">Stop</button>
<label>Forward (m) <input id="runm" type="number" min="0.1" max="20" step="0.01" value="1"></label>
<label>Back (m) <input id="runb" type="number" min="0.1" max="20" step="0.01" value="1"></label>
<label>Time (s) <input id="runs" type="number" min="0.5" max="60" step="0.1" value="2"></label>
<button class="go" onclick="go()">Go</button>
<p id="result">Wheels measured —</p>
<p>Stopwatch <span class="big" id="watch">0.00</span> s. Each way <span id="asked">—</span> s. Off by <span id="watchoff">—</span> s.</p>
<p id="outhalf">Out —</p>
<p>Go drives the forward distance and brakes. If that leg was early, it waits so the way out fills the time you typed, then reverses the back distance. The back distance is measured from the far point, not from the start. A heading PID slows whichever wheel is ahead. Each leg keeps 0.75 s for the speedup and the brake. Zero the counts on the start line first. Limit is 20 m and 60 s.</p>
<h2>Posted numbers</h2>
<p>Distance 5.00 to 9.00 m, step 0.01. Bottle line 1.00 to 3.00 m past the target, step 0.01. Time 10.0 to 20.0 s, step 0.5. The bottle is 4.00 m from the start.</p>
<label>Target distance (m) <input id="distance" type="number" min="5" max="9" step="0.01"></label>
<label>Bottle line past target (m) <input id="bottle" type="number" min="1" max="3" step="0.01"></label>
<label>Target time (s) <input id="time" type="number" min="10" max="20" step="0.5"></label>
<button onclick="save()">Save numbers</button>
<p id="plan">Save the numbers to see the path.</p>
<h2>Score a run</h2>
<p>Lower score wins. Vehicle error is 2 points per cm. Bottle error is 1 point per cm. Time error is 0.5 points per second.</p>
<label>Vehicle distance (cm) <input id="vcm" type="number" step="0.1" value="0"></label>
<label>Bottle distance (cm) <input id="bcm" type="number" step="0.1" value="0"></label>
<label>Run time (s) <input id="runtime" type="number" step="0.01" value="15"></label>
<label>Pusher opening (cm) <input id="pusher" type="number" step="0.1" value="10"></label>
<label>Event time used (s) <input id="eventused" type="number" step="1" value="480"></label>
<label><input id="beyond" type="checkbox"> Bottle fully past the line (−20)</label>
<label><input id="badbottle" type="checkbox"> Bottle not past the target, or pushed illegally (counts as 400 cm)</label>
<label><input id="failed" type="checkbox"> Failed run</label>
<p id="score">Run score —</p>
<h2>Encoders</h2>
<p id="enc">waiting</p>
<button onclick="post('/zero')">Zero counts</button>
<div class="nums">
<div>Left counts <div class="big" id="ca">0</div></div>
<div>Right counts <div class="big" id="cb">0</div></div>
<div>Average <div class="big" id="em">0 m</div></div>
</div>
<p>Position, meters</p>
<canvas id="pos" width="640" height="140"></canvas>
<p>Acceleration, meters per second squared</p>
<canvas id="acc" width="640" height="140"></canvas>
<p>Top speed this run <span id="topspeed">0.00</span> m/s. Last run <span id="lastspeed">0.00</span> m/s.</p>
<p>1.218 mm per count, from three 1.00 m hand rolls. Right-wheel sign is flipped so forward counts up.</p>
<h2>IMU</h2>
<div class="nums">
<div>ax g <div class="big" id="ax">-</div></div>
<div>ay g <div class="big" id="ay">-</div></div>
<div>az g <div class="big" id="az">-</div></div>
<div>gx dps <div class="big" id="gx">-</div></div>
<div>gy dps <div class="big" id="gy">-</div></div>
<div>gz dps <div class="big" id="gz">-</div></div>
</div>
<p id="imu">waiting</p>
<script>
function draw(id, series, color) {
  const canvas = document.getElementById(id);
  const g = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  g.clearRect(0, 0, w, h);
  if (!series.length) return;
  let lo = series[0];
  let hi = series[0];
  for (let i = 1; i < series.length; i++) {
    if (series[i] < lo) lo = series[i];
    if (series[i] > hi) hi = series[i];
  }
  if (hi === lo) { hi += 1; lo -= 1; }
  g.beginPath();
  for (let i = 0; i < series.length; i++) {
    const x = 4 + i / Math.max(1, series.length - 1) * (w - 8);
    const y = h - 4 - (series[i] - lo) / (hi - lo) * (h - 8);
    if (i === 0) g.moveTo(x, y); else g.lineTo(x, y);
  }
  g.strokeStyle = color;
  g.lineWidth = 2;
  g.stroke();
}
function fill(id, value) {
  const el = document.getElementById(id);
  if (document.activeElement !== el) el.value = value;
}
function show(d) {
  for (const k of ["ax","ay","az","gx","gy","gz"]) {
    document.getElementById(k).textContent = Number(d[k]).toFixed(2);
  }
  document.getElementById("imu").textContent = d.ok ? "IMU connected" : "IMU not connected";
  if (d.leg === "wait") {
    document.getElementById("state").textContent = "Waiting " + (d.wait_ms / 1000).toFixed(2) + " s";
  } else if (d.running) {
    const way = d.leg === "back" ? "Backing up, " : "Driving out, ";
    document.getElementById("state").textContent = way + (d.left / 1000).toFixed(1) + " s left";
  } else {
    document.getElementById("state").textContent = "Motors off";
  }
  if (d.out_ms) {
    document.getElementById("outhalf").textContent = "Out " + (d.out_ms / 1000).toFixed(2) + " s.";
  }
  fill("distance", d.distance);
  fill("bottle", d.bottle);
  fill("time", d.time);
  document.getElementById("enc").textContent = d.enc ? "Encoders running" : "Encoders not running";
  document.getElementById("ca").textContent = d.ca;
  document.getElementById("cb").textContent = d.cb;
  document.getElementById("em").textContent = (d.emm / 1000).toFixed(3) + " m";
  document.getElementById("topspeed").textContent = Number(d.top).toFixed(2);
  document.getElementById("lastspeed").textContent = Number(d.last).toFixed(2);
  draw("pos", d.hist.map(function (p) { return p[1]; }), "#1c1915");
  draw("acc", d.hist.map(function (p) { return p[2]; }), "#9d1c1c");
  document.getElementById("result").textContent = "Wheels measured " + (d.emm / 1000).toFixed(3) + " m. Top speed " + Number(d.last || d.top).toFixed(2) + " m/s. Brake " + Number(d.brake_a).toFixed(2) + " m/s^2.";
  const watch = d.watch_ms / 1000;
  document.getElementById("watch").textContent = watch.toFixed(2);
  const asked = Number(d.asked);
  if (asked > 0) {
    document.getElementById("asked").textContent = asked.toFixed(1);
    const off = watch - asked * 2;
    const gap = Math.abs(off).toFixed(2);
    document.getElementById("watchoff").textContent = gap === "0.00" ? "0.00" : gap + (off > 0 ? " long" : " short");
  }
  const c = d.course;
  document.getElementById("plan").textContent =
    "Bottle at " + c.bottle_at_m.toFixed(2) + " m. Bottle line at " + c.line_m.toFixed(2)
    + " m from the start. Drive out " + c.out_m.toFixed(2) + " m, then reverse "
    + c.back_m.toFixed(2) + " m and stop on the target. Path " + c.path_m.toFixed(2)
    + " m. At 0.84 m/s that is about " + c.estimate_s.toFixed(1)
    + " s. Posted time is " + Number(d.time).toFixed(1) + " s.";
  score(d);
}
function score(d) {
  const failed = document.getElementById("failed").checked;
  const beyond = document.getElementById("beyond").checked;
  const bad = document.getElementById("badbottle").checked;
  let vcm = Number(document.getElementById("vcm").value);
  let bcm = Number(document.getElementById("bcm").value);
  let rt = Number(document.getElementById("runtime").value);
  const pusher = Number(document.getElementById("pusher").value);
  const used = Number(document.getElementById("eventused").value);
  let distanceScore;
  if (failed) {
    distanceScore = 2500;
    rt = 0;
  } else {
    if (bad) bcm = 400;
    distanceScore = 2 * vcm + bcm;
  }
  const timeScore = Math.abs(Number(d.time) - rt) * 0.5;
  const bottleBonus = (!failed && beyond) ? -20 : 0;
  const pusherBonus = (pusher - 35) * 1.5;
  const run = 100 + distanceScore + timeScore + bottleBonus + pusherBonus;
  const eventBonus = (used - 480) / 30;
  document.getElementById("score").textContent =
    "Run score " + run.toFixed(2) + ". National event-time bonus " + eventBonus.toFixed(2)
    + ". Final " + (run + eventBonus).toFixed(2) + ".";
}
async function tick() {
  try { show(await (await fetch("/data")).json()); } catch (e) {}
}
async function post(path) { await fetch(path, {method: "POST"}); tick(); }
function go() {
  const q = "meters=" + document.getElementById("runm").value
    + "&back=" + document.getElementById("runb").value
    + "&seconds=" + document.getElementById("runs").value;
  post("/go?" + q);
}
async function save() {
  const q = "distance=" + document.getElementById("distance").value
    + "&bottle=" + document.getElementById("bottle").value
    + "&time=" + document.getElementById("time").value;
  await fetch("/save?" + q, {method: "POST"});
  tick();
}
setInterval(tick, 250);
tick();
</script>
</body>
</html>
""" % ip


def send_all(client, data):
    # socket.send can stop halfway. A browser treats that as a reset.
    while data:
        sent = client.send(data)
        if sent is None or sent <= 0:
            break
        data = data[sent:]


def send(client, body, kind, status="200 OK"):
    if isinstance(body, str):
        data = body.encode()
    else:
        data = body
    head = (
        "HTTP/1.0 %s\r\nContent-Type: %s\r\nContent-Length: %d\r\nConnection: close\r\n\r\n"
        % (status, kind, len(data))
    )
    send_all(client, head.encode() + data)
    client.close()


def number_of(text):
    try:
        return float(text)
    except ValueError:
        return None


def snap_hundredth(value, low, high):
    value = max(low, min(high, value))
    return round(value * 100) / 100.0


def snap_half_second(value):
    value = max(10.0, min(20.0, value))
    return round(value * 2) / 2.0


def course():
    # Out past the bottle line, then reverse onto the target point.
    distance = params["distance"]
    bottle = params["bottle"]
    line = distance + bottle
    path = distance + 2 * bottle
    return {
        "bottle_at_m": BOTTLE_AT_M,
        "line_m": line,
        "out_m": line,
        "back_m": bottle,
        "path_m": path,
        "estimate_s": path / SPEED_MPS,
    }


def handle(client, ip):
    client.settimeout(1.0)
    # Read the whole header. Browsers send more than one packet, and
    # answering early makes them reset the connection.
    raw = b""
    try:
        while b"\r\n\r\n" not in raw and len(raw) < 2048:
            chunk = client.recv(512)
            if not chunk:
                break
            raw += chunk
        first = raw.decode()
    except Exception:
        client.close()
        return
    line = first.split("\r\n", 1)[0]
    parts = line.split(" ")
    if len(parts) < 2:
        client.close()
        return
    target = parts[1]
    path, _, query = target.partition("?")
    fields = {}
    for piece in query.split("&"):
        if "=" in piece:
            key, value = piece.split("=", 1)
            fields[key] = value
    if path == "/favicon.ico":
        send(client, "", "text/plain", "204 No Content")
        return
    if path == "/zero":
        zero_encoders()
        send(client, "ok", "text/plain")
        return
    if path == "/stop":
        motors_off()
        send(client, "ok", "text/plain")
    elif path == "/go":
        meters = number_of(fields.get("meters", ""))
        back_m = number_of(fields.get("back", ""))
        seconds = number_of(fields.get("seconds", ""))
        if meters is None or back_m is None or seconds is None:
            send(client, "bad", "text/plain")
        else:
            begin_go(meters, back_m, seconds)
            send(client, "ok", "text/plain")
    elif path == "/save":
        distance = number_of(fields.get("distance", ""))
        bottle = number_of(fields.get("bottle", ""))
        target_time = number_of(fields.get("time", ""))
        if distance is not None:
            params["distance"] = snap_hundredth(distance, 5.0, 9.0)
        if bottle is not None:
            params["bottle"] = snap_hundredth(bottle, 1.0, 3.0)
        if target_time is not None:
            params["time"] = snap_half_second(target_time)
        send(client, "ok", "text/plain")
    elif path == "/data":
        left = 0
        if run_end is not None:
            left = time.ticks_diff(run_end, time.ticks_ms())
            if left < 0:
                left = 0
            watch_ms = time.ticks_diff(time.ticks_ms(), run_started)
        else:
            # Frozen at the moment motors_off() ran.
            watch_ms = run_ms
        wait_ms = 0
        if leg == "wait":
            wait_ms = time.ticks_diff(return_at, time.ticks_ms())
            if wait_ms < 0:
                wait_ms = 0
        counts = encoder_counts()
        average_mm = (counts[0] + counts[1]) / 2 * MM_PER_COUNT
        payload = {
            "ok": reading["ok"],
            "ax": reading["ax"],
            "ay": reading["ay"],
            "az": reading["az"],
            "gx": reading["gx"],
            "gy": reading["gy"],
            "gz": reading["gz"],
            "running": run_end is not None,
            "leg": leg or "",
            "out_ms": out_ms,
            "wait_ms": wait_ms,
            "left": left,
            "watch_ms": watch_ms,
            "asked": run_asked_s,
            "distance": params["distance"],
            "bottle": params["bottle"],
            "time": params["time"],
            "course": course(),
            "enc": encoders_ok,
            "ca": counts[0],
            "cb": counts[1],
            "emm": average_mm,
            "top": run_top,
            "last": last_top,
            "brake_a": brake_a,
            "hist": history,
        }
        send(client, json.dumps(payload), "application/json")
    else:
        send(client, page(ip), "text/html")


def serve(ip):
    global run_end
    info = socket.getaddrinfo("0.0.0.0", 80)[0][-1]
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(info)
    server.listen(4)
    server.setblocking(False)
    print("open http://%s/" % ip)
    blink_at = time.ticks_ms()
    while True:
        # Blink the whole time the page is up, not only during Wi-Fi join.
        if time.ticks_diff(time.ticks_ms(), blink_at) >= 250:
            blink_at = time.ticks_ms()
            LED.toggle()
        # Backup clock. The distance check normally brakes first.
        # A late backup brakes too, so it cannot coast past the target.
        if leg == "wait" and time.ticks_diff(time.ticks_ms(), return_at) >= 0:
            start_return()
        if (
            brake_until is None
            and leg != "wait"
            and run_end is not None
            and time.ticks_diff(time.ticks_ms(), run_end) >= 0
        ):
            if distance_run:
                motors_brake()
            else:
                motors_off()
        sample()
        mm = note_motion()
        if brake_until is not None:
            service_brake()
        elif distance_run and should_brake(mm, prev_speed):
            motors_brake()
        elif distance_run:
            steer()
        try:
            client, _ = server.accept()
        except OSError:
            # Check the distance often while the wheels are turning.
            # A slow web request was letting the car roll past 1.00 m.
            if run_end is not None:
                time.sleep_ms(5)
            else:
                time.sleep_ms(20)
            continue
        if run_end is not None:
            client.close()
            continue
        try:
            handle(client, ip)
        except Exception as error:
            print("page error", error)
            motors_off()
            try:
                client.close()
            except Exception:
                pass


def main():
    motors_off()
    try:
        start_encoders()
        print("encoders on")
    except Exception as error:
        print("encoders failed", error)
    setup_imu()
    ip = connect_wifi()
    if ip is None:
        print("no page, wifi did not connect")
        return
    serve(ip)


try:
    main()
finally:
    motors_off()
    print("motors off, STBY low")
