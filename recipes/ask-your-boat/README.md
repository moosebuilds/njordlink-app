# Ask your boat

Ask your own AI how the boat is and get an answer from live readings, with the age of each one.

Stage: Written, not run on a real box. It has been run against the pretend boat in this folder, on 23 December 2026.

What it does not do: [LIMITS.md](LIMITS.md).

## See it work

From the top folder, with the pretend boat running (`python3 pretend-boat/pretend_boat.py`):

```
python3 recipes/ask-your-boat/answer/ask_boat.py battery
```

That is the sheet your AI answers from.

## What it needs from you

An AI on your computer that can run a command. Your boat's readings go to that AI's maker when you ask. Your position doesn't, unless you say so.

A real box, a key to it from its maker, and time aboard to compare with your own displays. Not needed for the pretend boat.

## What your agent will tell you

Its check prints one line. PASS means it agrees with the boat. FAIL names what is wrong. UNCONFIRMED means there was nothing to compare with, which is an honest answer and not a pass.

Say this to your agent: "Read AGENTS.md, then build the recipe in recipes/ask-your-boat for me against the pretend boat, and ask me what you need to know first."
