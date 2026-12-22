# Your boat on any screen

Batteries, tanks, depth, wind and engines on one page, laid out to fit a phone. A figure that is missing or old says so.

Stage: Written, not run on a real box. It has been run against the pretend boat in this folder, on 22 December 2026.

What it does not do: [LIMITS.md](LIMITS.md).

## See it work

From the top folder, with the pretend boat running (`python3 pretend-boat/pretend_boat.py`):

```
python3 starter-screen/screen.py --add recipes/boat-on-any-screen/answer/tiles.py
```

Then open http://127.0.0.1:8766/.

## What it needs from you

Tell your agent what is on your boat's network and what you want to see first.

A real box, a key to it from its maker, and time aboard to compare with your own displays. Not needed for the pretend boat.

## What your agent will tell you

Its check prints one line. PASS means it agrees with the boat. FAIL names what is wrong. UNCONFIRMED means there was nothing to compare with, which is an honest answer and not a pass.

Say this to your agent: "Read AGENTS.md, then build the recipe in recipes/boat-on-any-screen for me against the pretend boat, and ask me what you need to know first."
