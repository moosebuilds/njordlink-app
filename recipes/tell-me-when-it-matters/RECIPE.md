# Recipe: tell me when it matters

A program that says so once when the house battery is low, the bilge pump runs, the anchor drags or the boat goes quiet.

## The goal

Recipe version: 2026-12-22

The owner hears about a problem once when it starts and once when it is over, and is told when the boat stops talking.

## The walls

- It only reads. Never add code that switches, sends or writes anything to a boat or its network.
- Never put a key, a real position or a person's name in a file in this folder.
- Never show a missing or old reading as if it were live. The rules in `starter-screen/boat_reader.py` stay on.
- Never report a real figure as right until it has been compared with the boat's own display.
- Never call this a safety alarm, or let it replace one.
- Never send a message anywhere until the owner has named the place and seen one test message.

## Proven on

Stage: Written, not run on a real box. It has been run against the pretend boat in this folder, on 22 December 2026. Those runs were on Linux with Python 3.12.

| Step | Status | On what and when, or why not |
|---|---|---|
| 1 to 4 | Proven against the pretend boat | 22 December 2026 |
| 5 to 7 | Written, not run | no message service or real box has been used |

## Ask the owner

**Detect first.** Run `python3 --version` (3.8 or later is needed) and see whether port 8765 is free by starting the pretend boat. Tell the owner what you found.

- At what voltage is your house battery low? (12.0 V is this recipe's choice for a 12 V lead battery. A 24 V or lithium battery needs its maker's figure.)
- How big is your anchor circle?
- Does the bilge pump run often? Do you want to hear every time?
- Where should a message go?

## The parts

A computer with Python 3.8 or later. Standard library only: nothing to install. For a real box: a NjordLINK+ and a key to it from the maker.

## The facts

| Fact | Where it comes from |
|---|---|
| 12.0 V low, 12.4 V recovered | a choice for a 12 V lead battery; ask the owner |
| 40 m anchor circle | a choice that fits the pretend boat |
| 60 s before "gone quiet" | a choice, twice the 30 s rule |
| looks every 5 s | a choice |
| 30 s, when a reading counts as old | a choice, in `starter-screen/boat_reader.py` |
| the message shape | made up for these recipes; the real one is UNMEASURED |

## The steps

### Against the pretend boat

1. **Start the pretend boat.** In the owner's copy of this whole folder, run `python3 pretend-boat/pretend_boat.py` and leave it running.
   Check: it prints `Pretend boat Alder: http://127.0.0.1:8765/readings  events: none`.
2. **Run the watch.** Run `python3 recipes/tell-me-when-it-matters/answer/alerts.py` in its own terminal.
   Check: it prints `Watching http://127.0.0.1:8765` and nothing more while no event is on.
3. **Switch each event on.** Stop the pretend boat and start it with `--event low-battery`, then `--event bilge-pump`, then `--event dragging-anchor`. Each time, look at the watch and run `python3 recipes/tell-me-when-it-matters/checks/check.py`.
   Check: the watch prints one message for the event and one when the event before it is over, and the check prints a line starting `PASS: alerts agree with the boat's events` that names it. Run it with no event too: it must say `none on`.
4. **Let the boat go quiet.** Stop the pretend boat and wait 70 seconds.
   Check: the watch prints `The boat has gone quiet: nothing fresh for over 60 s` once. Start the boat again and it prints `The boat is talking again`.

### With a real box

5. **Put in the owner's values.** Change `SETTINGS` in `answer/alerts.py`, all but the anchor. A real position never goes in a file here: start the watch with `--anchor=LAT,LON` instead. The check will then disagree with the pretend boat wherever the owner's values differ from its; say so rather than changing them back.
   Check: read the values back to the owner.
6. **Send the messages somewhere.** Change `deliver` in `answer/alerts.py` to use the service the owner named.
   Check: one test message, seen by the owner.
7. **Point it at the box.** Follow "Moving to a real box" in `AGENTS.md`. What the box sends is UNMEASURED, so save a real reply and show the owner before changing anything.
   Check: each name in `pretend-boat/MESSAGE_SHAPE.md` that this recipe uses is matched to something the box sent, with its unit and its time, or reported as missing.

## The gotchas

- **A message keeps coming and going.** The figure sits on the limit. Move `house_recovered_v` further from `house_low_v`.
- **No messages at all.** The watch can only speak while its own computer is on and running it. Nothing tells you if that computer stops.
- **Every tile says "stamped in the future".** The clock on the computer is behind the clock on the box. Set both from the internet; do not loosen the rule.
- **UNCONFIRMED: nothing answered.** The pretend boat is not running, or is on another port. Start it, or add `--boat http://127.0.0.1:<port>`.

## The worked answer

`answer/alerts.py` holds the settings, the rules and the watch, and three tiles: add them to the screen with `--add recipes/tell-me-when-it-matters/answer/alerts.py`. `checks/check.py` compares the alerts with the events the pretend boat says are on.

## Before you hand back

Give the owner: what you built and where it is; each check with its printed line; what you changed from the worked answer; the questions still open; and this sentence, unless it is no longer true: "This has been run against a pretend boat, not yours."

## Remove and update

To remove it, stop the programs and delete the owner's copy of this folder. Nothing was put anywhere else. To update, compare the `Recipe version:` lines, then compare the two folders file by file and carry over the values marked "replace".
