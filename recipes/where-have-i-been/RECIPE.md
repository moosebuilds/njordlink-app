# Recipe: where have I been?

A trip log made from the boat's stored history.

## The goal

Recipe version: 2026-12-23

The owner gets a list of trips: when each started and ended, how far it went and how long it took. One she is still on says "still under way".

## The walls

- It only reads. Never add code that switches, sends or writes anything to a boat or its network.
- Never put a key, a real position or a person's name in a file in this folder.
- Never show a missing or old reading as if it were live. The rules in `starter-screen/boat_reader.py` stay on.
- Never report a real figure as right until it has been compared with the boat's own display.
- Never draw or count a trip across a silence in the record. The boat may have been anywhere.

## Proven on

Stage: Written, not run on a real box. It has been run against the pretend boat in this folder, on 23 December 2026. Those runs were on Linux with Python 3.12.

| Step | Status | On what and when, or why not |
|---|---|---|
| 1 to 3 | Proven against the pretend boat | 23 December 2026 |
| 4, 5 | Written, not run | no stored history from a real box has been read |

## Ask the owner

**Detect first.** Run `python3 --version` (3.8 or later is needed) and see whether port 8765 is free by starting the pretend boat. Tell the owner what you found.

- How slow is still "under way" for your boat? (1 knot here.)
- How long a stop ends a trip? (10 minutes or more here, so a lock or a fuel berth may split one.)
- What is the shortest trip worth listing? (5 minutes here.)

## The parts

A computer with Python 3.8 or later. Standard library only: nothing to install. For a real box: a NjordLINK+ and a key to it from the maker.

## The facts

| Fact | Where it comes from |
|---|---|
| 1.0 kn, under way | a choice, above the pretend boat's swing at anchor |
| 10 minutes or more, a stop that ends a trip | a choice |
| a gap longer than 3 of the record's usual ones, a silence that ends a trip | a choice; the usual gap is found from the record, 1 minute for the pretend boat |
| 5 minutes, the shortest trip | a choice, so one bad speed is not a trip |
| over 10 minutes since the last point, when the tile counts the record as old | a choice |
| 2 % and 30 seconds, the room the check allows | a choice; the pretend boat's 9.0 and 5.0 nm trips read the same |
| the shape of history stored in the cloud | UNMEASURED |
| 30 s, when a reading counts as old | a choice, in `starter-screen/boat_reader.py` |
| the message shape | made up for these recipes; the real one is UNMEASURED |

## The steps

### Against the pretend boat

1. **Start the pretend boat.** In `my-boat`, the owner's copy of this whole folder, run `python3 pretend-boat/pretend_boat.py` and leave it running.
   Check: it prints `Pretend boat Sea Breeze: http://127.0.0.1:8765/readings  events: none`.
2. **Print the log.** Run `python3 recipes/where-have-i-been/answer/trip_log.py`.
   Check: two trips, 9.0 and 5.0 nautical miles, then a line saying how many points were read and `0 left out`.
3. **Check it.** Run `python3 recipes/where-have-i-been/checks/check.py`. The first trip has a three minute stop in it, which must not split it. The check also takes nine minutes out of the record, which must split it, and cuts the record off half way out, which must read "still under way".
   Check: a line starting `PASS: found the boat's 2 trips`.

### With a real box

4. **Point it at the box.** Follow "Moving to a real box" in `AGENTS.md`. What the box sends is UNMEASURED, so save a real reply through `starter-screen/hide_position.py`, which takes the position out, and show the owner before changing anything.
   Check: each name in `pretend-boat/MESSAGE_SHAPE.md` that this recipe uses is matched to something the box sent, with its unit and its time, or reported as missing. For this recipe the reply to match is `/history`.
5. **Human step: Compare with a trip the owner remembers.** Ask for the day, the time they left and the distance on their own plotter.
   Check: the log's line beside the owner's words. Without one, UNCONFIRMED.

## The gotchas

- **One trip shows as two.** There was a stop of 10 minutes or more, or a silence. The log names each silence.
- **A distance looks far too long.** One bad position adds a jump out and back. This recipe does not remove them.
- **The last line says points were left out.** They were unreadable, or stamped in the future because the clock on the computer is behind the clock on the box. Set both from the internet; do not loosen the rule.
- **UNCONFIRMED: nothing answered.** The pretend boat is not running, or is on another port. Start it, or add `--boat http://127.0.0.1:<port>`.

## The worked answer

`answer/trip_log.py` prints the log and gives one tile, Last trip: run `python3 starter-screen/screen.py --add recipes/where-have-i-been/answer/trip_log.py` and open http://127.0.0.1:8766/. `checks/check.py` compares the trips found with those the pretend boat says it made.

## Before you hand back

Give the owner: what you built and where it is; each check with its printed line; what you changed from the worked answer; the questions still open; and this sentence, unless it is no longer true: "This has been run against a pretend boat, not yours."

## Remove and update

To remove it, stop the programs and delete the owner's copy of this folder. Nothing was put anywhere else. To update, compare the `Recipe version:` lines, then compare the two folders file by file and carry over the values marked "replace".
