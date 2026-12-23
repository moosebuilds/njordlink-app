# Recipe: bring your own app

A carrier that lets a web app running beside the boat be used through Viam, with no VPN and no open port.

## The goal

Recipe version: 2026-12-23

The owner's existing app stays where it is. Its page asks for things as before, and Viam carries each request to the boat and the reply back.

## The walls

- It only reads. Never add code that switches, sends or writes anything to a boat or its network.
- Never put a key, a real position or a person's name in a file in this folder.
- Never show a missing or old reading as if it were live. The rules in `starter-screen/boat_reader.py` stay on.
- Never report a real figure as right until it has been compared with the boat's own display.
- Never let the carrier take any path but those on its list, any address but the app's, or any request but a read.
- Never put a Viam key in a page others can open.
- Never add a program to a box without its maker's word that the owner may.

## Proven on

Stage: Written, not run on a real box. It has been run against the pretend boat in this folder, on 23 December 2026. Those runs were on Linux with Python 3.12.

| Step | Status | On what and when, or why not |
|---|---|---|
| 1 to 3 | Proven against the pretend boat | 23 December 2026, with the starter screen standing in for the owner's app and no Viam |
| 4 to 7 | Written, not run | not run on Viam or on a box. `viam_module.py` has been loaded with `viam-sdk` 0.86.1 and its sensor called directly |

## Ask the owner

**Detect first.** Run `python3 --version` (3.8 or later is needed) and see whether port 8765 is free by starting the pretend boat. Tell the owner what you found.

- What is your app, and at what address does it answer beside the boat?
- Which paths do its pages read? Do any of them switch something? (Those stay off the list.)
- Do you have a Viam account, and may you add a module to your box? Ask the maker; nobody here knows.

## The parts

A computer with Python 3.8 or later. Standard library only: nothing to install. For a real box: a NjordLINK+ and a key to it from the maker. For Viam: an account, `viam-sdk` for Python and `@viamrobotics/sdk` for the page.

## The facts

| Fact | Where it comes from |
|---|---|
| `get_readings`, with `extra` carrying the path | Viam's "Write a driver module" page and its Python reference, read 22 December 2026 |
| `SensorClient` and `getReadings` in the page | Viam's TypeScript reference, read 22 December 2026 |
| Viam hosts a page and signs its users in | Viam's "Viam hosting" and "Hosting platform reference" pages, read 23 December 2026 |
| 3 seconds and 5 MB, the longest wait and largest reply | choices, in `starter-screen/boat_reader.py` |
| a missing value can arrive as 0 in a Python program | seen with `viam-sdk` 0.85.2; why the reply travels as text |
| 30 s, when a reading counts as old | a choice, in `starter-screen/boat_reader.py` |
| the message shape | made up for these recipes; the real one is UNMEASURED |

## The steps

### Against the pretend boat

1. **Start the pretend boat.** In `my-boat`, the owner's copy of this whole folder, run `python3 pretend-boat/pretend_boat.py` and leave it running.
   Check: it prints `Pretend boat Sea Breeze: http://127.0.0.1:8765/readings  events: none`.
2. **Check the carrier.** Run `python3 recipes/bring-your-own-app/checks/check.py`. It carries requests to an app of its own that answers every path, and fails if anything but a read of a listed path reaches it. Then it carries the starter screen's page and live tiles. Run it again whenever `answer/carrier.py` changes.
   Check: a line starting `PASS: the page and its live tiles came through whole`.
3. **Put in the owner's app.** Start the app first; to try it with the starter screen, run `python3 starter-screen/screen.py` in its own terminal. Change `APP` and `PATHS` in `answer/carrier.py`. List only paths that read. From `recipes/bring-your-own-app/answer/`, run `python3 -c "import carrier; print(carrier.carry({'path': '/'}))"`.
   Check: status 200 and the app's own page. Try a path that is not listed: status 403. Status 502 and `the app is not answering` means the app isn't running, or took over 3 seconds. Then step 2's check again: PASS.

### With a real box

4. **Try the module on a computer first.** Make a Viam module as https://docs.viam.com/build-modules/write-a-driver-module/ describes, using `answer/viam_module.py` with `answer/carrier.py` and `starter-screen/boat_reader.py` beside it, and your own namespace in `MODEL`. Add the sensor to a machine that is not a boat and name it `carrier`. Not tried on Viam.
   Check: the sensor's readings with `{"path": "/"}` hold status 200 and the page.
5. **Join the page to it.** Not tried on Viam.
   - Where the page lives: Viam can host it, at an address of its own that a phone can open anywhere. See https://docs.viam.com/build-apps/hosting/. Its files are public, so put no key, position or name in them.
   - Viam's library: install `@viamrobotics/sdk` with npm and build it into the page's script with a bundler, such as Vite.
   - The key: never type it into the page. Viam asks the owner to sign in, then leaves a key for that one machine in a cookie the page reads.
   - The link: connect as https://docs.viam.com/build-apps/tasks/connect-to-machine/ shows, then set `window.boatLink` with `answer/browser_link.js`.
   - What is carried: only requests sent through `viamLink`. The starter screen's page sends its own that way. An app of the owner's own needs each `fetch` changed to use it, and its script, style and picture files hosted with the page.
   Check: the page says `Live` on a phone with its Wi-Fi off.
6. **Human step: Ask the maker** whether a module may be added to this box, and how. Nobody has tried it.
   Check: the maker's words, quoted. Without them, stop here.
7. **Point it at the box.** Follow "Moving to a real box" in `AGENTS.md`. What the box sends is UNMEASURED, so save a real reply through `starter-screen/hide_position.py`, which takes the position out, and show the owner before changing anything.
   Check: each name in `pretend-boat/MESSAGE_SHAPE.md` that this recipe uses is matched to something the box sent, with its unit and its time, or reported as missing.

## The gotchas

- **`No module named 'boat_reader'` in step 4.** It was not copied. `carrier.py`, `viam_module.py` and `boat_reader.py` go in one folder together.
- **Pictures don't arrive.** The carrier takes text only.
- **The check says `PATHS` is missing.** Write it as a list, even for one path: `PATHS = ("/",)`, with the comma.
- **Every tile says "stamped in the future".** The clock on the computer is behind the clock on the box. Set both from the internet; do not loosen the rule.
- **UNCONFIRMED: nothing answered.** The pretend boat is not running, or is on another port. Start it, or add `--boat http://127.0.0.1:<port>`.

## The worked answer

`answer/carrier.py` is the part that decides what may pass. `answer/viam_module.py` and `answer/browser_link.js` are its two Viam ends, written and not run on Viam. `checks/check.py` proves the carrier.

## Before you hand back

Give the owner: what you built and where it is; each check with its printed line; what you changed from the worked answer; the questions still open; and this sentence, unless it is no longer true: "This has been run against a pretend boat, not yours."

## Remove and update

To remove it, stop the programs and delete the owner's copy of this folder. Nothing was put anywhere else. To update, compare the `Recipe version:` lines, then compare the two folders file by file and carry over the values marked "replace".
