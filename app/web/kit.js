// The kit a boat may have aboard. A thing is "found" when any of its readings has arrived.
// `starts` finds readings by how their names begin, for what can't be listed beforehand.
// `adds` is what to say when it isn't there. Each thing can be hidden and renamed in Settings.

import { NUMBERED } from "./readings.js";

const engineReadings = (side) => ["rpm", "coolant", "coolant_pressure", "oil_pressure", "oil_temperature", "load", "throttle", "fuel_rate",
  "fuel_pressure", "voltage", "alternator_voltage", "boost", "intake", "tilt", "hours", "faults"].map((part) => `engine.${side}.${part}`);

const one = (id, label, adds, readings) => ({ label, adds, things: [{ id, label, readings }] });

export const KIT = [
  one("gps", "GPS", "A GPS on the network, or an AIS transponder.",
    ["position.latitude", "position.longitude", "position.place", "speed", "heading", "course"]),
  one("depth", "Depth sounder", "A depth sounder.", ["depth", "depth.reference", "water.temperature"]),
  one("wind", "Wind instrument", "A wind instrument.",
    ["wind.speed", "wind.gust", "wind.angle", "wind.direction", "wind.true.speed"]),
  one("ais", "AIS", "An AIS receiver or transponder.", ["ais.nearest.name", "ais.nearest.distance"]),
  {
    label: "Battery monitor",
    adds: "A battery monitor (shunt).",
    things: [
      {
        id: "battery.house", label: "House battery",
        readings: ["battery.house.charge", "battery.house.voltage", "battery.house.current", "battery.house.power",
          "battery.house.temperature", "battery.house.time_remaining"],
      },
      { id: "battery.start", label: "Start battery", readings: ["battery.start.voltage", "battery.start.charge", "battery.start.current"] },
      ...NUMBERED.map((id) => ({
        id, label: `Battery ${id.split(".")[1]}`, readings: [`${id}.charge`, `${id}.voltage`, `${id}.current`],
      })),
    ],
  },
  one("solar", "Solar", "A solar charger that reports. A battery monitor alone can't show it.",
    ["solar.power", "solar.today"]),
  one("shore", "Shore power", "A charger or shore power sensor that reports.", ["shore.connected"]),
  one("generator", "Generator", "A generator that reports.",
    ["generator.running", "generator.ready", "generator.last_run.ended", "generator.last_run.minutes"]),
  {
    label: "Engine",
    adds: "An engine with a data connection. An older one needs an analogue interface.",
    things: [
      { id: "engine.port", label: "Port engine", readings: engineReadings("port") },
      { id: "engine.starboard", label: "Starboard engine", readings: engineReadings("starboard") },
    ],
  },
  {
    label: "Tank gauges",
    adds: "Tank gauges.",
    things: [
      ["tank.fuel", "Fuel"], ["tank.fuel.port", "Port fuel"], ["tank.fuel.day", "Day tank"],
      ["tank.fuel.starboard", "Starboard fuel"], ["tank.water", "Fresh water"], ["tank.waste", "Black water"],
    ].map(([id, label]) => ({ id, label, readings: [`${id}.level`, `${id}.capacity`] })),
  },
  one("bilge", "Bilge", "A bilge monitor.", ["bilge.pump.running", "bilge.pump.last_run", "bilge.high_water"]),
  {
    label: "Switches",
    adds: "Digital switching, or plugs and relays that report.",
    things: [{
      id: "switches", label: "Switches", starts: ["switch.", "power."],
      readings: ["switch.cockpit_light", "switch.courtesy_lights", "switch.fridges", "switch.fresh_water_pump", "switch.cabin_lights"],
    }],
  },
  one("forecast", "Forecast and tide", "Internet aboard.", ["forecast.sky", "forecast.air", "forecast.rain",
    "forecast.wind_low", "forecast.wind_high", "forecast.gust", "forecast.next_hours", "tide.state",
    "tide.high_water", "tide.low_water", "tide.low_water.depth", "internet.router"]),
];

const THINGS = Object.fromEntries(KIT.flatMap((kind) => kind.things.map((thing) => [thing.id, thing])));

const namesOf = (thing, seen) => (thing.starts ? Object.keys(seen).filter((name) => thing.starts.some((start) => name.startsWith(start))) : thing.readings);
const arrived = (thing, seen) => namesOf(thing, seen).some((name) => name in seen);
export const foundThings = (kind, seen) => kind.things.filter((thing) => arrived(thing, seen));

/** What the owner calls a thing, or our name for it. */
export function nameOf(id, settings, seen) {
  if (settings.names[id]) return settings.names[id];
  const lone = id === "engine.port" && seen && !arrived(THINGS["engine.starboard"], seen);
  return lone ? "Engine" : THINGS[id].label;
}

/** The readings left once the things the owner hid are taken out. */
export function visible(seen, settings) {
  const left = { ...seen };
  for (const id of Object.keys(settings.hidden)) {
    if (THINGS[id]) for (const name of namesOf(THINGS[id], seen)) delete left[name];
  }
  return left;
}
