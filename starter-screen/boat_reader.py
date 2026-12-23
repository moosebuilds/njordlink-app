"""Reads the boat, and decides what may be shown. Every recipe uses this one file.

To use a real box, change `read` so it returns the shape in pretend-boat/MESSAGE_SHAPE.md.
Nothing here can write to a boat: it makes GET requests and no others.
"""

import argparse
import http.client
import json
import traceback
import urllib.error
import urllib.request
from collections import namedtuple
from pathlib import Path

BOAT = "http://127.0.0.1:8765"
OLD_AFTER_S = 30
LARGEST_REPLY = 5000000

# Every reading a recipe may use, and the unit it must arrive in.
UNITS = {
    "position.latitude": "deg",
    "position.longitude": "deg",
    "speed": "kn",
    "depth": "m",
    "wind.speed": "kn",
    "wind.angle": "deg",
    "engine.port.rpm": "rpm",
    "engine.port.coolant": "C",
    "engine.starboard.rpm": "rpm",
    "engine.starboard.coolant": "C",
    "battery.house.voltage": "V",
    "battery.house.charge": "%",
    "battery.start.voltage": "V",
    "tank.fuel.level": "%",
    "tank.water.level": "%",
    "tank.waste.level": "%",
    "bilge.pump.running": "on/off",
}

# state is "fresh", "old" or "no data"; value is None when there is no data.
Reading = namedtuple("Reading", "state value age")


class Unreachable(Exception):
    """Nothing answered."""


class _StayHere(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _StayHere)


def get(url, timeout=3):
    """One GET. Returns (status, content type, body); raises Unreachable if nothing answers."""
    try:
        with _opener.open(url, timeout=timeout) as reply:
            return reply.status, reply.headers.get_content_type(), reply.read(LARGEST_REPLY + 1)
    except urllib.error.HTTPError as exc:
        exc.close()
        return exc.code, "", b""
    except OSError as exc:
        raise Unreachable("nothing answered at %s (%s)" % (url, getattr(exc, "reason", exc))) from exc
    except http.client.HTTPException:
        return 0, "", b""


def read(path, boat=BOAT):
    """Returns (reply, problem). A reply that cannot be used is {} with the problem in words."""
    status, _, body = get(boat + path)
    if status != 200:
        return {}, "%s answered with an error" % path
    if len(body) > LARGEST_REPLY:
        return {}, "the reply from %s is too large" % path
    try:
        reply = json.loads(body)
    except (ValueError, RecursionError):
        return {}, "the reply from %s is not JSON" % path
    if not isinstance(reply, dict):
        return {}, "the reply from %s is not a set of named values" % path
    return reply, None


def is_number(value):
    # True and False are not numbers here, and neither are NaN and infinity.
    return type(value) in (int, float) and abs(value) < 1e12


def reading(reply, name, now):
    rows = reply.get("readings")
    row = rows.get(name) if isinstance(rows, dict) else None
    if not isinstance(row, dict) or row.get("unit") != UNITS[name] or not is_number(row.get("at")):
        return Reading("no data", None, None)
    value = row.get("value")
    if not (type(value) is bool if UNITS[name] == "on/off" else is_number(value)):
        return Reading("no data", None, None)
    age = now - row["at"]
    return Reading("fresh" if 0 <= age <= OLD_AFTER_S else "old", value, age)


def worst(found):
    states = [r.state for r in found]
    return next((s for s in ("no data", "old") if s in states), "fresh")


def age_words(age):
    if age < 0:
        return "stamped in the future"
    if age < 120:
        return "%d s ago" % age
    return "%d min ago" % (age // 60) if age < 7200 else "%d h ago" % (age // 3600)


def tile(reply, now, title, names, show):
    """One tile. `show` gets the values in the order of `names` and returns the words."""
    found = [reading(reply, name, now) for name in names]
    state = worst(found)
    stale = [r.age for r in found if r.state == "old"]
    if state == "no data" or min(stale, default=0) < 0:
        return {"title": title, "state": "no data", "value": "no data",
                "note": "" if state == "no data" else age_words(min(stale))}
    note = "old: " + age_words(max(stale)) if stale else ""
    return {"title": title, "state": state, "value": show(*[r.value for r in found]), "note": note}


def tile_fault(reply, now, names, shown):
    """Why a tile does not show these readings live, or None. `shown` is the tile, or None.

    A check prints this and never the tile's own words: a mixed-up tile could hold the position.
    """
    if shown is None:
        return "no such tile"
    sent = tile(reply, now, "", names, lambda *values: "")
    if sent["state"] != "fresh":
        return sent["note"] or sent["state"]
    return None if shown["state"] == "fresh" else "the boat sent it, and the tile does not show it as live"


def fault_words(exc):
    """The kind of fault and where it was, never its words: they can hold the boat's position."""
    spot = traceback.extract_tb(exc.__traceback__)[-1]
    return "%s at %s line %d" % (type(exc).__name__, Path(spot.filename).name, spot.lineno)


def boat_address(text):
    if not text.startswith(("http://", "https://")):
        raise argparse.ArgumentTypeError("write the address as http://127.0.0.1:8765")
    return text.rstrip("/")


def run_check(check):
    """Run check(boat) -> (result, words), print one line, and return the exit code."""
    parser = argparse.ArgumentParser(description="Checks this recipe against the pretend boat.")
    parser.add_argument("--boat", type=boat_address, default=BOAT)
    boat = parser.parse_args().boat
    try:
        result, words = check(boat)
    except Unreachable as exc:
        result, words = "UNCONFIRMED", "%s. Start the pretend boat, then run this again." % exc
    except Exception as exc:  # a changed recipe may fail in any way
        result, words = "FAIL", "the check could not finish: " + fault_words(exc)
    print("%s: %s" % (result, words))
    return 0 if result == "PASS" else 1
