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

TIME_ROOM_S = 30
DISTANCE_ROOM = 0.02


def length(trip):
    minutes = round((trip["ended"] - trip["started"]) / 60)
    return "%.1f nm in %d h %02d min" % (trip["miles"], minutes // 60, minutes % 60)


def check(boat):
    history, problem = br.read("/history", boat)
    now = time.time()
    points, left_out = trip_log.usable(history.get("points"), now)
    if not points:
        return "FAIL", "history: no data (%s)" % (problem or "no usable points")
    if trip_log.out_of_order(history.get("points"), now):
        return "FAIL", "history: the points are out of order"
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
        if mine["ended"] is None or mine["cut"]:
            return "FAIL", "the trip of %s has no stop in the log, and the boat had stopped" % (
                trip_log.when(real["started"]))
        # The log's own words stay out of this: an owner's log may say where a trip began.
        off = [part for part, room in (("started", TIME_ROOM_S), ("ended", TIME_ROOM_S),
                                       ("miles", DISTANCE_ROOM * real["miles"])) if abs(mine[part] - real[part]) > room]
        if off:
            return "FAIL", "the trip of %s is wrong in: %s; the boat went %s" % (
                trip_log.when(real["started"]), ", ".join(off), length(real))
    # The same record with nine minutes missing from the first trip, then cut off half an hour into it.
    begin = want[0]["started"]
    holed = trip_log.find_trips([p for p in points if not begin + 1200 <= p["at"] < begin + 1740])
    if len(holed) != len(want) + 1:
        return "FAIL", "nine minutes missing from the record did not end the trip"
    short = trip_log.find_trips([p for p in points if p["at"] <= begin + 1800])
    if not short or short[-1]["ended"] is not None:
        return "FAIL", "a trip still under way was not shown as one"
    return "PASS", "found the boat's %d trips: %s" % (len(got), "; ".join(map(length, got)))


if __name__ == "__main__":
    sys.exit(br.run_check(check))
