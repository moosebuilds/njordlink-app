#!/usr/bin/env python3
"""Do the alerts agree with the events switched on in the pretend boat?

    python3 recipes/tell-me-when-it-matters/checks/check.py
"""

import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "starter-screen"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "answer"))
import alerts  # noqa: E402
import boat_reader as br  # noqa: E402

EVENTS = {"low-battery": "House battery alert", "bilge-pump": "Bilge pump alert",
          "dragging-anchor": "Anchor alert"}


def check(boat):
    reply, problem = br.read("/readings", boat)
    now = time.time()
    seen = alerts.look(reply, now)
    unknown = ["%s: %s" % (title, words) for title, (state, words) in seen.items() if state is None]
    if unknown:
        return "FAIL", "; ".join(([problem] if problem else []) + unknown)
    pretend = reply.get("pretend")
    events = pretend.get("events") if isinstance(pretend, dict) else None
    if not isinstance(events, list) or not all(e in list(EVENTS) for e in events):
        return "UNCONFIRMED", "this boat does not say which events are on, so there is nothing to compare"
    want = {EVENTS[e] for e in events}
    got = {title for title, (state, _) in seen.items() if state}
    if got != want:
        return "FAIL", "alerts on: %s; the boat's events: %s" % (sorted(got) or "none", events or "none")
    # The same watch, given nothing more to read, must say the boat has gone quiet, once.
    watch = alerts.Watch(now)
    first = watch.step(reply, now)
    later = now + alerts.SETTINGS["quiet_after_s"] + 1
    quiet = watch.step({}, later) + watch.step({}, later + 1)
    if len(first) != len(want) or len(quiet) != 1:
        return "FAIL", "expected one message for each alert and one for going quiet, got %s" % (first + quiet)
    return "PASS", "alerts agree with the boat's events (%s), and a quiet boat is reported" % (
        ", ".join(events) or "none on")


if __name__ == "__main__":
    sys.exit(br.run_check(check))
