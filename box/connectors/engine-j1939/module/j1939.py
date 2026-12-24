"""Turns J1939 messages, the standard way engines talk, into the app's readings. It opens nothing and sends nothing.

The messages are the published ones: SAE J1939-71 for the figures, J1939-73 for faults and J1939-21 for a fault list
too long for one message. A maker's private messages are skipped.
"""

LONG, LONG_PART, FAULTS = 60416, 60160, 65226
GAP = 2.0  # seconds. A long message with a longer wait than this in it is broken

# message number: (reading, unit, first byte, bytes, what to multiply by, what to add)
FIGURES = {
    61444: [("rpm", "rpm", 3, 2, 0.125, 0)],
    61443: [("throttle", "%", 1, 1, 0.4, 0), ("load", "%", 2, 1, 1, 0)],
    65262: [("coolant", "C", 0, 1, 1, -40)],
    65263: [("oil_pressure", "kPa", 3, 1, 4, 0)],
    65253: [("hours", "h", 0, 4, 0.05, 0)],
    65266: [("fuel_rate", "L/h", 0, 2, 0.05, 0)],
    65270: [("boost", "kPa", 1, 1, 2, 0), ("intake", "C", 2, 1, 1, -40)],
    # Battery volts come in one of two places. The second is the one used if an engine fills in both.
    65271: [("voltage", "V", 6, 2, 0.05, 0), ("voltage", "V", 4, 2, 0.05, 0)],
}
HIGHEST = {1: 0xFA, 2: 0xFAFF, 4: 0xFAFFFFFF}  # anything above this means "not available" or "in error"

PARTS = {91: "Throttle", 92: "Load", 100: "Oil pressure", 102: "Boost", 105: "Intake air", 110: "Coolant temperature",
         158: "Battery volts", 168: "Battery volts", 183: "Fuel rate", 190: "Revs"}
TOO_HIGH, TOO_LOW = {0, 15, 16}, {1, 17, 18}


def fault_words(body):
    """What a whole fault message says, or None if it says it doesn't know. A broken one is a ValueError."""
    if len(body) < 6 or (len(body) - 2) % 4:
        raise ValueError("a fault message of %d bytes" % len(body))
    lamps = [body[0] >> shift & 3 for shift in (0, 2, 4, 6)]
    faults = [body[i:i + 4] for i in range(2, len(body), 4)]
    faults = [f for f in faults if f not in (bytes(4), b"\xff" * 4)]
    if faults:
        a, b, c, d = faults[0]
        part, kind = a | b << 8 | (c & 0xE0) << 11, c & 0x1F
        if d & 0x80:  # an older numbering, which can't be told apart from two others
            words = "A fault, numbered in an older way this can't read"
        else:
            says = " too high" if kind in TOO_HIGH else " too low" if kind in TOO_LOW else " fault"
            words = "%s (SPN %d FMI %d)" % (PARTS[part] + says if part in PARTS else "Fault", part, kind)
        return words + (", and %d more" % (len(faults) - 1) if faults[1:] else "")
    if 1 in lamps:
        return "A warning lamp is on, with no fault named"
    if body[:6] == b"\xff" * 6 or 2 in lamps:
        return None
    return "No active faults"


class Engines:
    """The latest figure for each reading, with the time it arrived."""

    def __init__(self, sides):
        self.sides = sides    # who sends it: which side that engine is on
        self.readings = {}    # the app's name for it: {"value", "unit", "at"}
        self.dropped = 0      # broken messages
        self._long = {}       # who sends it: a long fault message that is still arriving

    def hear(self, address, body, at):
        """One message, with its 29-bit address."""
        sender, number, to = address & 0xFF, address >> 8 & 0x3FFFF, 0xFF
        if number >> 8 & 0xFF < 240:  # this kind is sent to somebody, and names them where the others have a number
            number, to = number & 0x3FF00, number & 0xFF
        side = self.sides.get(sender)
        if side is None or address >> 29 or number not in (LONG, LONG_PART, FAULTS, *FIGURES):
            return
        if len(body) != 8:
            self.dropped += 1
        elif number == LONG:
            self._start_long(sender, body, at)
        elif number == LONG_PART:
            if to == 0xFF:
                self._add_long(sender, side, body, at)
        elif number == FAULTS:
            self._faults(side, body[:6], at)
        else:
            for part in {name for name, *_ in FIGURES[number]}:
                self.readings.pop("engine.%s.%s" % (side, part), None)
            for part, unit, first, size, times, plus in FIGURES[number]:
                raw = int.from_bytes(body[first:first + size], "little")
                if raw <= HIGHEST[size]:
                    self._keep(side, part, round(raw * times + plus, 3), unit, at)

    def _keep(self, side, part, value, unit, at):
        self.readings["engine.%s.%s" % (side, part)] = {"value": value, "unit": unit, "at": at}

    def _faults(self, side, body, at):
        try:
            words = fault_words(body)
        except ValueError:
            self.dropped += 1
            return
        if words is None:
            self.readings.pop("engine.%s.faults" % side, None)
        else:
            self._keep(side, "faults", words, "text", at)

    def _start_long(self, sender, body, at):
        if body[0] != 32:  # 32 is a long message to everybody. The rest is two others talking
            return
        if self._long.pop(sender, None):
            self.dropped += 1
        if int.from_bytes(body[5:8], "little") == FAULTS:
            self._long[sender] = {"size": body[1] | body[2] << 8, "parts": body[3], "got": b"", "next": 1, "at": at}

    def _add_long(self, sender, side, body, at):
        long = self._long.pop(sender, None)
        if long is None:
            return
        if body[0] != long["next"] or body[0] > long["parts"] or at - long["at"] > GAP:
            self.dropped += 1
            return
        long.update(got=long["got"] + body[1:], next=body[0] + 1, at=at)
        if body[0] < long["parts"]:
            self._long[sender] = long
        elif not len(long["got"]) - 7 < long["size"] <= len(long["got"]):
            self.dropped += 1
        else:
            self._faults(side, long["got"][:long["size"]], at)
