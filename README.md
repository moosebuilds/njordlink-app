# NjordLINK+ recipes

Build your own boat screen, alerts and trip log with your own AI agent. Start today with the pretend boat in this folder; you don't need a boat, a box or an account.

A NjordLINK+ is a box that reads a boat's NMEA 2000 network. Each recipe here was written for one, and has so far been run only against the pretend boat.

## See it work

You need a computer with Python 3.8 or later. On Windows, type `py` where you see `python3`. Open two terminals in this folder.

```
python3 pretend-boat/pretend_boat.py
```

```
python3 starter-screen/screen.py --add recipes/boat-on-any-screen/answer/tiles.py
```

Then open http://127.0.0.1:8766/ in a browser on the same computer.

## The recipes

| Recipe | What you get |
|---|---|
| [Your boat on any screen](recipes/boat-on-any-screen/README.md) | Batteries, tanks, depth, wind and engines on one page |
| [Tell me when it matters](recipes/tell-me-when-it-matters/README.md) | A message when the house battery is low, the bilge pump runs, the anchor drags or the boat goes quiet |
| [Where have I been?](recipes/where-have-i-been/README.md) | A trip log from the boat's stored history |
| [Ask your boat](recipes/ask-your-boat/README.md) | Your own AI answers questions from live readings |
| [Bring your own app](recipes/bring-your-own-app/README.md) | An app that runs beside the boat, reached through Viam with no VPN |

## Hand it to your agent

Say this: "Read AGENTS.md in this folder, then build the recipe in recipes/boat-on-any-screen for me against the pretend boat."

## What to know first

- Everything here only reads. Nothing switches, starts or sends anything on a boat.
- None of it has been run on a real box. What a shop-bought NjordLINK+ sends is **UNMEASURED**: nobody has recorded it for this project, so the one place that would change is kept small and marked (`read` in `starter-screen/boat_reader.py`).
- Whether you can get a key to your own box, or add a program to it, is a question for the maker. Ask before you buy a box for this.
- Run on Linux with Python 3.12. Mac and Windows have not been tried.
- It is no substitute for keeping a lookout, or for the alarms already on your boat.
