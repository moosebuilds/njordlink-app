#!/usr/bin/env python3
"""A fact sheet from the live boat, for the owner's own AI to answer from.

    python3 recipes/ask-your-boat/answer/ask_boat.py
    python3 recipes/ask-your-boat/answer/ask_boat.py battery tank

It prints readings and nothing else: no text from the boat is passed on to the AI.
The position is left out unless you add --with-position, because the AI's maker sees the sheet.
"""

import argparse
import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "starter-screen"))
import boat_reader as br  # noqa: E402

RULES = """Rules for answering the owner from this sheet:
- Use only the lines below. If a line says "no data", say the boat did not send it.
- If a line says "OLD", say so and give its age. Never pass it off as the figure now.
- Give the figure and its age. Do not guess what is not here.
- If a line says "left out", say the owner keeps that private. Do not work it out another way.
- This sheet only reads. Nothing on the boat can be switched from it."""

WHOLE = "- A reading with no line here was not sent by the boat. Say so."
PART = "- These are only the lines you asked for. For anything else, run this again with no words after it."


def line(reply, name, now):
    found = br.reading(reply, name, now)
    if found.state == "no data":
        return "%s: no data" % name
    if br.UNITS[name] == "on/off":
        value = "on" if found.value else "off"
    else:
        value = "%s %s" % (round(found.value, 5), br.UNITS[name])
    return "%s: %s, %s%s" % (name, value, "OLD, " if found.state == "old" else "", br.age_words(found.age))


def sheet(reply, now, words=(), with_position=False):
    names = [n for n in br.UNITS if not words or any(w.lower() in n for w in words)]
    return [line(reply, name, now) if with_position or not name.startswith("position.")
            else "%s: left out, private" % name for name in names]


def main():
    parser = argparse.ArgumentParser(description="A fact sheet from the boat, for an AI to answer from.")
    parser.add_argument("words", nargs="*", help="only readings with one of these words in the name")
    parser.add_argument("--with-position", action="store_true", help="put the boat's position on the sheet")
    parser.add_argument("--boat", type=br.boat_address, default=br.BOAT)
    args = parser.parse_args()
    print("%s\n%s\n" % (RULES, PART if args.words else WHOLE))
    try:
        reply, problem = br.read("/readings", args.boat)
    except br.Unreachable:
        print("The boat is not answering. There are no figures to give.")
        return 1
    if problem:
        print("Problem: %s." % problem)
    lines = sheet(reply, time.time(), args.words, args.with_position)
    print("\n".join(lines) if lines else "No reading has that in its name. Names: " + ", ".join(br.UNITS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
