"""Web page for the car, served by the Pico on the local Wi-Fi.

Open http://<the printed IP>/ on a phone or computer on NETGEAR64.
The page shows the IMU, stores the three event numbers, and can stop
the motors. Test drive is the same 10 second full-power run as the
button program. It is not the scored course yet.

SDA is GP16. SCL is GP17.
"""

from machine import I2C, Pin, PWM
import json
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
RUN_MS = 10000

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
reading = {"ok": False, "ax": 0, "ay": 0, "az": 0, "gx": 0, "gy": 0, "gz": 0}
run_end = None


def motors_off():
    global run_end
    A_PWM.duty_u16(0)
    B_PWM.duty_u16(0)
    A_IN1.off()
    A_IN2.off()
    B_IN1.off()
    B_IN2.off()
    STBY.off()
    run_end = None


def motors_forward():
    # Same direction pair that drove the car forward in the button test.
    A_IN1.off()
    A_IN2.on()
    B_IN1.on()
    B_IN2.off()
    STBY.on()
    A_PWM.duty_u16(FULL)
    B_PWM.duty_u16(FULL)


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
.big { font-size: 1.4rem; }
</style>
</head>
<body>
<h1>Electric vehicle, Nationals</h1>
<p id="link">Pico address: %s</p>
<p id="state">Motors off</p>
<button class="stop" onclick="post('/stop')">Stop</button>
<button class="go" onclick="post('/run')">Practice drive 10 s</button>
<p>Practice drive is not a scored run. At the event a pencil starts the car.</p>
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
function fill(id, value) {
  const el = document.getElementById(id);
  if (document.activeElement !== el) el.value = value;
}
function show(d) {
  for (const k of ["ax","ay","az","gx","gy","gz"]) {
    document.getElementById(k).textContent = Number(d[k]).toFixed(2);
  }
  document.getElementById("imu").textContent = d.ok ? "IMU connected" : "IMU not connected";
  document.getElementById("state").textContent = d.running ? ("Driving, " + (d.left / 1000).toFixed(1) + " s left") : "Motors off";
  fill("distance", d.distance);
  fill("bottle", d.bottle);
  fill("time", d.time);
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
    if path == "/stop":
        motors_off()
        send(client, "ok", "text/plain")
    elif path == "/run":
        global run_end
        motors_forward()
        run_end = time.ticks_add(time.ticks_ms(), RUN_MS)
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
        payload = {
            "ok": reading["ok"],
            "ax": reading["ax"],
            "ay": reading["ay"],
            "az": reading["az"],
            "gx": reading["gx"],
            "gy": reading["gy"],
            "gz": reading["gz"],
            "running": run_end is not None,
            "left": left,
            "distance": params["distance"],
            "bottle": params["bottle"],
            "time": params["time"],
            "course": course(),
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
        if run_end is not None and time.ticks_diff(time.ticks_ms(), run_end) >= 0:
            motors_off()
        sample()
        try:
            client, _ = server.accept()
        except OSError:
            time.sleep_ms(20)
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
