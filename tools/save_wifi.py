"""Write secrets.py from the saved Windows profile for NETGEAR64.

The Pico 2 W radio is 2.4 GHz only. This computer's active network is
the 5 GHz name of the same router. secrets.py is gitignored.
"""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "secrets.py"

out = subprocess.check_output(
    ["netsh", "wlan", "show", "profile", "name=NETGEAR64", "key=clear"],
    text=True,
    encoding="utf-8",
    errors="replace",
)
match = re.search(r"Key Content\s+:\s+(.*)", out)
password = match.group(1).strip() if match else ""
OUT.write_text(
    "SSID = 'NETGEAR64'\nPASSWORD = " + repr(password) + "\n",
    encoding="utf-8",
)
print("ssid NETGEAR64")
print("password_len", len(password))
