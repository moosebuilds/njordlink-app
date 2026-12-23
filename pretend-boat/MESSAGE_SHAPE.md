# The message shape

Every recipe reads this shape and no other. The pretend boat sends it. To use a real box, turn what the box sends into this, in one place: `read` in `starter-screen/boat_reader.py`.

**What a shop-bought NjordLINK+ sends is UNMEASURED.** This shape was made up for the recipes. It is not a claim about the box.

## GET /readings

```json
{
  "boat": "Sea Breeze",
  "pretend": {"events": ["low-battery"]},
  "readings": {
    "battery.house.voltage": {"value": 11.62, "unit": "V", "at": 1798000000},
    "bilge.pump.running": {"value": false, "unit": "on/off", "at": 1798000000}
  }
}
```

- `at` is when the reading was taken, in seconds since 1 January 1970 UTC.
- `pretend` is the pretend boat saying what is true, so a check has something to compare with. A real box has no such thing, and the alert and trip checks then say UNCONFIRMED.

| Name | Unit | Meaning |
|---|---|---|
| `position.latitude`, `position.longitude` | deg | north and east are positive |
| `speed` | kn | over the ground |
| `depth` | m | |
| `wind.speed` | kn | |
| `wind.angle` | deg | clockwise from the bow, 0 to 360 |
| `engine.port.rpm`, `engine.starboard.rpm` | rpm | |
| `engine.port.coolant`, `engine.starboard.coolant` | C | |
| `battery.house.voltage`, `battery.start.voltage` | V | |
| `battery.house.charge` | % | |
| `tank.fuel.level`, `tank.water.level`, `tank.waste.level` | % | of full |
| `bilge.pump.running` | on/off | `true` or `false` |

## GET /history

```json
{
  "boat": "Sea Breeze",
  "pretend": {"trips": [{"started": 1797900000, "ended": 1797905580, "miles": 9.0}]},
  "points": [{"at": 1797900000, "latitude": 10.0, "longitude": -40.0, "speed": 6.1}]
}
```

A point a minute, oldest first, for the 24 hours before the pretend boat was started and on until now. `miles` are nautical and `speed` is in knots.

## What the reader does with a bad one

| What arrives | What is shown |
|---|---|
| No answer | "no data" on every tile, and the page says the boat is not answering |
| Not JSON, or a list, null or bare value | "no data" on every tile |
| One reading missing, null, the wrong type or the wrong unit | "no data" on that tile alone |
| A reading over 30 seconds old | the value, marked old |
| A reading stamped in the future | "no data", with a note saying so |

## The events

| Event | What changes |
|---|---|
| `low-battery` | house battery near 11.6 V and 18 % |
| `bilge-pump` | the bilge pump is running |
| `dragging-anchor` | the boat starts 60 m from its anchor and drifts away at 0.3 m a second |

With no event on, the house battery is near 12.8 V and 82 %, the pump is off and the boat swings within 10 m of its anchor.
