# Recipe: your boat on any screen

One page of tiles showing batteries, tanks, depth, wind and engines, readable on a phone.

## The goal

Recipe version: 2026-12-23

The owner opens a page and sees their boat. A figure that is missing or old says so.

## The walls

- It only reads. Never add code that switches, sends or writes anything to a boat or its network.
- Never put a key, a real position or a person's name in a file in this folder.
- Never show a missing or old reading as if it were live. The rules in `starter-screen/boat_reader.py` stay on.
- Never report a real figure as right until it has been compared with the boat's own display.
- Never open the page to the internet to reach it from a phone. Recipe 5 is the way.

## Proven on

Stage: Written, not run on a real box. It has been run against the pretend boat in this folder, on 23 December 2026. Those runs were on Linux with Python 3.12. An agent given only this folder built it on 22 December 2026, on Linux with Python 3.15.

| Step | Status | On what and when, or why not |
|---|---|---|
| 1 to 4 | Proven against the pretend boat | 23 December 2026 |
| 5, 6 | Written, not run | no real box has been read |

## Ask the owner

**Detect first.** Run `python3 --version` (3.8 or later is needed) and see whether port 8765 is free by starting the pretend boat. Tell the owner what you found.

- Which of these does the boat have on its network: house battery, start battery, fuel, water and waste tanks, depth, wind, one engine or two?
- What do you want to see first?

## The parts

A computer with Python 3.8 or later. Standard library only: nothing to install. For a real box: a NjordLINK+ and a key to it from the maker.

## The facts

| Fact | Where it comes from |
|---|---|
| 8765 and 8766, the two ports | a choice; change with `--port` |
| 1 decimal place for volts and metres | a choice |
| 30 s, when a reading counts as old | a choice, in `starter-screen/boat_reader.py` |
| the message shape | made up for these recipes; the real one is UNMEASURED |

## The steps

### Against the pretend boat

1. **Start the pretend boat.** In `my-boat`, the owner's copy of this whole folder, run `python3 pretend-boat/pretend_boat.py` and leave it running.
   Check: it prints `Pretend boat Sea Breeze: http://127.0.0.1:8765/readings  events: none`.
2. **Open the starter screen.** Run `python3 starter-screen/screen.py` and open http://127.0.0.1:8766/ on the same computer.
   Check: the page says `Live` and shows two tiles, Position and Speed.
3. **Add the tiles.** Stop the screen. In `answer/tiles.py`, delete the lines for what the owner's boat has not got, and put the rest in the order they asked for. To put a tile above Position and Speed, name the tiles in `ORDER` in `starter-screen/screen.py`. Run `python3 starter-screen/screen.py --add recipes/boat-on-any-screen/answer/tiles.py`.
   Check: the page shows the new tiles after the first two, or in the order you named.
4. **Check the numbers.** Take the same things out of `SHOWS` in `checks/check.py`, then run `python3 recipes/boat-on-any-screen/checks/check.py`.
   Check: with every tile kept it prints `PASS: 9 tiles show what the boat sent`; with fewer, the number is the number kept.

### With a real box

5. **Point it at the box.** Follow "Moving to a real box" in `AGENTS.md`. What the box sends is UNMEASURED, so save a real reply through `starter-screen/hide_position.py`, which takes the position out, and show the owner before changing anything.
   Check: each name in `pretend-boat/MESSAGE_SHAPE.md` that this recipe uses is matched to something the box sent, with its unit and its time, or reported as missing.
6. **Human step: Compare with the boat.** The owner reads each tile beside the boat's own display.
   Check: each pair of figures, written down. Without the owner aboard, UNCONFIRMED.

## The gotchas

- **A tile says "no data" and the rest are fine.** That reading is missing, or came in another unit. Look at `/readings` in a browser beside `MESSAGE_SHAPE.md`.
- **Every tile says "stamped in the future".** The clock on the computer is behind the clock on the box. Set both from the internet; do not loosen the rule.
- **UNCONFIRMED: nothing answered.** The pretend boat is not running, or is on another port. Start it, or add `--boat http://127.0.0.1:<port>`.

## The worked answer

`answer/tiles.py` holds the tiles. `checks/check.py` compares each with what the boat sent. The page is `starter-screen/index.html`, served by `starter-screen/screen.py`.

## Before you hand back

Give the owner: what you built and where it is; each check with its printed line; what you changed from the worked answer; the questions still open; and this sentence, unless it is no longer true: "This has been run against a pretend boat, not yours."

## Remove and update

To remove it, stop the programs and delete the owner's copy of this folder. Nothing was put anywhere else. To update, compare the `Recipe version:` lines, then compare the two folders file by file and carry over the values marked "replace".
