# The NjordLINK app, and recipes to go with it

<p align="center"><img src="pictures/njordlink-plus.jpg" width="320" alt="A NjordLINK+, a small grey box with a power lead entry, an NMEA 2000 plug, a network socket and four USB sockets"></p>

This is the source for boat owners: the whole app, a pretend box to run it on until you have a real one, and five recipes for your own AI agent. You don't need a boat or a box to start.

A NjordLINK+ is a box that reads a boat's NMEA 2000 network. The app looks at what the box sends and builds its own pages from it.

<p align="center">
<img src="pictures/app-day-boat.png" width="170" alt="The app on a day boat: depth, one engine and where she is">
<img src="pictures/app-yacht.png" width="170" alt="The same app on a yacht: house battery, solar, alerts, engine, depth and wind">
<img src="pictures/app-power.png" width="170" alt="The Power page: house battery at 78 percent, its last 24 hours, and solar">
<img src="pictures/app-anchor.png" width="170" alt="The Where page: the boat inside a 40 metre circle round her anchor">
</p>

It's the same app each time. Kittiwake is a 24 foot day boat. Tern is a 34 foot yacht, shown with her Power and Where pages. Kittiwake's box sends less, so she gets fewer pages. Both are pretend boats that come with the app.

**The app has read one real NjordLINK+**, a demonstration box, through Viam on 24 December 2026. Nothing has been sent to a real one, and no figure has been compared with a boat's own displays. The rest has run on pretend boxes only.

## Do you have a real box yet?

Either way, give this folder to your AI agent and say: **"Read AGENTS.md, then set me up."** It asks you that question first.

- **No.** It asks what's aboard: which figures your displays show, which engine, what your switches work. Then it builds a pretend NjordLINK+ on your computer with the same. The box runs the real software and joins your real Viam account. Only the boat's wires and plugs are made up. When your real box arrives, the same programs move to it.
- **Yes.** It looks at what your box can see, through your Viam account, and tells you what's aboard. It asks what each switch works, and points the same app at your box.

It does every step it can. You answer its questions, type your own passwords, and say yes to Docker's and Viam's terms.

To do it by hand, follow [box/README.md](box/README.md), which has the list of what you can pick.

## Get a copy

Press the green **Code** button, then **Download ZIP**, and unpack it. If you use Git, clone it instead.

The box needs Docker and a Viam account. Everything below needs only Python 3.8 or later. On Windows, type `py` where you see `python3`.

## Look at the app without a box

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
| `box/` | The pretend box, a connector for each thing you can pick, a place for programs of your own, and what joins the app to a box through Viam |
| `iphone/` | The iPhone app: one app that opens whichever boat you sign in to, or a pretend one. [iphone/README.md](iphone/README.md) says how to build it |
| `recipes/` | The five recipes, each with a worked answer and a check |
| `pretend-boat/` | A much simpler stand-in, for the recipes only. It has no Viam in it |
| `starter-screen/` | The page of tiles the recipes add to |
| `TEMPLATE/` | The form for writing a new recipe |
| `pictures/` | The pictures on this page |

## What to know first

- The recipes only read. The app can also ask for a switch to go on or off, once the owner has turned that on. Nothing here steers, starts an engine, or works a windlass, thruster or gas valve.
- What your NjordLINK+ sends may differ from the one real box the app has read. It reads the three forms seen so far. [app/REAL_BOX.md](app/REAL_BOX.md) has the detail.
- The recipes read `pretend-boat/` only. In them, the one place that would change for a box is kept small and marked (`read` in `starter-screen/boat_reader.py`).
- The app's alerts work only while it's open.
- Whether you can get a key to your own box, or add a program to it, is a question for the maker. Ask before you buy a box for this.
- Each recipe's own check has passed on Linux, a Mac and Windows 11. The box has been built on all three: [box/README.md](box/README.md) says how.
- It is no substitute for keeping a lookout, or for the alarms already on your boat.

## Something wrong?

Open an issue here and say what you ran and what it printed. Leave out your boat's position.

## Licence

Everything here is open, except the photo of the NjordLINK+, which is Digital Yacht's own. The code is under Apache 2.0 (`LICENSE`) and the words are under CC BY 4.0 (`LICENSE-WORDS`). You can use it, change it and share it, as long as you keep the notices. `NOTICE` says who made it.
