#!/usr/bin/env python3
"""Turns the boat's stored history into a list of trips.

    python3 recipes/where-have-i-been/answer/trip_log.py
"""

import argparse
import math
import statistics
import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "starter-screen"))
import boat_reader as br  # noqa: E402

# Replace these with what suits the owner's boat.
UNDER_WAY_KN = 1.0      # at or above this the boat is moving
STOP_ENDS_TRIP_S = 600  # a stop this long, or longer, ends the trip
SILENCE_POINTS = 3      # so does a gap in the record longer than this many usual ones
SHORTEST_TRIP_S = 300
RECORD_OLD_S = 600


def nautical_miles(a, b):
    lat1, lat2 = math.radians(a["latitude"]), math.radians(b["latitude"])
    h = (math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2)
         * math.sin(math.radians(b["longitude"] - a["longitude"]) / 2) ** 2)
    return 2 * 3440.065 * math.asin(math.sqrt(min(1.0, h)))


def is_good(p, now):
    return (isinstance(p, dict) and all(br.is_number(p.get(k)) for k in ("at", "latitude", "longitude", "speed"))
            and 0 < p["at"] <= now and abs(p["latitude"]) <= 90 and abs(p["longitude"]) <= 180)


def usable(points, now):
    """(good points in time order, how many were left out)."""
    if not isinstance(points, list):
        return [], 0
    good = {p["at"]: p for p in points if is_good(p, now)}
    return [good[at] for at in sorted(good)], len(points) - len(good)


def out_of_order(points, now):
    times = [p["at"] for p in points if is_good(p, now)] if isinstance(points, list) else []
    return times != sorted(times)


def silences(points):
    """[(last time before, first time after)] for each silence in points in time order."""
    pairs = [(a["at"], b["at"]) for a, b in zip(points, points[1:])]
    usual = statistics.median_low([b - a for a, b in pairs]) if pairs else 0
    return [(a, b) for a, b in pairs if b - a > SILENCE_POINTS * usual]


def find_trips(points):
    """Trips, oldest first, from points in time order.

    `ended` is None when the boat is still moving at the end of the record. `cut` is True
    when she was still moving as a silence began, so where she stopped is not known.
    """
    after, stretches, trips = {later for _, later in silences(points)}, [], []
    for p in points:
        if not stretches or p["at"] in after:
            stretches.append([])
        stretches[-1].append(p)

    def add(run, stopped, last):
        until = run[-1]["at"]
        if until - run[0]["at"] >= SHORTEST_TRIP_S:
            trips.append({"started": run[0]["at"], "until": until, "ended": until if stopped or not last else None,
                          "cut": not stopped and not last,
                          "miles": sum(nautical_miles(a, b) for a, b in zip(run, run[1:]))})

    for stretch in stretches:
        start = rest = None  # the first moving point, and the first point at rest since she last moved
        for i, p in enumerate(stretch):
            if rest is not None and p["at"] - stretch[rest]["at"] >= STOP_ENDS_TRIP_S:
                add(stretch[start:rest + 1], True, False)
                start = rest = None
            if p["speed"] >= UNDER_WAY_KN:
                start, rest = i if start is None else start, None
            elif start is not None and rest is None:
                rest = i
        if start is not None:
            run = stretch[start:] if rest is None else stretch[start:rest + 1]
            add(run, rest is not None, stretch is stretches[-1])
    return trips


def words(trip):
    minutes = round((trip["until"] - trip["started"]) / 60)
    return "%.1f nm in %d h %02d min" % (trip["miles"], minutes // 60, minutes % 60)


def when(at):
    return time.strftime("%a %d %b %H:%M", time.localtime(at))


def ending(trip):
    if trip["ended"] is None:
        return "still under way"
    return ("still moving when the record broke off " if trip["cut"] else "ended ") + when(trip["ended"])


def tiles(reply, now, boat):
    try:
        history, _ = br.read("/history", boat)
    except br.Unreachable:
        history = {}
    points, _ = usable(history.get("points"), now)
    mixed = out_of_order(history.get("points"), now)
    if not points or mixed:
        return [{"title": "Last trip", "state": "no data", "value": "no data",
                 "note": "the record is out of order" if mixed else ""}]
    trips = find_trips(points)
    old = now - points[-1]["at"] > RECORD_OLD_S
    note = ending(trips[-1]) if trips else ""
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
    if not isinstance(history.get("points"), list):
        print("No trip log: %s" % (problem or "the history has no list of points"))
        return 1
    now = time.time()
    points, left_out = usable(history["points"], now)
    if out_of_order(history["points"], now):
        print("There is no trip to show: the points are out of order. They must come oldest first.")
        return 0
    if not points:
        print("There is no trip to show: the history holds no usable points. %d left out." % left_out)
        return 0
    trips = find_trips(points)
    for trip in trips:
        print("%s  %s, %s" % (when(trip["started"]), words(trip), ending(trip)))
    if not trips:
        print("There is no trip to show.")
    for before, after in silences(points):
        print("Silence from %s to %s: nothing is counted across it." % (when(before), when(after)))
    print("Record runs from %s to %s. %d points, %d left out."
          % (when(points[0]["at"]), when(points[-1]["at"]), len(points), left_out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
