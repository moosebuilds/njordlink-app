#!/usr/bin/env python3
"""Does each tile show the number the boat sent?  python3 recipes/boat-on-any-screen/checks/check.py"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "starter-screen"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "answer"))
import boat_reader as br  # noqa: E402
import time  # noqa: E402
import tiles as answer  # noqa: E402

# Tile, the readings it must show in order, and how far rounding may move each.
# Take out a line when the owner's boat has not got that thing.
SHOWS = [
    ("House battery", (("battery.house.voltage", 0.051), ("battery.house.charge", 0.51))),
    ("Start battery", (("battery.start.voltage", 0.051),)),
    ("Fuel", (("tank.fuel.level", 0.51),)),
    ("Water", (("tank.water.level", 0.51),)),
    ("Waste", (("tank.waste.level", 0.51),)),
    ("Depth", (("depth", 0.051),)),
    ("Wind", (("wind.speed", 0.51), ("wind.angle", 0.51))),
    ("Port engine", (("engine.port.rpm", 0.51), ("engine.port.coolant", 0.51))),
    ("Starboard engine", (("engine.starboard.rpm", 0.51), ("engine.starboard.coolant", 0.51))),
]


def check(boat):
    reply, problem = br.read("/readings", boat)
    now = time.time()
    drawn = {t["title"]: t for t in answer.tiles(reply, now, boat)}
    wrong = []
    for title, names in SHOWS:
        shown = drawn.get(title)
        fault = br.tile_fault(reply, now, [name for name, _ in names], shown)
        if fault:
            wrong.append("%s: %s" % (title, fault))
        else:
            numbers = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", shown["value"])]
            sent = [reply["readings"][name]["value"] for name, _ in names]
            if title == "Wind":
                # The tile gives the angle off the bow and a side; turn it back to 0 to 360.
                if len(numbers) > 1 and shown["value"].endswith("port"):
                    numbers[1] = 360 - numbers[1]
                if len(numbers) > 1:
                    sent[1] %= 360
                    numbers[1] = sent[1] + (numbers[1] - sent[1] + 180) % 360 - 180
            if len(numbers) < len(sent) or any(
                    abs(n - s) > room for n, s, (_, room) in zip(numbers, sent, names)):
                # What the tile shows stays out of this: tiles that got mixed up could hold the position.
                private = any(name.startswith("position.") for name, _ in names)
                wrong.append("%s: the tile does not show what the boat sent%s" % (title, "" if private else ", %s" % sent))
    if wrong:
        return "FAIL", "; ".join(([problem] if problem else []) + wrong)
    return "PASS", "%d tiles show what the boat sent" % len(SHOWS)


if __name__ == "__main__":
    sys.exit(br.run_check(check))
