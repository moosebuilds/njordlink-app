#!/usr/bin/env python3
"""Does the trip log find the trips the pretend boat really made?

    python3 recipes/where-have-i-been/checks/check.py
"""

import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "starter-screen"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "answer"))
import boat_reader as br  # noqa: E402
import trip_log  # noqa: E402

TIME_ROOM_S = 120
DISTANCE_ROOM = 0.05


def check(boat):
    history, problem = br.read("/history", boat)
    now = time.time()
    points, left_out = trip_log.usable(history.get("points"), now)
    if not points:
        return "FAIL", "history: no data (%s)" % (problem or "no usable points")
    if left_out:
        return "FAIL", "history: %d points could not be read" % left_out
    if now - points[-1]["at"] > trip_log.RECORD_OLD_S:
        return "FAIL", "history: the record stops at %s" % trip_log.when(points[-1]["at"])
    pretend = history.get("pretend")
    want = pretend.get("trips") if isinstance(pretend, dict) else None
    if not isinstance(want, list) or not want or not all(
            isinstance(t, dict) and all(br.is_number(t.get(k)) for k in ("started", "ended", "miles")) for t in want):
        return "UNCONFIRMED", "this boat does not say what trips it made, so there is nothing to compare"
    got = trip_log.find_trips(points)
    if len(got) != len(want):
        return "FAIL", "found %d trips, the boat made %d" % (len(got), len(want))
    for mine, real in zip(got, want):
        if (abs(mine["started"] - real["started"]) > TIME_ROOM_S or abs(mine["ended"] - real["ended"]) > TIME_ROOM_S
                or abs(mine["miles"] - real["miles"]) > DISTANCE_ROOM * real["miles"]):
            return "FAIL", "the trip of %s reads %s, the boat went %.1f nm" % (
                trip_log.when(real["started"]), trip_log.words(mine), real["miles"])
    return "PASS", "found the boat's %d trips: %s" % (len(got), "; ".join(map(trip_log.words, got)))


if __name__ == "__main__":
    sys.exit(br.run_check(check))
