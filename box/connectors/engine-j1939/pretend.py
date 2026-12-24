"""A pretend engine plug: a USB CAN adapter with one or two engines talking standard J1939 behind it.

    python3 pretend.py --port /dev/ttyACM0 [--engines 2] [--event hot]

It makes the port and answers as an slcan adapter does, so the reader in module/ can't tell. It prints each command
it hears. An engine's network is no place to talk, so it refuses every command that would.

Every figure is invented.
"""
import argparse
import fcntl
import math
import os
import pty
import re
import select
import signal
import struct
import sys
import termios
import time
import tty

HOT_OVER = 120  # seconds for the hot engine to get there
COOLANT, TOO_HIGH = 110, 0  # J1939's own numbers for that part and that fault


def messages(t, engine, hot):
    """(message number, how often in seconds, its 8 bytes) for one engine, t seconds in. hot runs from 0 to 1."""
    sway = math.sin(t / 7 + engine)
    revs = 1800 + 25 * engine + 20 * sway
    load = 50 + 2 * sway
    coolant = 80 + engine + 28 * hot
    lamp, fault = (0x10, struct.pack("<HBB", COOLANT, TOO_HIGH, 1)) if hot >= 1 else (0, bytes(4))
    yield 61444, 0.1, struct.pack("<BBBHBBB", 0xFF, 0xFF, 125 + round(load), round(revs * 8), 0xFF, 0xFF, 0xFF)  # revs
    yield 61443, 0.1, bytes([0xFF, round((load + 5) / 0.4), round(load)]) + b"\xff" * 5               # throttle, load
    yield 65262, 1, bytes([round(coolant + 40)]) + b"\xff" * 7                                        # coolant
    yield 65263, 1, b"\xff" * 3 + bytes([round(revs / 4.5 / 4)]) + b"\xff" * 4                        # oil pressure
    yield 65266, 1, struct.pack("<H", round(load * 0.37 / 0.05)) + b"\xff" * 6                        # fuel rate
    yield 65270, 1, bytes([0xFF, round(load), round(35 + load / 10 + 40)]) + b"\xff" * 5  # boost, intake air
    yield 65271, 1, b"\xff" * 4 + struct.pack("<H", round(14.2 / 0.05)) + b"\xff" * 2                 # its battery
    yield 65226, 1, bytes([lamp, 0xFF]) + fault + b"\xff" * 2                                         # faults
    yield 65253, 5, struct.pack("<I", round((513.5 + 6 * engine + t / 3600) / 0.05)) + b"\xff" * 4    # hours


def frame(number, engine, body):
    first = 3 if number < 65000 else 6  # the quick ones go ahead of the rest
    return "T%08X8%s\r" % (first << 26 | number << 8 | engine, body.hex().upper())


def make_port(path):
    chip, port = pty.openpty()
    tty.setraw(chip)
    tty.setraw(port)
    if os.path.lexists(path):
        if not os.path.islink(path):
            print("There is a real port at %s. This is for a pretend box only." % path, file=sys.stderr)
            raise SystemExit(2)
        os.unlink(path)
    os.symlink(os.ttyname(port), path)
    return chip, port


def run(chip, port, engines, event):
    began, listened = time.monotonic(), None
    due, heard, speed, is_open = {}, b"", "", False
    while True:
        if select.select([chip], [], [], 0.02)[0]:
            heard += os.read(chip, 4096)
            *lines, heard = heard.split(b"\r")
            for line in lines:
                said = line.decode("ascii", "replace")
                print("heard", said, flush=True)
                good = said in ("", "C") or (not is_open and re.fullmatch("S[0-8]|L", said))
                if said == "C":
                    is_open = False
                elif good and said == "L":
                    is_open, due = True, {}
                    listened = listened or time.monotonic()
                elif good and said:
                    speed = said
                os.write(chip, b"\r" if good else b"\a")
        # Engines talk at 250 kbit/s, which is S5. At any other speed an adapter hears nothing it can use.
        if not is_open or speed != "S5":
            continue
        if struct.unpack("i", fcntl.ioctl(port, termios.FIONREAD, b"\0" * 4))[0]:
            continue  # nobody has read the last lot yet, and a wire doesn't save things up
        now = time.monotonic()
        for engine in range(engines):
            hot = min(1.0, (now - listened) / HOT_OVER) if event == "hot" and engine == 0 else 0.0
            for number, every, body in messages(now - began, engine, hot):
                if now >= due.get((number, engine), 0):
                    due[number, engine] = now + every
                    os.write(chip, frame(number, engine, body).encode())


def main():
    ask = argparse.ArgumentParser(description="A pretend engine plug.")
    ask.add_argument("--port", required=True, help="where to put it, such as /dev/ttyACM0")
    ask.add_argument("--engines", type=int, choices=(1, 2), default=1)
    ask.add_argument("--event", choices=("hot",), help="hot: the first engine overheats over two minutes")
    args = ask.parse_args()
    chip, port = make_port(args.port)
    print("engine: ready on", args.port, flush=True)
    try:
        run(chip, port, args.engines, args.event)
    finally:
        if os.path.islink(args.port) and os.readlink(args.port) == os.ttyname(port):
            os.unlink(args.port)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    main()
