#!/usr/bin/env python3
"""Says so once when something on the boat needs you, and once when it is over.

    python3 recipes/tell-me-when-it-matters/answer/alerts.py

It only reads. Give a real anchor position when you start it, with --anchor=LAT,LON, not in this file.
It prints each message; change `deliver` to send it somewhere.
"""

import argparse
import math
import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "starter-screen"))
import boat_reader as br  # noqa: E402

# Replace every value here with the owner's own.
SETTINGS = {
    "house_low_v": 12.0,        # tell me below this
    "house_recovered_v": 12.4,  # and call it over only above this
    "anchor": (10.0, -40.0),    # the pretend boat's; use --anchor for a real one
    "anchor_radius_m": 40,
    "quiet_after_s": 60,
    "look_every_s": 5,
}


def anchor_place(text):
    try:
        lat, lon = (float(part) for part in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("use LAT,LON in degrees, such as 10.0,-40.0")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise argparse.ArgumentTypeError("latitude is -90 to 90, longitude -180 to 180")
    return lat, lon


def deliver(words):
    print(time.strftime("%H:%M:%S"), words, flush=True)


def metres_apart(lat1, lon1, lat2, lon2):
    a, b = math.radians(lat1), math.radians(lat2)
    h = (math.sin((b - a) / 2) ** 2
         + math.cos(a) * math.cos(b) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371000 * math.asin(math.sqrt(min(1.0, h)))


def house(volts, already_on):
    limit = SETTINGS["house_recovered_v"] if already_on else SETTINGS["house_low_v"]
    return volts < limit, "%.1f V" % volts


def bilge(running, already_on):
    return running, "running" if running else "not running"


def anchor(latitude, longitude, already_on):
    away = metres_apart(latitude, longitude, *SETTINGS["anchor"])
    return away > SETTINGS["anchor_radius_m"], "%.0f m from the anchor" % away


# Title, the readings it needs, the rule, and the words when it starts and when it is over.
RULES = [
    ("House battery alert", ["battery.house.voltage"], house,
     "House battery is low", "House battery has recovered"),
    ("Bilge pump alert", ["bilge.pump.running"], bilge,
     "Bilge pump is on", "Bilge pump has stopped"),
    ("Anchor alert", ["position.latitude", "position.longitude"], anchor,
     "The boat has left its anchor circle", "The boat is back in its anchor circle"),
]


def look(reply, now, already_on=()):
    """{title: (True, False or None, words)}. None means it cannot tell, never "all clear"."""
    seen = {}
    for title, names, rule, _, _ in RULES:
        found = [br.reading(reply, name, now) for name in names]
        state = br.worst(found)
        if state != "fresh":
            seen[title] = (None, state)
        else:
            seen[title] = rule(*[r.value for r in found], title in already_on)
    return seen


class Watch:
    """Remembers what it has said, so each thing is said once."""

    def __init__(self, now):
        self.on, self.lost, self.quiet = set(), set(), False
        self.known = {rule[0]: now for rule in RULES}

    def step(self, reply, now):
        said, seen, limit = [], look(reply, now, self.on), SETTINGS["quiet_after_s"]
        for title, (state, _) in seen.items():
            if state is not None:
                self.known[title] = now
        lost = {title for title in seen if now - self.known[title] > limit}
        if len(lost) == len(seen):
            if not self.quiet:
                said.append("The boat has gone quiet: nothing fresh for over %d s" % limit)
            self.quiet = True
            return said
        if self.quiet and any(state is not None for state, _ in seen.values()):
            said.append("The boat is talking again")
            self.quiet = False
        if not self.quiet:
            said += ["%s cannot be checked: %s" % (t, seen[t][1]) for t in sorted(lost - self.lost)]
            said += ["%s can be checked again" % t for t in sorted(self.lost - lost)]
            self.lost = lost
        for title, _, _, starts, ends in RULES:
            state, words = seen[title]
            if state and title not in self.on:
                self.on.add(title)
                said.append("%s: %s" % (starts, words))
            elif state is False and title in self.on:
                self.on.remove(title)
                said.append("%s: %s" % (ends, words))
        return said


def tiles(reply, now, boat):
    drawn = []
    for title, (state, words) in look(reply, now).items():
        if state is None:
            drawn.append({"title": title, "state": words, "note": "",
                          "value": "no data" if words == "no data" else "cannot tell, reading is old"})
        else:
            drawn.append({"title": title, "state": "alert" if state else "fresh",
                          "value": words, "note": ""})
    return drawn


def main():
    parser = argparse.ArgumentParser(description="Says when something on the boat needs you.")
    parser.add_argument("--boat", type=br.boat_address, default=br.BOAT)
    parser.add_argument("--anchor", type=anchor_place, default=SETTINGS["anchor"],
                        help="where the anchor was dropped, as --anchor=LAT,LON")
    args = parser.parse_args()
    boat, SETTINGS["anchor"] = args.boat, args.anchor
    watch = Watch(time.time())
    deliver("Watching %s" % boat)
    try:
        while True:
            try:
                reply, _ = br.read("/readings", boat)
            except br.Unreachable:
                reply = {}
            for words in watch.step(reply, time.time()):
                deliver(words)
            time.sleep(SETTINGS["look_every_s"])
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
