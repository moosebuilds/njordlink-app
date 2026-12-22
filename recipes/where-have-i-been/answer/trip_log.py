#!/usr/bin/env python3
"""Turns the boat's stored history into a list of trips.

    python3 recipes/where-have-i-been/answer/trip_log.py
"""

import argparse
import math
import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "starter-screen"))
import boat_reader as br  # noqa: E402

# Replace these with what suits the owner's boat.
UNDER_WAY_KN = 1.0      # at or above this the boat is moving
STOP_ENDS_TRIP_S = 600  # a stop, or a gap in the record, longer than this ends the trip
SHORTEST_TRIP_S = 300
RECORD_OLD_S = 600


def nautical_miles(a, b):
    lat1, lat2 = math.radians(a["latitude"]), math.radians(b["latitude"])
    h = (math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2)
         * math.sin(math.radians(b["longitude"] - a["longitude"]) / 2) ** 2)
    return 2 * 3440.065 * math.asin(math.sqrt(min(1.0, h)))


def usable(points, now):
    """(good points in time order, how many were left out)."""
    if not isinstance(points, list):
        return [], 0
    good = {}
    for p in points:
        if (isinstance(p, dict) and all(br.is_number(p.get(k)) for k in ("at", "latitude", "longitude", "speed"))
                and 0 < p["at"] <= now and abs(p["latitude"]) <= 90 and abs(p["longitude"]) <= 180):
            good[p["at"]] = p
    return [good[at] for at in sorted(good)], len(points) - len(good)


def find_trips(points):
    """Trips as {started, ended, miles}, oldest first, from points in time order."""
    trips, run, before = [], [], None
    for p in points + [None]:
        # A silence in the record ends a trip: the boat may have been anywhere.
        gap = p is None or (before is not None and p["at"] - before["at"] > STOP_ENDS_TRIP_S)
        moving = [q for q in run if q["speed"] >= UNDER_WAY_KN]
        if run and (gap or p["at"] - moving[-1]["at"] > STOP_ENDS_TRIP_S):
            run = [q for q in run if q["at"] <= moving[-1]["at"]]
            if run[-1]["at"] - run[0]["at"] >= SHORTEST_TRIP_S:
                trips.append({"started": run[0]["at"], "ended": run[-1]["at"],
                              "miles": sum(nautical_miles(a, b) for a, b in zip(run, run[1:]))})
            run = []
        if p is not None and (run or p["speed"] >= UNDER_WAY_KN):
            run.append(p)
        before = p
    return trips


def words(trip):
    minutes = round((trip["ended"] - trip["started"]) / 60)
    return "%.1f nm in %d h %02d min" % (trip["miles"], minutes // 60, minutes % 60)


def when(at):
    return time.strftime("%a %d %b %H:%M", time.localtime(at))


def tiles(reply, now, boat):
    try:
        history, _ = br.read("/history", boat)
    except br.Unreachable:
        history = {}
    points, _ = usable(history.get("points"), now)
    if not points:
        return [{"title": "Last trip", "state": "no data", "value": "no data", "note": ""}]
    trips = find_trips(points)
    old = now - points[-1]["at"] > RECORD_OLD_S
    note = "ended " + when(trips[-1]["ended"]) if trips else ""
    if old:
        note = ("%s; " % note if note else "") + "the record stops at " + when(points[-1]["at"])
    return [{"title": "Last trip", "state": "old" if old else "fresh",
             "value": words(trips[-1]) if trips else "none in the record", "note": note}]


def main():
    parser = argparse.ArgumentParser(description="Lists the trips in the boat's history.")
    parser.add_argument("--boat", type=br.boat_address, default=br.BOAT)
    try:
        history, problem = br.read("/history", parser.parse_args().boat)
    except br.Unreachable as exc:
        print("No trip log: %s" % exc)
        return 1
    points, left_out = usable(history.get("points"), time.time())
    if not points:
        print("No trip log: %s" % (problem or "the history holds no usable points"))
        return 1
    for trip in find_trips(points):
        print("%s to %s  %s" % (when(trip["started"]), when(trip["ended"]), words(trip)))
    print("Record runs from %s to %s. %d points, %d left out."
          % (when(points[0]["at"]), when(points[-1]["at"]), len(points), left_out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
