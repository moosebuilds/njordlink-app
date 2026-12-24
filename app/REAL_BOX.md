# Connecting a real NjordLINK+ box

This source decodes NMEA 2000 frames from a NjordLINK+ box in the browser. It never writes or sends a frame to the boat's network. [Switching](#switching) goes another way, one switch at a time.

## How it's joined to Viam

`sources/real_box.js` takes a function that fetches the box's reply, so it carries no Viam code. `sources/viam.js` gives it one when the page has been joined to Viam, which `connect.js` in the package's `box/viam-app/` does. It signs in with the cookie Viam's hosting leaves, asks the machine for its sensors, and joins the answers of every one that sends NMEA 2000 messages or readings by name. Of two readings with one name, the later one is shown.

**Run on 23 December 2026**, in Chromium and WebKit, against a pretend box and against a test box, with no change to the app between them. **WRITTEN, NOT RUN** against a shop-bought NjordLINK+, or on Viam's own hosting.

## Software version check (2025 recording — not compared with a new box)

The 32-byte frame wrapper layout in `web/sources/nmea2000.js` was unpacked from a July 2025 NjordLINK+ recording. **Nobody has compared it against a NjordLINK+ bought today.** Before trusting figures on a live boat, capture one `getReadings()` reply to `reply.json` and run this command from this folder:

```bash
node --input-type=module -e 'import fs from "node:fs"; import { createRealBoxSource } from "./web/sources/real_box.js"; const s = createRealBoxSource(() => JSON.parse(fs.readFileSync("reply.json", "utf8"))); console.log(await s.pollOnce()); console.log("stats:", s.stats());'
```

Compare these **four figures** against the boat's own helm displays:

1. **Heading (`heading`, deg)** — compare against the helm compass or autopilot display.
2. **Speed over ground (`speed`, kn)** — compare against the chartplotter SOG.
3. **Water depth (`depth`, m)** — compare against the depth sounder, checking whether `depth.reference` is `below surface` (positive transducer offset added) or `below transducer` (zero or negative offset left out).
4. **House battery voltage (`battery.house.voltage`, V)** — compare against the battery monitor or shunt; this also confirms which battery instance is house vs start.

## Instance numbering on real boats

NMEA 2000 instance numbers are set by the boat's installer and vary between vessels:

- **Engines (PGNs 127488, 127489):** instance `0` maps to `engine.port`, instance `1` maps to `engine.starboard`. A single engine arrives as `engine.port` and the app labels it **Engine**.
- **Batteries (PGNs 127506, 127508):** instance `0` maps to `battery.house`, instance `1` maps to `battery.start`.
- **Port and starboard or house and start are swapped on some boats.** Both can be renamed in the app's settings without changing the decoder.
- **Batteries numbered 2 or more** show in the battery panel under their number, such as **Battery 3**. The low-battery alerts, the 24-hour panel and Ask My Boat use battery 0 only.
- **Tanks (PGN 127505):** grouped by fluid type (`fuel`, `water`, `waste` for black water, `grey`, `livewell`, `oil`, `gasoline`) and instance (`tank.fuel.level` for instance 0, `tank.fuel.<n>.level` for further tanks).
- **Switches (PGN 127501):** `switch.<bank>.<n>`, `on/off`. Pressing one doesn't go through this file. See [Switching](#switching).

## Switching

The app can ask for a switch to go on or off. `connect.js` builds the order itself, from a switch the box has just reported and the word on or off. It refuses anything else.

| The switch | Where the order goes | What is sent |
|---|---|---|
| `switch.<bank>.<n>` | the component called `sender`, Viam's own `viamboat:sender` | `{"pgn": 127502, "src": 255, "fields": {"Instance": <bank>, "Switch<n>": "On"}}`. Every other switch goes as "leave it alone" |
| `switch.<id>` | the sensor that sent that reading | `{"switch": "<id>", "on": true}`, answered with `{"asked": true}` |

A box's answer means only that it took the order. The control turns when a later reading agrees, and after 10 seconds without one it says so.

A box with no `sender` shows its numbered switches as words. To add one, its owner puts this in the box's settings on Viam's site, with the `reader` its other parts use:

```json
{"name": "sender", "api": "rdk:component:generic", "model": "viam-labs:viamboat:sender", "attributes": {"reader": "ikonvert:/dev/ttyAMA0"}}
```

A Victron GX's relays appear only if the program's `relays` setting names them, because one can start a generator. The program refuses an order for any other.

**Run on 24 December 2026** through Viam's own service on a pretend box: the order went out as one 127502 message. **WRITTEN, NOT RUN** on a real NjordLINK+ or against real digital switching. Some makes listen for 127502 only once their installer has turned that on.

It never steers, starts an engine, or works a windlass, thruster or gas valve. The app refuses a switch whose name says it's one of those, or a generator. It can't tell from a number, so leave those without a name.

## Timestamps, newest-wins, AIS and stale frames

The 2025 box firmware sent frame wrapper timestamps set to 1 January 2000, so `real_box.js` sets `at` to the time the reply arrived unless a frame's own timestamp (GNSS date/time in PGN 129029, or a Unix epoch in wrapper bytes 4..11) is within 60 seconds of now.

If a rapid message type (heading, engine, depth, position, speed/course, wind) arrives byte-for-byte identical for more than 60 seconds, `real_box.js` freezes `at` to the time it was first seen so the app marks the figure old rather than live.

When more than one device reports the same reading in a reply, the newest timestamp (`at`) wins regardless of key order; history and own position are recorded from the winners only, and an older position never replaces a newer own position.

The four AIS messages (PGNs 129038, 129039, 129794, 129809) also track identical frames with no grace period: a repeated frame keeps the timestamp when it was first seen, and a target's timestamp is the later of its stored and incoming times so a static name frame cannot age a fresh position. Targets whose timestamp is more than 600 seconds old expire.

## Heading and course reference

`heading` (PGN 127250) and `course` (PGN 129026) carry `reference: "True"` or `"Magnetic"` on the reading itself so a value and its reference always come from the same device. Frames with reference 2 or 3 are skipped; named `{ value, unit, reference }` entries keep a valid `"True"` or `"Magnetic"` reference and drop any other value while keeping the reading.

## The forms a message can arrive in

`real_box.js` works out the form of each message by itself. Nothing needs setting.

| Form | Looks like | Where it was seen |
|---|---|---|
| Raw frame | `"1F112-00": "<base64>"` | a NjordLINK+ in July 2025 |
| Translated, spaced names | `"127508-8-3": {"Voltage": 13.14, ...}`, degrees, Celsius and bar | Viam's own boat reader: stored from a NjordLINK+ in November 2026, and sent by the version Viam gave out on 23 December 2026, fed made-up messages |
| Translated, joined-up names | `"127508-8": {"voltage": 13.14, ...}`, radians, kelvin and pascals | a test box running a newer Signal K server, read by this app through Viam in December 2026 |

**A NjordLINK+ read through Viam on 24 December 2026 sent the spaced form**, 42 messages from 9 senders. It was a demonstration box and not on a boat, and no figure was compared with a display. Others may differ. `web/sources/named_messages.js` reads the two translated ones. Pressures in the joined-up form are UNMEASURED.

Viam's reader keeps one message for each sender and number. If one device numbers its fuel, water and waste tanks all 0, only the last one arrives.

A translated message carries a time to the minute, or year 1 if the box has none. **A box keeps the last of every message for days**, so a GPS that stopped yesterday is still in every reply. With a real time, a message is as old as it is behind the newest one in the same reply. The box's clock can be wrong without that mattering. One that's 2 minutes behind, or hasn't changed for 2 minutes, is marked old.

An engine's own warning lights (`Discrete Status 1` and `2` in 127489) are read as `engine.<side>.faults`, and raise an alert. Viam's reader leaves a list out when nothing in it is lit, and gives all 16 as lit when the engine says it doesn't know. The app reads the first as none, and leaves the second out.

A box sends a message's fields in a different order each time, so the app compares them in one order. Without that, a box whose gateway chip had stopped went on showing its last figures as live.

## Already-decoded fields by name (UNMEASURED)

Other Viam sensors return single fields by name. **That form is UNMEASURED here.** On Viam's MovementSensor API page (`https://docs.viam.com/dev/reference/apis/components/movement-sensor/`), `GetPosition` documents a GeoPoint (`latitude`, `longitude`) and altitude in metres, `GetCompassHeading` documents only "The compass heading in degrees" without specifying true or magnetic north, and `GetReadings` says the readings map depends on the sensor model and does not name keys. Because Viam does not specify true or magnetic north, `compass_heading` carries no `reference`. `real_box.js` never guesses the unit of a bare number; it only accepts the entries below:

| Field | Expected shape | Unit | Notes |
|---|---|---|---|
| `coordinate` | `{ latitude, longitude }` | `deg` | Matches `GetPosition` GeoPoint fields |
| `compass_heading` | number `0..360` | `deg` | No `reference` set (Viam docs omit true/magnetic) |
| Known app reading name | `{ value, unit, at?, reference? }` | must match app unit | `MESSAGE_SHAPE.md` / app reading table |
| `battery.house.power` | `{ value, unit, at }` | `W` | Below zero while she uses more than she makes |
| `solar.today` | `{ value, unit, at }` | `kWh` | What the panels have made since the morning |
| `switch.<id>` | `{ value, unit, at, label }` | `on/off` | `<id>` is small letters, digits and `_`, and not a number alone |
| `switch.<id>`, never read yet | `{ value: null, unit, at, label, trouble }` | `on/off` | `trouble` says why in plain words. The app shows "Not answering" and the reason, with nothing to press |
| `power.<id>` | `{ value, unit, at }` | `W` | Shown beside `switch.<id>` |

The programs in the package's `box/connectors/` send these by name. **Run** on their pretend plugs only, never on the real thing. The app shows time left in hours, and `boost_pressure` from an engine's NMEA 2000 message as boost.

All other bare or undocumented fields are skipped and counted in `source.stats()`.
