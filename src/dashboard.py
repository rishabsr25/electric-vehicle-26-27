"""Show the runs saved on the Pico. This is not the competition program.

After a button run, plug in USB and run: python tools/dashboard.py
Open the printed address. The page reads runs.json. You can type the
tape measurements and they are saved on the Pico too.
"""

from machine import Pin
import json
import socket
import time

LED = Pin("LED", Pin.OUT)


def load_runs():
    try:
        with open("runs.json") as handle:
            runs = json.loads(handle.read())
    except Exception:
        return []
    if not isinstance(runs, list):
        return []
    return runs


def save_runs(runs):
    with open("runs.json", "w") as handle:
        handle.write(json.dumps(runs))


def connect_wifi():
    import network
    import secrets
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
    print("open http://%s/" % ip)
    return ip


def send_all(client, data):
    while data:
        sent = client.send(data)
        data = data[sent:]


def send(client, body, kind):
    if isinstance(body, str):
        data = body.encode()
    else:
        data = body
    head = (
        "HTTP/1.0 200 OK\r\nContent-Type: %s\r\nContent-Length: %d\r\nConnection: close\r\n\r\n"
        % (kind, len(data))
    )
    send_all(client, head.encode() + data)
    client.close()


def number_of(text):
    try:
        return float(text)
    except ValueError:
        return None


PAGE = """<!doctype html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Run log</title>
<style>
body { font-family: sans-serif; margin: 16px; background: #f4f1ea; color: #1c1915; }
.card { background: white; padding: 12px; margin: 12px 0; }
label { display: block; margin-top: 8px; }
input { font-size: 1rem; width: 6rem; padding: 4px; }
button { font-size: 1rem; padding: 8px 12px; margin-top: 8px; }
canvas { background: #f4f1ea; width: 640px; height: 120px; }
</style>
</head>
<body>
<h1>Run log</h1>
<p id="state">Loading the log saved on the Pico.</p>
<div id="runs"></div>
<script>
function draw(canvas, samples) {
  const g = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  g.clearRect(0, 0, w, h);
  if (!samples || samples.length < 2) return;
  let lo = samples[0][1];
  let hi = lo;
  for (let i = 1; i < samples.length; i++) {
    if (samples[i][1] < lo) lo = samples[i][1];
    if (samples[i][1] > hi) hi = samples[i][1];
  }
  if (hi === lo) { hi += 1; lo -= 1; }
  g.beginPath();
  for (let i = 0; i < samples.length; i++) {
    const x = 4 + i / (samples.length - 1) * (w - 8);
    const y = h - 4 - (samples[i][1] - lo) / (hi - lo) * (h - 8);
    if (i === 0) g.moveTo(x, y); else g.lineTo(x, y);
  }
  g.strokeStyle = "#1c1915";
  g.lineWidth = 2;
  g.stroke();
}
function line(name, value) {
  return "<div>" + name + " <b>" + value + "</b></div>";
}
function show(runs) {
  const box = document.getElementById("runs");
  box.innerHTML = "";
  document.getElementById("state").textContent = runs.length ? (runs.length + " run(s) on the Pico") : "No runs saved yet.";
  for (let n = runs.length - 1; n >= 0; n--) {
    const r = runs[n];
    const card = document.createElement("div");
    card.className = "card";
    const aim = (r.wheel_forward_m == null ? r.forward_m : r.wheel_forward_m);
    const endErr = (r.end_m - r.goal_m) * 100;
    const outErr = (r.out_m - aim) * 100;
    card.innerHTML = "<h2>Run " + (n + 1) + " (" + r.reason + ")</h2>"
      + line("Asked", r.forward_m.toFixed(2) + " m forward, " + r.back_m.toFixed(2) + " m back, " + r.time_s.toFixed(1) + " s, " + r.speed.toFixed(2) + " m/s")
      + line("Out", r.out_s.toFixed(2) + " s, wheels " + r.out_m.toFixed(3) + " m, aim " + aim.toFixed(3) + " m (" + outErr.toFixed(1) + " cm)")
      + line("Stop", r.total_s.toFixed(2) + " s, wheels " + r.end_m.toFixed(3) + " m, goal " + r.goal_m.toFixed(3) + " m (" + endErr.toFixed(1) + " cm)")
      + line("Top speed", r.top.toFixed(2) + " m/s. Brake " + r.brake_a.toFixed(2) + " m/s^2")
      + line("Wheels", "left " + r.left_m.toFixed(3) + " m, right " + r.right_m.toFixed(3) + " m")
      + "<canvas id='c" + n + "' width='640' height='120'></canvas>"
      + "<label>Tape at far point (cm) <input id='far" + n + "' value='" + (r.far_cm == null ? "" : r.far_cm) + "'></label>"
      + "<label>Tape at stop (cm) <input id='stop" + n + "' value='" + (r.stop_cm == null ? "" : r.stop_cm) + "'></label>"
      + "<button onclick='saveTape(" + n + ")'>Save tape</button>";
    box.appendChild(card);
    draw(document.getElementById("c" + n), r.samples);
  }
}
async function saveTape(n) {
  const far = document.getElementById("far" + n).value;
  const stop = document.getElementById("stop" + n).value;
  await fetch("/tape?i=" + n + "&far=" + encodeURIComponent(far) + "&stop=" + encodeURIComponent(stop), {method: "POST"});
  tick();
}
async function tick() {
  try { show(await (await fetch("/data")).json()); } catch (e) {}
}
tick();
</script>
</body>
</html>
"""


def handle(client):
    request = client.recv(800)
    if not request:
        client.close()
        return
    line = request.decode().split("\r\n", 1)[0]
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
    if path == "/data":
        send(client, json.dumps(load_runs()), "application/json")
        return
    if path == "/tape":
        runs = load_runs()
        index = number_of(fields.get("i", ""))
        if index is not None:
            index = int(index)
        if index is not None and 0 <= index < len(runs):
            far = number_of(fields.get("far", ""))
            stop = number_of(fields.get("stop", ""))
            if far is not None:
                runs[index]["far_cm"] = far
            if stop is not None:
                runs[index]["stop_cm"] = stop
            save_runs(runs)
        send(client, "ok", "text/plain")
        return
    send(client, PAGE, "text/html")


def serve():
    ip = connect_wifi()
    if ip is None:
        return
    info = socket.getaddrinfo("0.0.0.0", 80)[0][-1]
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(info)
    server.listen(2)
    server.setblocking(False)
    while True:
        LED.toggle()
        try:
            client, _ = server.accept()
        except OSError:
            time.sleep_ms(50)
            continue
        try:
            handle(client)
        except Exception as error:
            print("page error", error)
            try:
                client.close()
            except Exception:
                pass


serve()
