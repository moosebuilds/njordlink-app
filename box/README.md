# The box, and the app on Viam

This joins the app to a box through Viam, which is how a NjordLINK+ is reached from anywhere. If you haven't got a box yet, it builds a pretend one on your own computer first. You pick what's aboard, such as a Yanmar or a Victron, and each one gets a pretend plug.

To have your AI agent do all of this, give it the whole package and say: "Read AGENTS.md, then set me up." The rest of this page is for doing it yourself.

## What's real and what isn't

| Part | Pretend box | Real NjordLINK+ |
|---|---|---|
| The boat's wires and the figures on them | **Made up**, by `wires.py` | Your boat |
| The gateway chip, on `/dev/ttyAMA0` | **Played**, by `wires.py` | An iKonvert |
| A plug you pick, such as an engine's | **Played**, by that connector's `pretend.py` | The real thing, on USB or your network |
| The program that reads that plug | Real, sent through Viam | The same program |
| The computer | Debian 12 in Docker | A Raspberry Pi |
| Viam's program, `viam-server` | Real | Real |
| Viam's boat reader, `viamboat` | Real, fetched by Viam | Real, fetched by Viam |
| Your Viam account | Real | Real |
| The app | Real | The same files |

The settings are Digital Yacht's own shared ones from 2025, with the part that puts a message on the boat's network. The app gives it a switch to turn on or off, and nothing else. A box sold today may have different ones, and nobody here has compared them.

## What you need

- A computer with [Docker](https://docs.docker.com/get-started/get-docker/). On a Mac or Windows that's Docker Desktop, which is free for your own use. It's happiest with 8 GB of memory. Docker Desktop doesn't start with the computer unless you tell it to in its settings, so after a restart, open it.
- A [Viam](https://app.viam.com) account. You open it yourself. The box needs an organisation and a location to live in, so if Viam hasn't made you one of each, add them there.
- The whole package, because this uses `app/web`.

Nothing else gets installed on your computer.

## What you can pick

| What's aboard, and its name | It reads | It switches | A real box needs | What's been tried |
|---|---|---|---|---|
| NMEA 2000 instruments<br>`nmea2000` | Position, heading, course, speed, depth, wind, tanks and batteries | Nothing | Nothing to read it with, because the box has an NMEA 2000 plug. | These messages went through Viam's own reader on a pretend box on 23 December 2026. Not tried on a real box. |
| Engine that's already on the NMEA 2000 network<br>`engine-nmea2000` | Revs, load, hours, fuel rate, oil pressure, coolant temperature and alternator volts | Nothing | Nothing, if the revs already show there. | These messages went through Viam's own reader on a pretend box on 23 December 2026. Not tried on a real engine. |
| Yanmar, or any engine that talks J1939<br>`engine-j1939` | Revs, load, hours, fuel rate, oil pressure, coolant temperature, volts and faults | Nothing | An isolated USB CAN adapter that speaks slcan, with its end resistor switched off, and the plug that fits your engine. | Runs on the pretend plug. Not tried on an engine. |
| Victron battery monitor<br>`victron-ve-direct` | House battery volts, amps and charge, and the start battery's volts | Nothing | Victron's own VE.Direct to USB cable, part ASS030530000. | Runs on the pretend cable. Not tried on a Victron. |
| Victron solar charger<br>`victron-solar` | Solar watts now, and kilowatt-hours today | Nothing | Victron's own VE.Direct to USB cable, part ASS030530000. | Runs on the pretend cable. Not tried on a Victron. |
| Victron GX, over the network<br>`victron-gx` | House battery volts, amps, watts and charge, solar watts, and shore power | Its relays, once you name them | Nothing, if the GX is on the same network as the box. | Runs on the pretend GX. Not tried on a Victron. |
| Mastervolt batteries, charger and inverter<br>`mastervolt-nmea2000` | House battery volts, amps, charge, temperature and time left | Nothing | Mastervolt's MasterBus to NMEA 2000 interface (part 77031800), set up by somebody with Mastervolt's own program, MasterAdjust. | Checked only against the public message layouts. Not tried with Viam's reader or a real Mastervolt system. The app shows the house battery from it, and doesn't show the charger, inverter or shore power yet. |
| Digital switching on the NMEA 2000 network<br>`n2k-switching` | Whether each switch is on | Up to 28 switches in each bank | Nothing, if it's already on the NMEA 2000 network. | These messages went both ways through Viam's own reader on a pretend box on 24 December 2026. Not tried on real switching. |
| Wi-Fi plugs and relays<br>`wifi-plugs` | Whether each plug is on, and its watts if it measures them | Each plug or relay | A Shelly plug or relay of the second generation or later, or any plug that runs Tasmota, joined to the same Wi-Fi as the box. | Runs on three pretend plugs. Not tried on a real Shelly or Tasmota. A plug that wants a password can't be used yet, because passwords aren't handled. |

The first one is always there, with whichever of its readings you say you have. If you pick the Victron GX for a real boat, leave out the other two Victrons, which read the same battery and panels by cable. `docker compose run --rm tools connectors --json` gives every detail.

## If you haven't got a box

Open a terminal in this folder.

1. Build. Do this again after every update, because an old build lacks the newer commands.

   ```
   docker compose build tools box app
   ```

2. Sign in. It prints an address: open it, check the code matches, and say yes.

   ```
   docker compose run --rm tools login
   ```

3. Make the box in your account, with what you picked after `--with`. It's called `pretend-njordlink`.

   ```
   docker compose run --rm tools setup --with engine-j1939,wifi-plugs
   ```

   If you picked `n2k-switching`, you can give the pretend boat your own switch names, separated by commas:

   ```
   docker compose run --rm tools setup --with n2k-switching --switches "Fridge, Cabin lights, Fresh water pump"
   ```

   Say which readings your own displays show, and the pretend boat leaves out the rest: `position`, `heading`, `depth`, `wind`, `battery`, `fuel`, `water` and `waste`. Without `--shows`, you get them all.

   ```
   docker compose run --rm tools setup --with engine-nmea2000 --shows "depth, battery, fuel, water"
   ```

   Without `--switches`, you get the usual eight. Steering, engines, generators, windlasses, thrusters and gas are refused, because those never go on an app.

   Some of them are programs that Viam sends to the box, and those need a namespace. That's a short public name you choose once, in your organisation's settings on Viam's site. If you haven't got one, this stops and says so. To change your picks later, run it again: the new list replaces the old one.

4. Start the box and the app.

   ```
   docker compose up -d --build --force-recreate box app
   ```

5. Check it. It should say PASS. The first start takes a few minutes, because Viam sends the box its programs.

   ```
   docker compose run --rm tools check
   ```

6. Open http://127.0.0.1:8012/ on the same computer. The boat is called Storm Petrel, and the chip at the top says PRETEND BOAT. If you picked something that switches, press it: "Cabin lights", "Dehumidifier" or "Deck lights".

You can also see the box on Viam's own site, at the address step 3 prints.

## Make it misbehave

A pretend boat is tidier than a real one. These are troubles real boxes have had. Turn some on while the box runs, and see what your screen does:

```
docker compose run --rm tools trouble
docker compose run --rm tools trouble gps-stops,batteries-swapped
docker compose run --rm tools trouble none
```

| Trouble | What the app should do |
|---|---|
| `gps-stops` | Grey the position and speed after 2 minutes, say how old they are, and refuse to set the anchor alarm |
| `engine-alarm` | Raise a warning, Low Coolant Level. Needs the pick `engine-nmea2000` |
| `true-wind` | Show the wind as true wind |
| `chip-refuses` | Say a numbered switch gave no answer, and leave it as it was |
| `chip-quiet` | Grey everything from the NMEA 2000 network after 2 minutes |
| `batteries-swapped` | Show the start battery's figures as the house battery's. Nothing can detect this, so compare with the boat's own displays |

`setup --with` turns them all off.

## If you have a box

You need to be able to see it in your own Viam account. Whether the maker gives you that is a question for them, and nobody here has done it with a shop-bought box.

1. Build and sign in, as above.
2. Find it, and point the app at it. This makes one key for the app. It changes no setting on the box.

   ```
   docker compose run --rm tools machines
   docker compose run --rm tools use "the name it has there"
   docker compose run --rm tools scan
   docker compose up -d --build app
   ```

   `scan` reads the box through Viam, changes no setting on it, and lists what's aboard, what the network can't tell and what to ask. It's been tried on a pretend box only.

3. Run the check. It says UNCONFIRMED, because only you can say whether the figures are right. Compare the app with the boat's own displays while you're aboard.

4. If you're adding something on USB, see which port it's on. This puts a small look-only program on the box, lists the USB serial adapters, and takes the program off again. It does nothing until you add `--owner-said-yes`. It's been tried on a pretend box only.

   ```
   docker compose run --rm tools plugs
   ```

   Use a plug's by-id name if it has one, because that stays the same when plugs move.

5. To add something from the table, such as a Yanmar, `send` puts its program on the box. It says what it would do, and does nothing until you add `--owner-said-yes`.

   ```
   docker compose run --rm tools send connectors/engine-j1939 --attributes '{"channel": "/dev/ttyACM0"}'
   ```

## The day your box arrives

If you've been running a pretend one, this moves everything on it to the real one.

1. Buy and fit what the table says. An engine or the mains is a job for somebody who knows it. Never join the box's NMEA 2000 plug to an engine's own network.
2. For anything on USB, see which port it's on: `use "the name it has there"`, then `plugs`, as in "If you have a box". `plugs` has been tried on a pretend box only.
3. Ask what would happen. Say where each program's plug is on the real box, or use `--skip` to leave one behind. This changes nothing yet.

   ```
   docker compose run --rm tools move "the name it has there" --port engine-j1939=/dev/ttyACM0 --skip wifi-plugs
   ```

4. If you're happy with the list, run it again with `--owner-said-yes` on the end. It keeps every setting the box has, and points the app at it.
5. Compare the app with the boat's own displays while you're aboard, then `docker compose stop box`. If something's wrong, `undo-move "the name it has there"` takes off what `move` put on.

**Switching starts off on a real boat.** On the pretend one a press moves nothing. On a real one it moves the real thing, even with nobody aboard, and anybody holding the app can do it. Turn it on in the app's Settings when you're ready. It asks before each press until you say otherwise.

**A relay on a Victron GX can start a generator.** So none is ever carried over, and the app shows none until you name it in the program's `relays` setting. Name only one that's set to Manual on the GX and is safe to press.

## A program of your own

Your agent can write one for anything the box can reach by USB or on your network. [mine/README.md](mine/README.md) shows how, with an example you can press.

## On your phone

The app above is for the computer it runs on. For your phone, Viam can host it:

```
docker compose run --rm tools publish --namespace yours
```

It stops and tells you what that means before it does anything. Viam hosts an app only if its files are public, so anyone could download the app itself. Only people in your own Viam organisation can open it, and your key is never in it. You set your namespace once, in your organisation's settings on Viam's site.

If you named your own switches for the pretend box with `--switches`, those names stay on this computer and aren't in what Viam hosts. On your phone the switches show by number, and you name them in Settings, as on a real boat.

## Stopping, and taking it away

`docker compose stop` stops it all, and `docker compose start` brings it back.

To take it away, cancel the app's key first, then clear up:

```
docker compose run --rm tools forget
docker compose --profile tools down --volumes
```

Keep `--profile tools` in the second one. Without it, your sign-in to Viam can stay behind on the computer.

Then delete `pretend-njordlink` on Viam's site, if you made one.

## What to know

- The app reads, and can ask for one switch at a time to go on or off. On a real box that's off until the owner turns it on in the app's Settings. Its key could do more: Viam has no smaller kind, so this asks for the lesser of the two, for that one machine. Look after it.
- On the pretend box, the last switch of `n2k-switching`'s usual eight never answers, on purpose; switches you name with `--switches` all obey. A pretend box made before there was switching gets the sending part the next time `setup` runs. A real one is never changed: [app/REAL_BOX.md](../app/REAL_BOX.md#switching) says what its owner adds.
- Your keys stay in Docker's own store and never touch this folder. The app's key is in your browser too while it's open, as it is when Viam hosts the app, so use a browser that's yours.
- After `move`, the real box and the pretend one follow the same programs. So `send` to the pretend box and `setup --with` stop, and name the real box that would get the new version too, until you add `--also "NAME"`.
- The app remembers history only while its page is open.
- Every battery shows, whatever its number. The low-battery alerts, the 24-hour panel and Ask My Boat use battery 0 only.
- Tried on 23 December 2026 on Linux, with an Intel-type processor and with an Arm one like a newer Mac's. On 24 December every connector ran together on a pretend box, and each kind of switch was pressed from the app through Viam. Programs were moved to a second pretend box and taken off again. The app was published to Viam that day too, and opened there in Chrome with the pretend box's readings. The same day it was built from this package on a Mac with an Apple processor, with Colima in place of Docker Desktop: signing in, the check, the app, a switch and each trouble above. It was built again on a Windows 11 PC with Docker Desktop, which had WSL 2 already, with the same things tried in Chrome there. Docker Desktop was closed and opened again, and the box and the app came back by themselves. **Docker Desktop hasn't been tried on a Mac**, nor has `move` or `send` to a real box on anything.
- If port 8012 is taken, set `APP_PORT` to another number before you start the app.

`viam-app/vendor/viam-sdk.js` is Viam's own browser library, version 0.81.1, unchanged. Its licence is beside it.
