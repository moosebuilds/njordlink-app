"""The pretend NMEA 2000 wires. This is the only made-up part of the box.

A NjordLINK+ has a gateway chip inside it, an iKonvert, that turns the boat's NMEA 2000 network into text on the
serial port /dev/ttyAMA0. This plays that chip: it makes the port, answers as the chip does, and sends the messages
a boat would. Everything from the port inwards is the real thing and can't tell.

Every figure is invented. She is in the middle of the Atlantic, going nowhere in particular.
"""
import base64
import fcntl
import math
import os
import pty
import re
import select
import struct
import termios
import time
import tty

PORT = "/dev/ttyAMA0"
NONE16, NONE8 = 0xFFFF, 0xFF  # how NMEA 2000 says "not known"


def turn(degrees):
    return int(math.radians(degrees % 360) * 10000)


def kelvin(celsius):
    return int((celsius + 273.15) * 100)


def tank(kind, percent, tenths_of_a_litre):
    return struct.pack("<BhIB", kind << 4, int(percent / 0.004), tenths_of_a_litre, NONE8)


def messages(t):
    """(message number, who sent it, its bytes) for each message, t seconds after the start."""
    sway = math.sin(t / 7)
    yield 127250, 10, struct.pack("<BHhhB", 0, turn(90 + 3 * sway), 0x7FFF, 0x7FFF, 0xFD)            # heading, magnetic
    yield 129025, 11, struct.pack("<ii", int(10.0 * 1e7), int((-40.0 + (t % 86400) * 1.46e-5) * 1e7))  # where she is
    yield 129026, 11, struct.pack("<BBHHH", 0, 0xFC, turn(90), 160, NONE16)                          # course and speed
    yield 128267, 12, struct.pack("<BIhB", 0, int((4.2 + 0.1 * sway) * 100), 500, NONE8)             # depth
    yield 130306, 13, struct.pack("<BHHBH", 0, int((6 + sway) * 100), turn(45), 0xFA, NONE16)        # wind
    yield 127488, 14, struct.pack("<BHHbH", 0, int((1800 + 20 * sway) * 4), 1500, 0, NONE16)         # engine speed
    yield 127489, 14, struct.pack("<BHHHhhIHHBHHbb", 0, 4000, NONE16, kelvin(80), 1410, 62, 337320,  # engine health
                                  1000, 300, NONE8, 0, 0, 40, 0x7F)
    yield 127508, 15, struct.pack("<BhhHB", 0, 1284, -123, kelvin(18), 0)                            # house battery
    yield 127508, 15, struct.pack("<BhhHB", 1, 1271, 0, NONE16, 0)                                   # start battery
    yield 127506, 15, struct.pack("<BBBBBHH", 0, 0, 0, 76, NONE8, NONE16, NONE16)                    # battery charge
    # Viam's reader keeps one message for each number, sender and instance. These are all instance 0, as on many
    # boats, so each has a sender of its own.
    yield 127505, 16, tank(0, 62, 4000)                                                              # fuel
    yield 127505, 17, tank(1, 48, 3000)                                                              # water
    yield 127505, 18, tank(5, 20, 1000)                                                              # waste


def main():
    chip, port = pty.openpty()
    tty.setraw(chip)
    tty.setraw(port)
    if os.path.lexists(PORT):
        if not os.path.islink(PORT):
            raise SystemExit("There is a real port at %s. This is for a pretend box only." % PORT)
        os.unlink(PORT)
    os.symlink(os.ttyname(port), PORT)
    print("wires: ready on", PORT, flush=True)

    def say(line):
        os.write(chip, (line + "\r\n").encode())

    began, due, heard = time.time(), 0.0, b""
    while True:
        if select.select([chip], [], [], 0.1)[0]:
            heard += os.read(chip, 4096)
            *lines, heard = re.split(rb"[\r\n]+", heard)
            for line in lines:
                if line.startswith(b"$PDGY,"):  # the reader sets the chip up, and the chip says yes
                    say("$PDGY,ACK," + line.decode("ascii", "replace")[6:])
        if time.time() < due:
            continue
        due, t = time.time() + 1, time.time() - began
        waiting = struct.unpack("i", fcntl.ioctl(port, termios.FIONREAD, b"\0" * 4))[0]
        if waiting:  # nobody is listening yet. A wire doesn't save things up, and a full port would stop this program
            continue
        say("$PDGY,000000,4,0,7,%d,1,0" % t)  # the chip's own heartbeat
        for number, sender, body in messages(t):
            say("!PDGY,%d,3,%d,255,%.3f,%s" % (number, sender, t, base64.b64encode(body).decode()))


if __name__ == "__main__":
    main()
