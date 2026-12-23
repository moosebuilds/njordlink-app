#!/usr/bin/env python3
"""Do the alerts agree with the events switched on in the pretend boat?

    python3 recipes/tell-me-when-it-matters/checks/check.py

It also runs the real watch for about fifteen seconds against a pretend boat of its own, sending nothing.
"""

import subprocess
import threading
import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "starter-screen"))
sys.path.insert(0, str(ROOT / "pretend-boat"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "answer"))
import alerts  # noqa: E402
import boat_reader as br  # noqa: E402
import pretend_boat  # noqa: E402

EVENTS = {"low-battery": "House battery alert", "bilge-pump": "Bilge pump alert",
          "dragging-anchor": "Anchor alert"}
LOOK_ROOM_S = 10  # how late a look may be before the watch counts as stopped


def check(boat):
    reply, problem = br.read("/readings", boat)
    now = time.time()
    seen = alerts.look(reply, now)
    try:
        alerts.saved_anchor()
    except alerts.NoAnchor as exc:
        if not problem:
            return "UNCONFIRMED", str(exc)
    unknown = ["%s: %s" % (title, br.tile_fault(reply, now, names, {"state": "no data"}))
               for title, names, _, _, _ in alerts.RULES if seen[title][0] is None]
    if unknown:
        return "FAIL", "; ".join(([problem] if problem else []) + unknown)
    pretend = reply.get("pretend")
    events = pretend.get("events") if isinstance(pretend, dict) else None
    if not isinstance(events, list) or not all(e in list(EVENTS) for e in events):
        return "UNCONFIRMED", "this boat does not say which events are on, so there is nothing to compare"
    missing = [title for title in EVENTS.values() if title not in seen]
    if missing:
        return "FAIL", "alerts.py has no rule called: %s" % ", ".join(missing)
    want = {EVENTS[e] for e in events}
    got = {title for title, (state, _) in seen.items() if state}
    if got != want:
        return "FAIL", "alerts on: %s; the boat's events: %s" % (sorted(got) or "none", events or "none")
    # The same rules, given nothing more to read, must say the boat has gone quiet, once.
    watch = alerts.Watch(now)
    watch.step(reply, now)
    later = now + alerts.SETTINGS["quiet_after_s"] + 1
    quiet = watch.step({}, later) + watch.step({}, later + 1)
    if len(quiet) != 1:
        return "FAIL", "expected one message for going quiet, got %d" % len(quiet)
    fault = watch_fault()
    if fault:
        return "FAIL", fault
    return "PASS", ("alerts agree with the boat's events (%s), a quiet boat is reported, "
                    "and the watch said each event once when it started and once when it was over") % (
                        ", ".join(events) or "none on")


def watch_fault():
    """Runs the real watch against a second pretend boat, at the saved anchor, and switches each event on and off."""
    pretend_boat.ANCHOR = alerts.saved_anchor()
    rules = {rule[0]: rule for rule in alerts.RULES}
    mine = [(event, rules[title]) for event, title in EVENTS.items()]
    events, looked = set(), threading.Semaphore(0)

    class Handler(pretend_boat.make_handler(1, events, int(time.time()))):
        def do_GET(self):
            super().do_GET()
            looked.release()

    boat = pretend_boat.Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=boat.serve_forever, args=(0.05,), daemon=True).start()
    watch = subprocess.Popen([sys.executable, alerts.__file__, "--print-only", "--boat",
                              "http://127.0.0.1:%d" % boat.server_address[1]],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8")
    try:
        # All off, then each on and off in turn, then off a while longer to catch a message said again.
        # Two looks after each switch, because one may already be under way.
        for on in [None] + [e for event, _ in mine for e in (event, None)] + [None]:
            events.clear()
            events.update([on] if on else [])
            for _ in range(2):
                if not looked.acquire(timeout=alerts.SETTINGS["look_every_s"] + LOOK_ROOM_S):
                    return "the watch is not looking at the boat"
    finally:
        watch.terminate()
        said = watch.communicate()[0].splitlines()
        boat.shutdown()
        boat.server_close()
    for title, _, _, starts, ends in alerts.RULES:
        for words in (starts, ends):
            times = sum(words + ": " in line for line in said)
            if times != 1:
                return "%s: the watch said \"%s\" %d times, not once" % (title, words, times)
    in_turn = [words + ": " for _, rule in mine for words in rule[3:]]
    if len(said) != 1 + len(in_turn):  # the first line is "Watching"
        return "the watch said something more than the start and end of each event"
    if not all(words in line for words, line in zip(in_turn, said[1:])):
        return "the watch's messages did not come as each event started and then ended"
    return None


if __name__ == "__main__":
    sys.exit(br.run_check(check))
