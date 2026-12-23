# Connecting a real NjordLINK+ box

This source decodes NMEA 2000 frames from a NjordLINK+ box in the browser, read-only. It never writes or sends a frame to the boat's network.

## How it's joined to Viam

`sources/real_box.js` takes a function that fetches the box's reply, so it carries no Viam code. `sources/viam.js` gives it one when the page has been joined to Viam, which `connect.js` in the package's `box/viam-app/` does. It signs in with the cookie Viam's hosting leaves, asks the machine for its sensors, and reads the first one that sends NMEA 2000 messages, trying `all-pgn` first.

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
- **Batteries numbered 2 or more** are read, but no panel shows them yet.
- **Tanks (PGN 127505):** grouped by fluid type (`fuel`, `water`, `waste` for black water, `grey`, `livewell`, `oil`, `gasoline`) and instance (`tank.fuel.level` for instance 0, `tank.fuel.<n>.level` for further tanks).
- **Switches (PGN 127501):** read-only (`switch.<bank>.<n>`, `on/off`).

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

**Which form a NjordLINK+ bought today sends is UNMEASURED.** The spaced one is likely, because it's what Viam's current reader sends. `web/sources/named_messages.js` reads the two translated ones. Pressures in the joined-up form are UNMEASURED.

Viam's reader keeps one message for each sender and number. If one device numbers its fuel, water and waste tanks all 0, only the last one arrives.

A translated message carries a time to the minute, or year 1 if the box has none. With a real time, a message that hasn't changed for 2 minutes is marked old.

## Already-decoded fields by name (UNMEASURED)

Other Viam sensors return single fields by name. **That form is UNMEASURED here.** On Viam's MovementSensor API page (`https://docs.viam.com/dev/reference/apis/components/movement-sensor/`), `GetPosition` documents a GeoPoint (`latitude`, `longitude`) and altitude in metres, `GetCompassHeading` documents only "The compass heading in degrees" without specifying true or magnetic north, and `GetReadings` says the readings map depends on the sensor model and does not name keys. Because Viam does not specify true or magnetic north, `compass_heading` carries no `reference`. `real_box.js` never guesses the unit of a bare number; it only accepts the entries below:

| Field | Expected shape | Unit | Notes |
|---|---|---|---|
| `coordinate` | `{ latitude, longitude }` | `deg` | Matches `GetPosition` GeoPoint fields |
| `compass_heading` | number `0..360` | `deg` | No `reference` set (Viam docs omit true/magnetic) |
| Known app reading name | `{ value, unit, at?, reference? }` | must match app unit | `MESSAGE_SHAPE.md` / app reading table |

All other bare or undocumented fields are skipped and counted in `source.stats()`.
