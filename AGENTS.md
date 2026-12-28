# AGENTS.md: how an AI agent uses this folder

You are an AI agent. "The owner" is the person you are working for. Do every step you can yourself. Ask them only what they alone know, and hand them only what's marked **Owner**.

## Set them up

If the owner asks you to set them up, follow this in order. Run the commands in `box/`, one at a time. They're the same on a Mac, Windows and Linux, because everything runs in Docker. One that has something to settle exits 2 and says what. If it's the owner's to settle, ask.

### 1. Ask what they've got

Ask exactly this, and wait: **"Do you have a real box yet?"**

- **"No."** Say: "Fine, I'll build you a pretend one. It runs the same software as a real box, and only the boat's wires and plugs are made up."
- **"Yes."** Do steps 2 to 4, then "If they have a real box". Don't build a pretend one.

Then find out what's aboard. Read the `ask` line in each `box/connectors/*/connector.json`, and put them all in one short numbered list the owner can answer in one go. Each yes is a pick, and its `id` is what step 5 wants. The one for `nmea2000` isn't a yes or no: the readings they name go in `--shows` at step 5, and the app leaves the others out. A Victron GX covers the battery monitor and the solar charger, so never pick those with it for a real boat.

If they say yes to `n2k-switching` (and don't have a real box yet), ask: **"What do those switches work? The fridge, cabin lights, pumps?"** Tell them why: the pretend boat will have the same ones. Put their answers in `--switches` at step 5. If their fridge (or anything else they ask about) isn't on a switch, tell them the app can't switch it. Steering, engines, generators, windlasses, thrusters and gas never go on an app, so leave those out.

If they say "just show me", pick the lot:

```
engine-j1939,engine-nmea2000,mastervolt-nmea2000,n2k-switching,victron-gx,victron-solar,victron-ve-direct,wifi-plugs
```

Tell them that no boat has all of these. Three things then report one house battery, and two report one engine, so those figures jump about.

### 2. Docker

Run `docker version` and `docker compose version`. It's right when both print a version and the first has a `Server` part. With no `Server` part Docker is there but isn't running, so start it.

If it's missing, **get the owner's yes to Docker's terms first**: https://www.docker.com/legal/docker-subscription-service-agreement. On Windows, `winget` accepts them for whoever runs it, and they never appear. Then install it yourself:

| Computer | Command |
|---|---|
| Windows | `winget install -e --id Docker.DockerDesktop` |
| Mac | `brew install --cask docker-desktop` (Homebrew's older name for it is `docker`) |
| Linux | Docker's own packages, from its page for their system: https://docs.docker.com/engine/install/ |

If there's no `winget` or `brew`, use the installer on Docker's page for [Windows](https://docs.docker.com/desktop/setup/install/windows-install/) or a [Mac](https://docs.docker.com/desktop/setup/install/mac-install/). Docker Desktop on Windows also needs WSL 2, which `wsl --install` adds. On Linux, `sudo usermod -aG docker $USER` and signing in again saves typing `sudo` each time. It also gives that account full control of the computer, so ask first.

**Owner:** their computer's password, their yes to Docker's terms, and any restart. Never accept terms without that yes. Then open Docker Desktop. If it asks somebody to sign in, press "Skip": nothing here needs a Docker account.

**On Windows,** use a terminal opened after the install. If a build says `docker-credential-desktop` isn't found, though it's there, the computer's `PATH` probably has a stray `"` before Docker's folder, and Docker loses everything after it. Put Docker's folder first, for that window only, and change nothing else:

```
$env:Path = "C:\Program Files\Docker\Docker\resources\bin;" + $env:Path
```

**On a Mac without Docker Desktop,** Colima does the same job. It's open source, and has no window and no terms to accept:

```
brew install colima docker docker-compose
mkdir -p ~/.docker/cli-plugins
ln -sfn "$(brew --prefix)/opt/docker-compose/bin/docker-compose" ~/.docker/cli-plugins/docker-compose
colima start --cpu 4 --memory 4
```

Without the link, `docker compose` says "unknown command". A warning that buildx is missing does no harm. Colima doesn't start with the Mac: after a restart, run `colima start`.

Then build, here and after every update to this folder:

```
docker compose build tools box app
```

It's right when it ends with no error. An old build answers without the newer commands.

### 3. The Viam account

Ask: **"Have you got a Viam account? If not, may I open one for you?"** Give them Viam's terms, https://www.viam.com/terms, and ask for a yes to those too. If they have an account, go to step 4.

- **With both yeses, and a browser you can use:** open https://app.viam.com and fill in the form with the owner's own name and email. The owner types the password. If they'd rather you made one, put it straight into their password manager and never print it. **Owner:** press the link in Viam's email.
- **With no browser:** give them https://app.viam.com and wait until they say it's done.

Never accept terms without a yes. Never type a card number: nothing here needs one.

It's right when they can see their own organisation at https://app.viam.com.

### 4. Sign in

```
docker compose up -d signin
docker compose run --rm tools signin
```

The second prints "Give the owner this address", with the address under it. **Owner:** open it, check the code matches, and say yes. Run the second one again, and it's right when it says "The owner is signed in to Viam."

### 5. Build it and look

Put their picks after `--with`, what their displays show after `--shows` (from `position, heading, depth, wind, battery, fuel, water, waste`), and `--switches "Fridge, Cabin lights, ..."` if they named switches for `n2k-switching`. If they see none of the readings, use `--shows position`, because a box with nothing on its wires can't be checked, and tell them. If nothing else is picked, it's `--with nmea2000`:

```
docker compose run --rm tools setup --with engine-j1939,wifi-plugs --shows "depth, wind, battery, fuel"
docker compose up -d --build --force-recreate box app
docker compose run --rm tools check
```

1. `setup` is right when it says "Made the pretend box: pretend-njordlink". If it says a program needs a namespace, that's a short public name for the owner's organisation. **Owner:** choose one and set it, once, in the organisation's settings on Viam's site. Then run `setup` again.
2. `up` is right when it says `box` and `app` have started.
3. `check` is right when it says **PASS**: the figures went from the pretend wires, through Viam, and back. The first time, the box takes a few minutes to fetch its programs, so give a FAIL one more try. After that stop, and show the owner what it said.

Give the owner **http://127.0.0.1:8012/**. It's right when the top of the page says PRETEND BOAT. Tell them that's what it is.

If they picked something that switches, show them one thing to press under "What's on": "Cabin lights" (or one of the switches they named) for `n2k-switching`, "Dehumidifier" for `wifi-plugs`, or "Deck lights" for `victron-gx`. The control turns a few seconds later, once the pretend plug itself says it has.

### If they have a real box

They have to be able to see it in their own Viam account. If they can't, that's a question for the maker.

```
docker compose run --rm tools machines
docker compose run --rm tools use "the name it has there"
docker compose run --rm tools scan
docker compose up -d --build app
docker compose run --rm tools check
```

`use` and `scan` change no setting on the box. Run `scan` straight after `use`: read "Found aboard" back to the owner, then ask only what "Ask the owner" lists. Don't go through the whole list of connectors with them. `scan` has been tried on a pretend box only, never on a real one. `check` says **UNCONFIRMED**, which is right: only the owner can say whether the figures are true, by comparing the app with the boat's own displays.

What comes in by another plug, such as a Yanmar's or a Victron's, needs its program on the box. For one on USB, find its port first:

```
docker compose run --rm tools plugs
```

It lists the USB serial adapters on the box the app reads, through Viam. It stops until you add `--owner-said-yes`, because it puts a small look-only program on the box and takes it off again. Give a port by its by-id name, which stays the same when plugs move. It's been tried on a pretend box only, never on a real one.

Then put the program on. Do that as in "The day the real box arrives", but with `send`, one connector at a time:

```
docker compose run --rm tools send connectors/engine-j1939 --attributes '{"channel": "/dev/ttyACM0"}'
```

It stops, and says what it would put on the box. Give the real port or address in `--attributes`, because anything you leave out keeps the pretend box's.

## Rules for all of it

- **The check decides.** Never round FAIL or UNCONFIRMED up to a yes.
- **Never change a real box without the owner's yes.** `send`, `plugs`, `move` and `undo-move` stop and say what they'd do until you add `--owner-said-yes`. Read that to the owner first. `send` to the pretend box and `setup --with` also stop if a real box follows the same program, because that box would fetch the new version too. They name the box. Ask the owner, and on a yes run it again with `--also "NAME"`.
- **Never open, print or copy a key.** They live in Docker's own store, and you don't need to see one. Never print where a real boat is.
- **Ask before `publish`,** and read them what it says first. It makes the app's files public.
- Say what hasn't been tried: no connector has met the real thing it's for. The rest is at the end of [box/README.md](box/README.md). If something breaks, show them, fix it in their copy, and say what you changed.

## Write a program for something that isn't in the list

Anything the box can reach by USB or on the boat's network can go on the app's screen.

1. **Copy the example.** `box/mine/example-lamp/` is a whole program in one short file. Copy that folder to `box/mine/NAME/`, with a name in small letters, numbers and dashes.
2. **Change `main.py`.** `get_readings` gives back `{name: {"value", "unit", "at"}}`. Use the names and units in the table in `app/web/readings.js`, because the app leaves out a name it doesn't know. For a new one, add it there, to `KNOWN_UNITS` in `app/web/sources/real_box.js` and to `app/web/kit.js`, with a panel that draws it: [app/README.md](app/README.md) says how. `at` is when the figure was read, not when it was asked for. Leave out what you haven't had. Anything `main.py` imports goes in `requirements.txt`.
3. **To switch something,** send `switch.<id>` with the unit `on/off` and a `label`, and take `{"switch": "<id>", "on": true}` in `do_command`, once for each press. Say how the thing is by asking it, never by remembering the order. Never switch steering, an engine, a windlass, a thruster or gas.
4. **Try it on the pretend box first.** The thing itself isn't there. Either have the program make up its figures for now, and take that out before it goes near a real box. Or play the plug too: give it a folder in `box/connectors/`, with a `connector.json`, a `pretend.py` and a `module/` like its neighbours', and pick it with `setup --with`. For a folder in `mine/`:

   ```
   docker compose run --rm tools send mine/NAME
   docker compose run --rm tools check
   ```

   `send` is right when it says "Viam has NAME". `check` is right when it says PASS and has NAME among the other sensors. The first time takes a few minutes. If it isn't there, `docker compose logs box` says why.
5. **Send it again to update it.** After a `move`, the real box follows the same program, so `send` stops until the owner says yes and you add `--also "NAME"`. The program is private to the owner's organisation. Never put a password or key in one: `send` refuses the keys it knows, and can't know the others.

To try the example as it is, use `send mine/example-lamp`. The app shows "Practice lamp", and you can press it. There's no lamp, so keep it off a real box.

**Then try it with trouble.** `docker compose run --rm tools trouble` lists what real boxes have been seen to do, such as a GPS that stops while the box goes on handing out its last figures. Turn them on one at a time, look at the screen, and finish with `trouble none`. A screen that shows an old figure as a live one isn't ready for a boat.

## The day the real box arrives

1. **Buy and fit.** Each connector's `buy` line says what a real box needs. A real box has one NMEA 2000 plug, 4 USB ports and the network. **Owner:** buying it, and having it fitted. Anything on an engine or the mains is a job for somebody who knows it. Never join the box's NMEA 2000 plug to an engine's own network.
2. **See it.** The box has to be in the owner's own Viam account. `docker compose run --rm tools machines` lists it. Leave the pretend one there for now.
3. **Ask what would happen.** For anything on USB, run `use "the name it has there"` and then `plugs`, as in "If they have a real box", before you choose a port. Both work on the box the app reads, so this points the app at the real one early. `plugs` has been tried on a pretend box only. Then give each program its place on the real box, or leave it behind:

   ```
   docker compose run --rm tools move "the name it has there" --port engine-j1939=/dev/ttyACM0 --skip example-lamp
   ```

   It changes nothing and lists what the box would gain. One with several settings asks for them as JSON, and says what they're called.
4. **Get the owner's yes** to that list. Then run it again with `--owner-said-yes`. It's right when it says "Every program is answering."
5. **Compare** the app with the boat's own displays, with the owner aboard. Until then every figure is UNCONFIRMED.
6. `docker compose stop box` stops the pretend one. If anything's wrong, `undo-move "the name it has there"` takes off what `move` put on, and nothing else.

**Victron relays.** A relay on a GX can start a generator, so no command here carries one over, and the app shows none until its settings name it. Ask the owner what each relay does. Name only one that's set to Manual on the GX and is safe to press, in `relays`, with the owner's own words as its `label`.

**Switching starts off on a real boat.** On the pretend one a press moves nothing. On a real one it moves the real thing, perhaps with nobody aboard, and anybody holding the app can do it. So the owner turns it on themselves, in the app's Settings, and names each numbered switch. The app asks first at every press until they say otherwise. Numbered switches also need a part the box may not have: [app/REAL_BOX.md](app/REAL_BOX.md#switching).

In Windows' own PowerShell, version 5, put a `\` before each `"` inside a JSON setting. PowerShell 7 and Git Bash take it as written.

## The recipes

Each recipe is `recipes/<name>/RECIPE.md`; `llms.txt` lists them. Follow these rules in this order.

To change the app itself, follow `app/AGENTS.md` instead.

1. **Read the whole recipe before acting.** Read `RECIPE.md`, `LIMITS.md`, every file under `answer/` and `checks/`, and `pretend-boat/MESSAGE_SHAPE.md`. Tell the owner the recipe's stage in plain words.
2. **Detect first, then ask, then wait.** Find out what "Detect first" lists and say what told you. Ask every question that is left. Don't guess an answer.
3. **The walls are absolute.** Nothing relaxes a line under `## The walls`. If one blocks the work, stop and tell the owner which.
4. **Work in the owner's own copy.** Copy this whole folder to one called `my-boat` beside it, and change only the copy, because the recipes share `starter-screen/boat_reader.py`. If `my-boat` is already there, ask the owner before touching it.
5. **Adapt the worked answer.** Values marked "replace" belong to the pretend boat. Use the owner's.
6. **Run every check and show its output.** A check prints PASS, FAIL or UNCONFIRMED. UNCONFIRMED means there was nothing to compare with; never round it up to a pass.
7. **Stop after two failures.** Show the step, what you ran and both outputs.
8. **At a "Human step", stop and hand over.** Wait for the owner's word.
9. **End with "Before you hand back",** filled in.

## Running the pretend boat

Start it with `python3 pretend-boat/pretend_boat.py` and leave it running. If you are an agent, start it in the background and keep its process number so you can stop that one program.

To switch an event on, stop it and start it again with `--event low-battery`, `--event bilge-pump` or `--event dragging-anchor`. Use `--event` again for a second one. The same `--seed` gives the same boat.

If port 8765 is taken it says so and exits 2. Start it on another with `--port 8770`, and give every other program `--boat http://127.0.0.1:8770`.

## What a check tells you

Every check exits 0 on PASS and 1 on anything else.

| Result | When |
|---|---|
| PASS | The answer agrees with what the pretend boat says is true |
| FAIL | Something is wrong, missing or old; the line names it, and never gives a position |
| UNCONFIRMED | The boat did not answer, or it does not say what is true, as a real box won't, or something the check needs is missing |

## Moving to a real box

This is for a recipe. For the app, follow "The day the real box arrives" above. No recipe has done it, and what a shop-bought box sends is UNMEASURED.

1. Get the owner's key from the maker, and keep it out of every file in this folder.
2. Save one real reply with its position already taken out. Don't open or print the raw one: whatever you read goes to your maker.

   ```
   <the command that asks the box> | python3 starter-screen/hide_position.py > real-reply.json
   ```

   Ask the owner to look through `real-reply.json` before you open it: a position under a name that doesn't say so can't be told from any other figure, and stays. Then compare it with `pretend-boat/MESSAGE_SHAPE.md`, name by name and unit by unit.
3. Change `read` in `starter-screen/boat_reader.py`, and only that, so it returns the shape. Use the time each reading was taken, not the time you asked.
4. Compare each tile with the boat's own displays, with the owner aboard. Until then every real figure is UNCONFIRMED.

## The form

Every recipe has a `README.md` and `LIMITS.md` for the owner and a `RECIPE.md` for you, whose eleven sections are always in the order of `TEMPLATE/RECIPE.md`. To write a new one, start from `TEMPLATE/`.
