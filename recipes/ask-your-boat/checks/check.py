#!/usr/bin/env python3
"""Does the fact sheet say what the boat sent?  python3 recipes/ask-your-boat/checks/check.py"""

import math
import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "starter-screen"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "answer"))
import ask_boat  # noqa: E402
import boat_reader as br  # noqa: E402

# Take a name out when the owner's boat has not got that thing.
NEEDED = list(br.UNITS)
PLACE = ["position.latitude", "position.longitude"]
LEFT_OUT = ["%s: left out, private" % name for name in PLACE]


def position_fault(reply, said, now):
    """What is wrong with the two position lines, or None. It never holds a coordinate."""
    found = [br.reading(reply, name, now) for name in PLACE]
    state = br.worst(found)
    if state == "no data":
        return "position: no data"
    if state == "old":
        ages = [r.age for r in found]
        return "position is old, " + br.age_words(min(ages) if min(ages) < 0 else max(ages))
    try:
        (lat, lon), (sent_lat, sent_lon) = [float(said[n].split(" ")[0]) for n in PLACE], [r.value for r in found]
    except (KeyError, ValueError):
        return "position differs: the sheet has no figure for it"
    north = lat - sent_lat
    east = ((lon - sent_lon + 180) % 360 - 180) * math.cos(math.radians(sent_lat))
    if max(abs(lat - sent_lat), abs(lon - sent_lon)) < 0.00001:
        return None
    return "position differs by %.1f m" % (111195 * math.hypot(north, east))


def check(boat):
    reply, problem = br.read("/readings", boat)
    now = time.time()
    said = dict(line.partition(": ")[::2] for line in ask_boat.sheet(reply, now, with_position=True))
    wrong = []
    # The whole sheet, and the one an AI gets by asking for the position alone.
    plain = ask_boat.sheet(reply, now) + ask_boat.sheet(reply, now, ["position"])
    if any(line not in LEFT_OUT for line in plain if line.startswith("position")):
        wrong.append("position is on the sheet without being asked for")
    if set(PLACE) & set(NEEDED):
        wrong += filter(None, [position_fault(reply, said, now)])
    for name in [n for n in NEEDED if n not in PLACE]:
        words = said.get(name, "not on the sheet")
        if words in ("no data", "not on the sheet") or ", OLD, " in words:
            wrong.append("%s: %s" % (name, words[words.find("OLD, "):] if "OLD, " in words else words))
            continue
        figure, sent = words.split(",")[0].split(" ")[0], reply["readings"][name]["value"]
        same = figure == ("on" if sent else "off") if type(sent) is bool else abs(float(figure) - sent) < 0.00001
        if not same:
            # The sheet's own words stay out of this: lines that got mixed up could hold the position.
            wrong.append("%s: the sheet does not say what the boat sent, %s" % (name, sent))
    if wrong:
        return "FAIL", "; ".join(([problem] if problem else []) + wrong)
    return "PASS", "%d lines on the sheet match what the boat sent" % len(NEEDED)


if __name__ == "__main__":
    sys.exit(br.run_check(check))
