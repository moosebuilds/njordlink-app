"""The pretend NMEA 2000 wires. This is the only made-up part of the box.

A NjordLINK+ has a gateway chip inside it, an iKonvert, that turns the boat's NMEA 2000 network into text on the
serial port /dev/ttyAMA0. This plays that chip: it makes the port, answers as the chip does, and sends the messages
a boat would. Everything from the port inwards is the real thing and can't tell.

The messages come from the folders in connectors/ whose plug is `nmea2000`: the boat's instruments always (or as
many of their readings as the owner has), and whatever else the owner picked. One that acts on what the box sends, as digital switching does, also has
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
ALWAYS, MASTERVOLT, SWITCHING = "nmea2000", "mastervolt-nmea2000", "n2k-switching"
NO_PICKS = ["engine-nmea2000"]  # the boat as she was before there were picks
# The same rule as app/web/switching.js: these never go on an app, so a pretend boat never names one either.
NEVER_SWITCH = re.compile(
    r"windlass|anchor winch|thruster|auto ?pilot|auto ?helm|steering|rudder|ignition|starter"
    r"|\bengines?\b(?! (room|bay|space|hatch|compartment|box|light|fan|blower|cover)s?\b)"
    r"|\b(generator|genset|gen ?start)\b(?! (room|bay|space|light|fan|blower)s?\b)"
    r"|\b(gas|lpg|propane)\b",
    re.I,
)
# What the owner can say their displays show, and which of the instruments' messages (number, sender) each one is.
SHOWS = {
    "position": [(129025, 11), (129026, 11)],
    "heading": [(127250, 10)],
    "depth": [(128267, 12)],
    "wind": [(130306, 13)],
    "battery": [(127508, 15), (127506, 15)],
    "fuel": [(127505, 16)],
    "water": [(127505, 17)],
    "waste": [(127505, 18)],
}
# What real boxes have been seen to do, and a tidy pretend one doesn't. `tools trouble` turns each on and off while the
# box runs.
TROUBLES = {
    "gps-stops": "the GPS stops sending, and the box goes on handing out its last figures",
    "engine-alarm": "the engine reports Low Coolant Level. Needs the pick engine-nmea2000",
    "true-wind": "the wind comes as true wind only, with none measured on the boat",
    "chip-refuses": "the gateway chip turns down every message the box sends, so no numbered switch moves",
    "chip-quiet": "the gateway chip stops talking altogether",
    "batteries-swapped": "the house battery is number 1 and the start battery number 0, as on some boats",
}
GPS = (129025, 129026, 129029)
SENT = re.compile(rb"!PDGY,(\d+),\d+,([A-Za-z0-9+/=]+)")  # how the box hands the chip a message for the wires


def stop(words):
    print("wires:", words, file=sys.stderr, flush=True)
    raise SystemExit(2)


def check_switches(names, connectors=None):
    """Check the owner's switch names, and return them as a list or raise ValueError."""
    if connectors is not None and SWITCHING not in connectors:
        raise ValueError("--switches needs %s in --with" % SWITCHING)
    if not isinstance(names, list) or not names:
        raise ValueError("give 1 to 28 switch names")
    if len(names) > 28:
        raise ValueError("a bank holds at most 28 switches, and you gave %d" % len(names))
    seen = set()
    for one in names:
        if not isinstance(one, str) or not one.strip():
            raise ValueError("each switch name needs 1 to 40 characters (one was blank)")
        if one != one.strip():
            raise ValueError("switch name %r has spaces at the start or end" % (one,))
        if not one.isprintable():
            raise ValueError("switch name %r has characters that can't be printed" % (one,))
        if len(one) > 40:
            raise ValueError("each switch name needs 1 to 40 characters (%r is %d)" % (one, len(one)))
        key = " ".join(one.split()).casefold()
        if key in seen:
            raise ValueError("no two switches can have the same name (%s is in there twice)" % one)
        if NEVER_SWITCH.search(one):
            raise ValueError("%s can't be a switch here: steering, engines, generators, windlasses, thrusters and gas never go on an app" % one)
        seen.add(key)
    return list(names)


def check_shows(names):
    """Check which of the instruments' readings the owner has, and return them as a list or raise ValueError."""
    if not isinstance(names, list) or not names:
        raise ValueError("say at least one of: " + ", ".join(SHOWS))
    wrong = [str(one) for one in names if one not in SHOWS]
    if wrong:
        raise ValueError("the instruments have no %s. They have: %s" % (", ".join(wrong), ", ".join(SHOWS)))
    return [one for one in SHOWS if one in names]


def only(messages, wanted):
    """The same messages, less the ones the owner's displays don't show."""
    return lambda t, **less: [one for one in messages(t, **less) if one[:2] in wanted]


def picked():
    """{id: its messages.py} for the instruments and each picked connector that is on the NMEA 2000 network."""
    try:
        data = json.loads(PICKS.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise TypeError("picks should be a JSON object")
        ids = data["connectors"]
        if not isinstance(ids, list) or not all(isinstance(one, str) for one in ids):
            raise TypeError("connectors should be a list of names")
        own_switches = check_switches(data["switches"], ids) if "switches" in data else None
        shows = check_shows(data["shows"]) if "shows" in data else None
    except FileNotFoundError:
        ids, own_switches, shows = NO_PICKS, None, None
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
            if name == SWITCHING and own_switches:
                module.use(own_switches)
            if name == ALWAYS and shows:
                module.messages = only(module.messages, {one for each in shows for one in SHOWS[each]})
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


def troubles(before=frozenset()):
    """The troubles that are switched on. A list that can't be read, as when it's being written, leaves them as they were."""
    try:
        return frozenset(json.loads(PICKS.read_text(encoding="utf-8")).get("troubles", ())) & TROUBLES.keys()
    except (OSError, ValueError, TypeError, AttributeError):
        return before


def troubled(sent, on):
    """The messages as they'd arrive with those troubles."""
    for number, sender, body in sent:
        if "gps-stops" in on and number in GPS:
            continue
        if "engine-alarm" in on and number == 127489:  # the seventh of its warning lights
            body = body[:20] + struct.pack("<H", struct.unpack_from("<H", body, 20)[0] | 1 << 6) + body[22:]
        if "true-wind" in on and number == 130306:
            body = body[:5] + bytes([body[5] & 0xF8]) + body[6:]
        if "batteries-swapped" in on and number in (127506, 127508):
            at = 1 if number == 127506 else 0
            body = body[:at] + bytes([{0: 1, 1: 0}.get(body[at], body[at])]) + body[at + 1:]
        yield number, sender, body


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

    began, due, held, on = time.time(), 0.0, b"", frozenset()
    while True:
        if select.select([chip], [], [], 0.1)[0]:
            held += os.read(chip, 4096)
            *lines, held = re.split(rb"[\r\n]+", held)
            for line in lines:
                if "chip-quiet" in on:
                    continue
                if line.startswith(b"$PDGY,"):  # the reader sets the chip up, and the chip says yes
                    say("$PDGY,ACK," + line.decode("ascii", "replace")[6:])
                elif line.startswith(b"!PDGY,") and "chip-refuses" in on:
                    say("$PDGY,NAK")
                elif line.startswith(b"!PDGY,"):
                    answers = heard(line, sources)
                    if not unread():
                        put(troubled(answers, on))
        if time.time() < due:
            continue
        due, t = time.time() + 1, time.time() - began
        was, on = on, troubles(on)
        if on != was:
            print("wires: trouble switched on:", ", ".join(sorted(on)) or "none", flush=True)
        if "chip-quiet" in on:
            continue
        if unread():  # nobody is listening yet. A wire doesn't save things up, and a full port would stop this program
            continue
        say("$PDGY,000000,4,0,7,%d,1,0" % t)  # the chip's own heartbeat
        put(troubled(messages(t, sources), on))


if __name__ == "__main__":
    main()
