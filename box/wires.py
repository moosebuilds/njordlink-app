"""The pretend NMEA 2000 wires. This is the only made-up part of the box.

A NjordLINK+ has a gateway chip inside it, an iKonvert, that turns the boat's NMEA 2000 network into text on the
serial port /dev/ttyAMA0. This plays that chip: it makes the port, answers as the chip does, and sends the messages
a boat would. Everything from the port inwards is the real thing and can't tell.

The messages come from the folders in connectors/ whose plug is `nmea2000`: the boat's instruments always, and
whatever else the owner picked. One that acts on what the box sends, as digital switching does, also has
heard(number, body). It's called for each message the box puts on the wires, and gives back any messages to answer
with at once.

Every figure is invented. She is in the middle of the Atlantic, going nowhere in particular.
"""
import base64
import fcntl
import importlib.util
import json
import os
import pty
import re
import select
import struct
import sys
import termios
import time
import tty
from pathlib import Path

PORT = "/dev/ttyAMA0"
PICKS = Path("/box-keys/picks.json")
CONNECTORS = Path(__file__).resolve().parent / "connectors"
PLUGS = ("nmea2000", "usb-can", "usb-serial", "network")
ALWAYS, MASTERVOLT = "nmea2000", "mastervolt-nmea2000"
NO_PICKS = ["engine-nmea2000"]  # the boat as she was before there were picks
SENT = re.compile(rb"!PDGY,(\d+),\d+,([A-Za-z0-9+/=]+)")  # how the box hands the chip a message for the wires


def stop(words):
    print("wires:", words, file=sys.stderr, flush=True)
    raise SystemExit(2)


def picked():
    """{id: its messages.py} for the instruments and each picked connector that is on the NMEA 2000 network."""
    try:
        ids = json.loads(PICKS.read_text(encoding="utf-8"))["connectors"]
        if not isinstance(ids, list) or not all(isinstance(one, str) for one in ids):
            raise TypeError("connectors should be a list of names")
    except FileNotFoundError:
        ids = NO_PICKS
    except (OSError, ValueError, KeyError, TypeError) as problem:
        stop("can't read the picks in %s (%s: %s). Run setup again." % (PICKS, type(problem).__name__, problem))
    known = sorted(path.parent.name for path in CONNECTORS.glob("*/connector.json"))
    found = {}
    for name in dict.fromkeys([ALWAYS, *ids]):
        if name not in known:
            stop("there's no connector called %r. There are: %s." % (name, ", ".join(known) or "none"))
        try:
            plug = json.loads((CONNECTORS / name / "connector.json").read_text(encoding="utf-8"))["plug"]
            if plug not in PLUGS:
                raise ValueError("no such plug as %r" % (plug,))
            if plug != "nmea2000":
                continue  # it has a pretend plug of its own
            spec = importlib.util.spec_from_file_location("messages_of_" + name, CONNECTORS / name / "messages.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.messages  # it has to have some
            found[name] = module
        except Exception as problem:
            stop("the connector %s doesn't work (%s: %s)." % (name, type(problem).__name__, problem))
    return found


def messages(t, sources=None):
    """[(message number, who sent it, its bytes)] for each message, t seconds after the start, in order of sender."""
    sources = picked() if sources is None else sources
    sent = []
    for name, source in sources.items():
        # Mastervolt's interface reports the house battery, so the instruments leave theirs out.
        less = {"house_battery": False} if name == ALWAYS and MASTERVOLT in sources else {}
        try:
            for number, sender, body in source.messages(t, **less):
                if type(number) is not int or type(sender) is not int or not isinstance(body, bytes):
                    raise TypeError("a message is (number, sender, bytes), not %r" % ((number, sender, body),))
                sent.append((number, sender, body))
        except Exception as problem:
            stop("the connector %s doesn't work (%s: %s)." % (name, type(problem).__name__, problem))
    return sorted(sent, key=lambda message: message[1])


def heard(line, sources):
    """The answers to one message the box sent, in the same form as messages(). A line that can't be read has none."""
    try:
        number, body = SENT.fullmatch(line).groups()
        number, body = int(number), base64.b64decode(body, validate=True)
        return [answer for source in sources.values() if hasattr(source, "heard")
                for answer in source.heard(number, body) or ()]
    except Exception as problem:  # it came from outside, so it can be anything
        print("wires: ignored a line that can't be read, %r (%s)" % (line[:80], type(problem).__name__), flush=True)
        return []


def main():
    sources = picked()
    messages(0, sources)  # a connector that doesn't work stops the box now, before there's a port to read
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

    def put(sent):
        for number, sender, body in sent:
            say("!PDGY,%d,3,%d,255,%.3f,%s" % (number, sender, time.time() - began, base64.b64encode(body).decode()))

    def unread():
        return struct.unpack("i", fcntl.ioctl(port, termios.FIONREAD, b"\0" * 4))[0]

    began, due, held = time.time(), 0.0, b""
    while True:
        if select.select([chip], [], [], 0.1)[0]:
            held += os.read(chip, 4096)
            *lines, held = re.split(rb"[\r\n]+", held)
            for line in lines:
                if line.startswith(b"$PDGY,"):  # the reader sets the chip up, and the chip says yes
                    say("$PDGY,ACK," + line.decode("ascii", "replace")[6:])
                elif line.startswith(b"!PDGY,"):
                    answers = heard(line, sources)
                    if not unread():
                        put(answers)
        if time.time() < due:
            continue
        due, t = time.time() + 1, time.time() - began
        if unread():  # nobody is listening yet. A wire doesn't save things up, and a full port would stop this program
            continue
        say("$PDGY,000000,4,0,7,%d,1,0" % t)  # the chip's own heartbeat
        put(messages(t, sources))


if __name__ == "__main__":
    main()
