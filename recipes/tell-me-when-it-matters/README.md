# Tell me when it matters

A message when the house battery is low, the bilge pump runs, the anchor drags or the boat goes quiet. You hear once when it starts and once when it is over.

Stage: Written, not run on a real box. It has been run against the pretend boat in this folder, on 23 December 2026.

What it does not do: [LIMITS.md](LIMITS.md).

## See it work

From the top folder, with the pretend boat running (`python3 pretend-boat/pretend_boat.py`):

```
python3 recipes/tell-me-when-it-matters/answer/alerts.py --anchor=10.0,-40.0
```

That is the pretend boat's anchor. It is saved in your home folder, so you give it once. Stop the pretend boat and start it with `--event low-battery` to see a message.

## What it needs from you

Tell your agent when your battery counts as low, how big your anchor circle is and where messages should go. Out of the box they are only printed.

A real box, a key to it from its maker, and time aboard to compare with your own displays. Not needed for the pretend boat.

## What your agent will tell you

Its check prints one line. PASS means it agrees with the boat. FAIL names what is wrong. UNCONFIRMED means there was nothing to compare with, which is an honest answer and not a pass.

Say this to your agent: "Read AGENTS.md, then build the recipe in recipes/tell-me-when-it-matters for me against the pretend boat, and ask me what you need to know first."
