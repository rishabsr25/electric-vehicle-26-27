"""Start the log page. The button program stays on the Pico for the next boot.

    python tools/dashboard.py

Leave this running, then open the address it prints on a phone.
"""

import subprocess
import sys


def main():
    command = [sys.executable, "-m", "mpremote", "connect", "COM4", "run", "src/dashboard.py"]
    print(" ".join(command))
    subprocess.check_call(command)


if __name__ == "__main__":
    main()
