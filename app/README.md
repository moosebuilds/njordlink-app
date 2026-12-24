# The NjordLINK app

An app for your boat. It looks at what's on her network, builds its own pages from what it finds, and shows it on a phone, a folding phone or a computer. It reads, and on a boat that takes orders it can switch lights, pumps and the like. On a real boat that's off until you turn it on. It never steers, starts an engine, or works a windlass, thruster or gas valve.

It comes with three pretend boats, so you can try it without a boat. Every figure on them is invented.

## Run it

You need Python 3, and nothing to install. From this folder:

```
python3 -m http.server 8000 --bind 127.0.0.1 --directory web
```

Then open <http://127.0.0.1:8000/>. Opening `index.html` from the folder won't work, because browsers don't load an app's files that way.

Tap the chip at the top to change boat, or go straight to one: `?boat=kittiwake`, `?boat=tern` or `?boat=sea-breeze`.

To read a boat that answers over HTTP, such as the recipes' pretend boat, run this from the folder above:

```
python3 pretend-boat/pretend_boat.py
```

Then open <http://127.0.0.1:8000/?source=http://127.0.0.1:8765>. The boat's program has to send `Access-Control-Allow-Origin`, as that one does, or the browser won't let this page read it.

To read a box through Viam, real or pretend, follow [the box guide](../box/README.md) in the folder above. It adds Viam's library and one small file to this page. The app itself doesn't change.

## What it does

- Panels find themselves. One appears when the readings it needs first arrive. A reading that never arrives leaves no gap.
- A reading that stops goes grey and shows its age. It's never shown as live, and it never clears an alert.
- Settings shows what was found. Hide things, rename them, change the units and the alerts.
- What's on has a control for each switch you may press. After a press it says "Asking her", and turns only when the boat says it did. It never asks twice by itself.
- On a real boat, "Let this app switch things" in Settings starts off. A switch that comes as a number can't be pressed until you name it, and each asks you first unless you say otherwise.
- AnchorSafe draws a circle round the anchor and warns when she leaves it.
- Tap any figure for its last 24 hours or 7 days.
- Ask My Boat answers a few questions with plain code. No AI is called.
- Add my own panel gives you a message for any chat assistant, and runs what it writes in a locked frame.

This page looks only while it's open. It can't warn you once it's closed.

Everything you set is kept in your own browser and goes nowhere else.

## What each file does

All in `web/`:

| File | Its one job |
|---|---|
| `index.html`, `app.css`, `manifest.webmanifest`, `icons/` | The page, the look, and what a phone needs to put it on its home screen |
| `app.js` | Starts here. Picks a source, keeps the readings, draws the page |
| `readings.js` | Every reading's name, unit and label, and when it counts as old |
| `kit.js` | The kit a boat may have, and which readings mean it's there |
| `panels.js` | The list of panels, and which to show |
| `glance.js` | The tiles on the front page, each opening the page it speaks for |
| `menu-side.js` | Which side the menu goes on: the foot of a tall phone, the right-hand side of a folding phone, or the iPhone app's own menu |
| `panels/` | One file for each panel |
| `figure.js`, `chart.js`, `draw.js` | A figure, a chart, and the small tools they're drawn with |
| `switching.js` | What may be switched, what's been asked, and what the boat said back |
| `settings.js`, `settings-screen.js` | What the owner chose, and the screen to choose it on |
| `alerts.js` | Which alerts are up. It touches nothing on the page, so it can run on a box too |
| `ask.js`, `ask-screen.js` | The questions and their answers, and the screen for them |
| `first-run.js`, `more.js` | The first look at a new boat, and the More page |
| `sources/` | Where readings come from: the pretend boats, a boat over HTTP, or a box through Viam |
| `own/` | Panels the owner adds: the message, the locked frame, and the shelf they sit on |
| `demo.json` | What a show page needs to know. See below |

`examples/` holds two panels written by chat assistants, `claude.html` and `gpt.html`. We changed the names of the readings in them to the ones this app uses, and nothing else. Paste either into "Add my own panel".

## Add a panel file

1. Write `web/panels/yours.js`. This one is complete:

   ```js
   // The water temperature, on its own.
   import { figures } from "../figure.js";

   export default {
     id: "sea",
     tab: "boat",
     size: 2,
     needs: [["water.temperature"]],
     likes: [],
     title: () => "The sea",
     draw: (app) => figures(app, [["water.temperature", { label: "Water", big: true }]]),
   };
   ```

2. In `web/panels.js`, import it and put it in `PANELS` where you'd like it to come.

The comment at the top of `panels.js` says what each part means. If your panel needs a reading that isn't in `readings.js`, add it there and to `kit.js`.

## Add a source

A source is an object with an `id`, a `name`, and three functions: `start(onReadings)`, `stop()` and `history(name, hours)`. `sources/http.js` is a short one to copy. Choose it in `app.js`.

One that can switch things also has `ask(name, on)`. It asks the boat once and returns a promise, which fails if the boat wasn't reached. The answer that counts is the next reading. Without `ask`, switches show as words.

A reading is `name: {value, unit, at}`, where `at` is when it was measured, in seconds since 1970. `heading` and `course` may also carry `reference: "True"` or `"Magnetic"`; any other value is ignored while the reading is kept. A reading with the wrong unit, or a time in the future, is dropped.

A switch is `switch.<id>`, `true` or `false`, with the unit `on/off`. It may carry a `label`, which is what the app calls it.

## Change the look

The colours are at the top of `web/app.css`. The icons are pictures in `web/icons/`.

## Panels you paste in

A pasted panel runs in a frame with no address of its own. It can't see the page, your settings or your network, and it can't load or send anything. It's given readings and history, and nothing that writes. It isn't told where she is unless you turn that on.

Two limits. A panel that never stops working can freeze the page in Safari, because Safari runs both together. If that happens while it's starting, close the page and open it again, and the panel stays stopped. And a pasted panel is only as right as the assistant that wrote it, so check its figures against the app's own.

## Putting it on a website

Copy `web/`. It needs no server code. If your site sends a content policy, name the site's own address and `blob:`, because pasted panels need both.

`demo.json` lists what our own show page allows. Its `origins` is empty here on purpose, and is filled in when the app is published.

## Licence

The code is under Apache 2.0 (`LICENSE`). The words are under CC BY 4.0 (`LICENSE-WORDS`). `NOTICE` says who made it.
