"""Copy run.txt and src/main.py to the Pico, then reboot it.

The board comes up waiting for the button. It does not join Wi-Fi.
Run this from the project folder:

    python tools/send_run.py
"""

import subprocess
import sys


def mpremote(*args):
    command = [sys.executable, "-m", "mpremote", "connect", "COM4", *args]
    print(" ".join(command))
    subprocess.check_call(command)


def main():
    # -f writes even when mpremote thinks the Pico already has the file.
    # "Up to date" was skipping a real change.
    mpremote("cp", "-f", "run.txt", ":run.txt")
    mpremote("cp", "-f", "src/main.py", ":main.py")
    print(open("run.txt", encoding="utf-8").read())
    mpremote("reset")
    print("Pico is rebooting with the numbers above. Press the button, then let go, to start.")


if __name__ == "__main__":
    main()
