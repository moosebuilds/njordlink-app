# The NjordLINK app, and recipes to go with it

This is the source for boat owners: the whole app, five recipes for your own AI agent, and a pretend boat to try them on. You don't need a boat, a box or an account to start.

A NjordLINK+ is a box that reads a boat's NMEA 2000 network. The app looks at what the box sends and builds its own pages from it.

**None of this has been run on a real box yet.** It has run on pretend boats only.

## Get a copy

Press the green **Code** button, then **Download ZIP**, and unpack it. If you use Git, clone it instead.

You need a computer with Python 3.8 or later, and nothing else to install. On Windows, type `py` where you see `python3`.

## Try the app

From this folder:

```
python3 -m http.server 8000 --bind 127.0.0.1 --directory app/web
```

Then open http://127.0.0.1:8000/ and tap the chip at the top to change boat. [app/README.md](app/README.md) says what each file does and how to add a panel.

## Try a recipe

Open two terminals in this folder.

```
python3 pretend-boat/pretend_boat.py
```

```
python3 starter-screen/screen.py --add recipes/boat-on-any-screen/answer/tiles.py
```

Then open http://127.0.0.1:8766/ in a browser on the same computer.

| Recipe | What you get |
|---|---|
| [Your boat on any screen](recipes/boat-on-any-screen/README.md) | Batteries, tanks, depth, wind and engines on one page |
| [Tell me when it matters](recipes/tell-me-when-it-matters/README.md) | A message when the house battery is low, the bilge pump runs, the anchor drags or the boat goes quiet |
| [Where have I been?](recipes/where-have-i-been/README.md) | A trip log from the boat's stored history |
| [Ask your boat](recipes/ask-your-boat/README.md) | Your own AI answers questions from live readings |
| [Bring your own app](recipes/bring-your-own-app/README.md) | An app that runs beside the boat, reached through Viam with no VPN |

## Hand it to your agent

Say this: "Read AGENTS.md in this folder, then build the recipe in recipes/boat-on-any-screen for me against the pretend boat."

To change the app instead, say: "Read app/AGENTS.md, then add a panel that shows the water temperature."

## What's in here

| Folder | What it is |
|---|---|
| `app/` | The whole app. It runs as it is, with nothing to build |
| `recipes/` | The five recipes, each with a worked answer and a check |
| `pretend-boat/` | A program that behaves like a boat |
| `starter-screen/` | The page of tiles the recipes add to |
| `TEMPLATE/` | The form for writing a new recipe |

## What to know first

- Everything here only reads. Nothing switches, starts or sends anything on a boat.
- The app can read a box's messages, but that part was written from messages saved in 2025 and 2026, and isn't joined up to the app yet. [app/REAL_BOX.md](app/REAL_BOX.md) has the detail.
- What a NjordLINK+ bought today sends is **UNMEASURED**: nobody has recorded one for this project. In the recipes, the one place that would change is kept small and marked (`read` in `starter-screen/boat_reader.py`).
- The app's alerts work only while it's open.
- Whether you can get a key to your own box, or add a program to it, is a question for the maker. Ask before you buy a box for this.
- Run on Linux with Python 3.12. Mac and Windows have not been tried.
- It is no substitute for keeping a lookout, or for the alarms already on your boat.

## Something wrong?

Open an issue here and say what you ran and what it printed. Leave out your boat's position.

## Licence

Everything here is open. The code is under Apache 2.0 (`LICENSE`) and the words are under CC BY 4.0 (`LICENSE-WORDS`). You can use it, change it and share it, as long as you keep the notices. `NOTICE` says who made it.
