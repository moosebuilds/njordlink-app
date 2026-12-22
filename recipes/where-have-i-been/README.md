# Where have I been?

A trip log: when you left, when you got back, how far and how long.

Stage: Written, not run on a real box. It has been run against the pretend boat in this folder, on 22 December 2026.

What it does not do: [LIMITS.md](LIMITS.md).

## See it work

From the top folder, with the pretend boat running (`python3 pretend-boat/pretend_boat.py`):

```
python3 recipes/where-have-i-been/answer/trip_log.py
```

The pretend boat made two trips in the day before you started it.

## What it needs from you

Tell your agent how slow still counts as under way, and how long a stop ends a trip.

A real box, a key to it from its maker, and time aboard to compare with your own displays. Not needed for the pretend boat.

## What your agent will tell you

Its check prints one line. PASS means it agrees with the boat. FAIL names what is wrong. UNCONFIRMED means there was nothing to compare with, which is an honest answer and not a pass.

Say this to your agent: "Read AGENTS.md, then build the recipe in recipes/where-have-i-been for me against the pretend boat, and ask me what you need to know first."
