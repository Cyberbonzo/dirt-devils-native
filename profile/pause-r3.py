"""Forward the built-in Ally controller's R3 to Dirt Devils' pause command."""
from contextlib import closing
import os
import select
import subprocess
import sys
import time
from pathlib import Path

from evdev import InputDevice, ecodes, list_devices


def ally_pad():
    for path in list_devices():
        device = InputDevice(path)
        if device.name == "Microsoft X-Box One Elite 2 pad":
            return device
        device.close()
    return None


def toggle_pause():
    title = subprocess.run(
        ["xdotool", "getwindowfocus", "getwindowname"],
        capture_output=True, text=True
    ).stdout
    if title.startswith("Supermodel - Dirt Devils"):
        subprocess.run(["xdotool", "keydown", "Alt_L", "keydown", "p"], check=True)
        try:
            time.sleep(0.1)
        finally:
            subprocess.run(["xdotool", "keyup", "p", "keyup", "Alt_L"])


def monitor(parent):
    while os.getppid() == parent and Path(f"/proc/{parent}").exists():
        try:
            pad = ally_pad()
            if pad is None:
                time.sleep(1)
                continue
            with closing(pad):
                while os.getppid() == parent:
                    if not select.select([pad.fd], [], [], 1)[0]:
                        continue
                    for event in pad.read():
                        if (event.type, event.code, event.value) == (
                            ecodes.EV_KEY, ecodes.BTN_THUMBR, 1
                        ):
                            toggle_pause()
        except OSError:
            time.sleep(1)


if __name__ == "__main__":
    monitor(int(sys.argv[1]))
