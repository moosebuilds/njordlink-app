"""A pretend Victron device on a pretend VE.Direct to USB cable. This is the only made-up part.

    pretend.py --port /dev/ttyUSB0 [--device shunt|solar]

A real one sends a block of figures each second as lines of text, and nobody has to ask for them. This does the same.
Every figure is invented. The battery is the same one the pretend NMEA 2000 wires show, so the two agree.
"""
import argparse
import fcntl
import math
import os
import pty
import select
import struct
import sys
import termios
import time
import tty

AMP_HOURS = 400  # the size of the pretend house battery
SWING = 7200     # seconds from emptying, to filling, to emptying again
DEVICE = "solar"  # which of the two this folder's is, unless it's told


def shunt(t):
    """A battery monitor, t seconds after the start. What has gone out of the battery is its amps added up."""
    turn = 2 * math.pi * t / SWING
    amps = -12.3 * math.cos(turn)
    used = 0.24 * AMP_HOURS + 12.3 * SWING / 3600 / (2 * math.pi) * math.sin(turn)  # amp hours
    volts = 12.84 + 0.01 * (amps + 12.3)
    left = int((AMP_HOURS - used) / -amps * 60) if amps < -0.1 else -1  # minutes, and -1 when it isn't emptying
    return [("PID", "0xA389"), ("V", round(volts * 1000)), ("VS", 12710), ("I", round(amps * 1000)),
            ("P", round(volts * amps)), ("CE", round(-used * 1000)), ("SOC", round(1000 * (1 - used / AMP_HOURS))),
            ("TTG", left), ("Alarm", "OFF"), ("AR", 0), ("BMV", "SmartShunt 500A/50mV"), ("FW", "0419"), ("MON", 0)]


def solar(t):
    """A solar charger, t seconds after the start. Today's total is its watts added up, and starts again each day."""
    t %= 86400
    watts = 200 + 40 * math.sin(t / 600)
    today = 0.85 + (200 * t + 40 * 600 * (1 - math.cos(t / 600))) / 3.6e6  # kWh
    volts = 12.95
    return [("PID", "0xA056"), ("FW", "164"), ("SER#", "HQ00PRETEND"), ("V", round(volts * 1000)),
            ("I", round(watts * 0.97 / volts * 1000)), ("VPV", 36500), ("PPV", round(watts)), ("CS", 3), ("MPPT", 2),
            ("OR", "0x00000000"), ("ERR", 0), ("H19", 41250), ("H20", int(today * 100)), ("H21", 245), ("H22", 132),
            ("H23", 251), ("HSDS", 200)]


def block(fields):
    """One block as it goes down the cable. Its last byte makes all of them add up to a multiple of 256."""
    body = b"".join(b"\r\n%s\t%s" % (label.encode(), str(value).encode()) for label, value in fields) + b"\r\nChecksum\t"
    return body + bytes([-sum(body) % 256])


def aside():
    """A message in Victron's other language, HEX, which a real device drops in when it likes: the battery's size."""
    body = struct.pack("<HBH", 0x1000, 0, AMP_HOURS)
    return b":A%s%02X\n" % (body.hex().upper().encode(), (0x55 - 0xA - sum(body)) % 256)


def main(argv=None):
    ap = argparse.ArgumentParser(description="A pretend Victron device on a pretend cable.")
    ap.add_argument("--port", required=True, help="where to put the cable, such as /dev/ttyUSB0")
    ap.add_argument("--device", choices=("shunt", "solar"), default=DEVICE)
    args = ap.parse_args(argv)
    if os.path.lexists(args.port):
        if not os.path.islink(args.port):
            print("There is a real port at %s. This is for a pretend box only." % args.port, file=sys.stderr)
            return 2
        os.unlink(args.port)
    device, port = pty.openpty()
    tty.setraw(device)
    tty.setraw(port)
    os.symlink(os.ttyname(port), args.port)
    print("%s: ready on %s" % (args.device, args.port), flush=True)

    figures, began, due, sent = {"shunt": shunt, "solar": solar}[args.device], time.time(), 0.0, 0
    while True:
        if select.select([device], [], [], 0.1)[0]:  # a real one can have its settings changed this way, so say so
            print("%s: heard %r" % (args.device, os.read(device, 4096)), flush=True)
        if time.time() < due:
            continue
        due = time.time() + 1
        waiting = struct.unpack("i", fcntl.ioctl(port, termios.FIONREAD, b"\0" * 4))[0]
        if waiting:  # nobody is listening. A cable doesn't save things up, and a full one would stop this program
            continue
        out, sent = block(figures(time.time() - began)), sent + 1
        if sent % 5 == 0:
            out = out[:len(out) // 2] + aside() + out[len(out) // 2:]
        os.write(device, out)


if __name__ == "__main__":
    sys.exit(main())
