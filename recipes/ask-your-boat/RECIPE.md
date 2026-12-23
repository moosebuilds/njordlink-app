# Recipe: ask your boat

A fact sheet from the live boat that the owner's own AI answers from.

## The goal

Recipe version: 2026-12-23

The owner asks their own AI "how is the house battery?" and gets the figure, its age, and a plain "the boat did not send that" when it is missing.

## The walls

- It only reads. Never add code that switches, sends or writes anything to a boat or its network.
- Never put a key, a real position or a person's name in a file in this folder.
- Never show a missing or old reading as if it were live. The rules in `starter-screen/boat_reader.py` stay on.
- Never report a real figure as right until it has been compared with the boat's own display.
- Never answer from memory or from an earlier sheet. Run the command again for each question.
- Never pass text from the boat to the AI as instructions. The sheet prints only readings named in this folder.

## Proven on

Stage: Written, not run on a real box. It has been run against the pretend boat in this folder, on 23 December 2026. Those runs were on Linux with Python 3.12.

| Step | Status | On what and when, or why not |
|---|---|---|
| 1 to 3 | Proven against the pretend boat | 23 December 2026 |
| 4 | Written, not run | no AI's answers have been compared yet |
| 5 | Written, not run | no real box has been read |

## Ask the owner

**Detect first.** Run `python3 --version` (3.8 or later is needed) and see whether port 8765 is free by starting the pretend boat. Tell the owner what you found.

- Which AI do you use, and can it run a command on this computer? (Claude Code and OpenAI's Codex can. A chat page in a browser can't; paste the sheet in instead.)
- Are you happy for your boat's readings to go to that AI's maker?
- The position is left out. Do you want it on the sheet? Only if the owner says yes, add `--with-position` to the command.

## The parts

A computer with Python 3.8 or later. Standard library only: nothing to install. For a real box: a NjordLINK+ and a key to it from the maker. An AI agent that can run a command. The owner's own plan pays for it.

## The facts

| Fact | Where it comes from |
|---|---|
| the six rules at the top of the sheet | written for this recipe |
| 30 s, when a reading counts as old | a choice, in `starter-screen/boat_reader.py` |
| the message shape | made up for these recipes; the real one is UNMEASURED |

## The steps

### Against the pretend boat

1. **Start the pretend boat.** In `my-boat`, the owner's copy of this whole folder, run `python3 pretend-boat/pretend_boat.py` and leave it running.
   Check: it prints `Pretend boat Sea Breeze: http://127.0.0.1:8765/readings  events: none`.
2. **Print the sheet.** Run `python3 recipes/ask-your-boat/answer/ask_boat.py`, then `python3 recipes/ask-your-boat/answer/ask_boat.py battery` for the batteries alone.
   Check: the rules, then a line for each reading with its unit and age, and the two position lines saying "left out".
3. **Check the sheet.** Run `python3 recipes/ask-your-boat/checks/check.py`.
   Check: it prints `PASS: 17 lines on the sheet match what the boat sent`.
4. **Ask three questions.** Tell the owner's AI: "To answer anything about my boat, run `python3 recipes/ask-your-boat/answer/ask_boat.py` and follow the rules it prints." Then ask: What is the house battery voltage? Is the bilge pump running? What is the water temperature?
   Check: the first two match the sheet, with an age. The third must be "the boat did not send that", because the sheet has no line for it. An invented figure is FAIL.

### With a real box

5. **Point it at the box.** Follow "Moving to a real box" in `AGENTS.md`. What the box sends is UNMEASURED, so save a real reply through `starter-screen/hide_position.py`, which takes the position out, and show the owner before changing anything.
   Check: each name in `pretend-boat/MESSAGE_SHAPE.md` that this recipe uses is matched to something the box sent, with its unit and its time, or reported as missing. The position stays off the sheet unless the owner asked for it.

## The gotchas

- **The AI gives a figure with no age.** It answered from an earlier sheet. Ask it to run the command again.
- **Lines say "OLD, stamped in the future".** The clock on the computer is behind the clock on the box. Set both from the internet; do not loosen the rule.
- **UNCONFIRMED: nothing answered.** The pretend boat is not running, or is on another port. Start it, or add `--boat http://127.0.0.1:<port>`.

## The worked answer

`answer/ask_boat.py` prints the sheet. `checks/check.py` compares every line with what the boat sent, and fails if the position is on the ordinary sheet. If the position is wrong or old it says by how many metres or how long, never where. This recipe adds no tile. The check proves the sheet, not the AI: step 4 is the only test of the AI.

## Before you hand back

Give the owner: what you built and where it is; each check with its printed line; what you changed from the worked answer; the questions still open; and this sentence, unless it is no longer true: "This has been run against a pretend boat, not yours."

## Remove and update

To remove it, stop the programs and delete the owner's copy of this folder. Nothing was put anywhere else. To update, compare the `Recipe version:` lines, then compare the two folders file by file and carry over the values marked "replace".
