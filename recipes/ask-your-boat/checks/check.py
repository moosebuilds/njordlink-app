#!/usr/bin/env python3
"""Does the fact sheet say what the boat sent?  python3 recipes/ask-your-boat/checks/check.py"""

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


def check(boat):
    reply, problem = br.read("/readings", boat)
    said = dict(line.split(": ", 1) for line in ask_boat.sheet(reply, time.time(), with_position=True))
    wrong = ["%s is on the sheet without being asked for" % line.split(":")[0]
             for line in ask_boat.sheet(reply, time.time(), ["position"]) if "left out" not in line]
    for name in NEEDED:
        words = said.get(name, "not on the sheet")
        if words in ("no data", "not on the sheet") or ", OLD, " in words:
            wrong.append("%s: %s" % (name, words))
            continue
        figure, sent = words.split(",")[0].split(" ")[0], reply["readings"][name]["value"]
        same = figure == ("on" if sent else "off") if type(sent) is bool else abs(float(figure) - sent) < 0.00001
        if not same:
            wrong.append("%s: the sheet says %s, the boat sent %s" % (name, words, sent))
    if wrong:
        return "FAIL", "; ".join(([problem] if problem else []) + wrong)
    return "PASS", "%d lines on the sheet match what the boat sent" % len(NEEDED)


if __name__ == "__main__":
    sys.exit(br.run_check(check))
