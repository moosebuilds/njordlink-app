#!/usr/bin/env python3
"""Takes the position out of a real box's reply before anyone, or any AI, opens it.

    <the command that asks the box> | python3 starter-screen/hide_position.py > real-reply.json

The names, times and shape stay, and so do units with no digit in them. A value goes if its name or
its look could give the position away. Every other figure keeps one decimal place.

A position under a name that does not say so, such as x and y, looks like any other figure and
stays. In degrees, one decimal place is about 10 km. In degrees and minutes, such as 5130.1, it is
about 200 m, and with seconds a few metres. So the owner looks through the file before any AI does.
"""

import json
import re
import sys
import time

# Also joined to each other or to another word: latlng, latdeg, boatlat. The words that only look like
# it stay: late, latch, lone, longer, flat, gallon, nylon, salon, colon.
LAT_LON = re.compile(r"latitude|longitude|(lat|lon|long|lng)(lat|lon|lng)"
                     r"|(?<![a-z])(lat(?!e|ch)|lon(?!e|ge)|lng)"
                     r"|((?<!f)lat|(?<!l)(?<!y)(?<!sa)(?<!co)long?|lng)(?![a-z])", re.I)
NAMES = re.compile(r"position|coord|location|gps|gnss|geo|track|route|waypoint|nmea|pos(?![a-z])|"
                   + LAT_LON.pattern, re.I)
A_TIME = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:?\d\d)?")
# Under a position name only these words stay, and a large whole number only where its own name is a time's.
PLAIN = re.compile(r"deg|degrees|rad|°|m|km|nm|kn|[NSEW]|lat|lon|long|lng|[a-z_.]*(lat|long)itude")
TIME_NAME = re.compile(r"(?<![a-z])(at|time|timestamp|ts|when|date|utc|epoch|updated)(?![a-z])", re.I)
YEAR_S = 366 * 24 * 3600
GONE = "removed"


def apart(name):
    return re.sub(r"(?<=[a-z])(?=[A-Z])", "_", name)  # gpsLon is gps_Lon


def hide(value, now):
    if isinstance(value, dict):
        # A reading may carry its name beside its value: {"name": "latitude", "value": 10.0}.
        told = any(isinstance(v, str) and NAMES.search(apart(v)) for v in value.values())
        return {re.sub(r"\d+\.\d+", GONE, k): v if v is None or type(v) is bool
                else hide_named(v, now, k) if NAMES.search(apart(k)) or told
                else hide(v, now) for k, v in value.items()}
    if isinstance(value, list):
        return [hide(v, now) for v in value]
    if type(value) is float and abs(value) < 100000:
        return round(value, 1)
    if type(value) in (int, float):
        # A position can travel as one large whole number. Only a time in the last year is let by.
        a_time = any(0 <= now - value / size < YEAR_S for size in (1, 1000))
        return value if abs(value) < 100000 or a_time else GONE
    if isinstance(value, str) and re.search(r"\d", value) and not A_TIME.fullmatch(value):
        return GONE
    return value


def hide_named(value, now, name):
    """Under a name that means position: the shape, the units and the times stay, and the rest goes."""
    if isinstance(value, dict):
        return {re.sub(r"\d[\d.]*", GONE, k): hide_named(v, now, k) for k, v in value.items()}
    if isinstance(value, list):
        return [hide_named(v, now, name) for v in value[:1]]
    if isinstance(value, str):  # a place in words is a position too
        return value if PLAIN.fullmatch(value) or A_TIME.fullmatch(value) else GONE
    a_time = type(value) in (int, float) and TIME_NAME.search(apart(name)) and not LAT_LON.search(apart(name))
    return hide(value, now) if value is None or (a_time and abs(value) >= 100000) else GONE


def main():
    try:
        reply = json.loads(sys.stdin.buffer.read())
        print(json.dumps(hide(reply, time.time()), indent=2))
    except (ValueError, OverflowError, RecursionError):
        print("That was not JSON, so nothing was kept.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
