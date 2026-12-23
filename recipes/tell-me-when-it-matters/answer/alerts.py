#!/usr/bin/env python3
"""Says so once when something on the boat needs you, and once when it is over.

    python3 recipes/tell-me-when-it-matters/answer/alerts.py --anchor=LAT,LON
    python3 recipes/tell-me-when-it-matters/answer/alerts.py

It only reads. --anchor saves where the anchor is, outside this folder, for the watch, the tile and
the check. After that, start it without. It prints each message; change `send` to send it somewhere too.
"""

import argparse
import json
import math
import os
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
    "anchor_radius_m": 40,
    "anchor_inside_m": 5,       # and call it over only when she is this far back inside
    "quiet_after_s": 60,
    "look_every_s": 1,
}
# The owner's own folder, so a real position is never in a file in this one.
ANCHOR_FILE = Path.home() / ".my-boat-anchor.json"
HOW = "python3 recipes/tell-me-when-it-matters/answer/alerts.py --anchor=LAT,LON"


class NoAnchor(Exception):
    """Where the anchor is has not been saved, or cannot be read back."""


def anchor_place(text):
    try:
        lat, lon = (float(part) for part in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("use LAT,LON in degrees, such as 10.0,-40.0")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise argparse.ArgumentTypeError("latitude is -90 to 90, longitude -180 to 180")
    return lat, lon


def save_anchor(place):
    part = ANCHOR_FILE.with_name(ANCHOR_FILE.name + ".part")
    try:
        part.write_text(json.dumps({"latitude": place[0], "longitude": place[1]}), encoding="utf-8")
        os.replace(part, ANCHOR_FILE)
    except OSError as exc:
        raise NoAnchor("cannot save the anchor in %s (%s)" % (ANCHOR_FILE, exc.strerror)) from None


def saved_anchor():
    """(latitude, longitude). Raises NoAnchor, whose words never hold the position."""
    try:
        row = json.loads(ANCHOR_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise NoAnchor("no anchor saved yet. Where is it? Save it with: " + HOW) from None
    except (OSError, ValueError, RecursionError):
        row = None
    place = (row.get("latitude"), row.get("longitude")) if isinstance(row, dict) else (None, None)
    if not all(map(br.is_number, place)) or abs(place[0]) > 90 or abs(place[1]) > 180:
        raise NoAnchor("cannot use the saved anchor in %s. Save it again with: %s" % (ANCHOR_FILE, HOW))
    return place


def deliver(words):
    print(time.strftime("%H:%M:%S"), words, flush=True)


def send(words):
    """Put the owner's message service here. A check never calls this."""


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
    away = metres_apart(latitude, longitude, *saved_anchor())
    limit = SETTINGS["anchor_radius_m"] - (SETTINGS["anchor_inside_m"] if already_on else 0)
    return away > limit, "%.0f m from the anchor" % away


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
        if any(r.state == "old" and r.age < 0 for r in found) and state != "no data":
            seen[title] = (None, br.age_words(-1))
        elif state != "fresh":
            seen[title] = (None, state)
        else:
            try:
                seen[title] = rule(*[r.value for r in found], title in already_on)
            except NoAnchor as exc:
                seen[title] = (None, str(exc))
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


showing = set()  # the alerts now on the screen, so a tile clears where the watch does


def tiles(reply, now, boat):
    drawn = []
    for title, (state, words) in look(reply, now, showing).items():
        if words == "old":
            drawn.append({"title": title, "state": "old", "note": "", "value": "cannot tell, reading is old"})
        elif state is None:
            drawn.append({"title": title, "state": "no data", "value": "no data",
                          "note": "" if words == "no data" else words})
        else:
            (showing.add if state else showing.discard)(title)
            drawn.append({"title": title, "state": "alert" if state else "fresh",
                          "value": words, "note": ""})
    return drawn


def main():
    parser = argparse.ArgumentParser(description="Says when something on the boat needs you.")
    parser.add_argument("--boat", type=br.boat_address, default=br.BOAT)
    parser.add_argument("--anchor", type=anchor_place, metavar="LAT,LON",
                        help="save where the anchor was dropped, as --anchor=LAT,LON")
    parser.add_argument("--print-only", action="store_true", help="send no message anywhere; the check uses this")
    args = parser.parse_args()
    boat, watch = args.boat, Watch(time.time())
    try:
        if args.anchor:
            save_anchor(args.anchor)
        saved_anchor()
        deliver("Watching %s" % boat)
        while True:
            saved_anchor()
            try:
                reply, _ = br.read("/readings", boat)
            except br.Unreachable:
                reply = {}
            for words in watch.step(reply, time.time()):
                deliver(words)
                if not args.print_only:
                    send(words)
            time.sleep(SETTINGS["look_every_s"])
    except NoAnchor as exc:
        print("The watch has stopped: %s" % exc, flush=True)
        return 1
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
