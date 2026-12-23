// Every reading the app knows: its name, its unit and what to call it.
// A source fills a store with these names, and everything else reads that store.
// Nothing in this file touches the page, so it runs anywhere JavaScript does.

const OLD_AFTER = 30; // seconds
const DAY = 24 * 3600;
const CLOCKS_DIFFER = 5; // seconds a box's clock may run ahead of this one

const engine = (side, label) => ({
  [`engine.${side}.rpm`]: ["rpm", `${label} revs`],
  [`engine.${side}.coolant`]: ["C", `${label} coolant`],
  [`engine.${side}.oil_pressure`]: ["kPa", `${label} oil pressure`],
  [`engine.${side}.load`]: ["%", `${label} load`],
  [`engine.${side}.throttle`]: ["%", `${label} throttle`],
  [`engine.${side}.fuel_rate`]: ["L/h", `${label} fuel rate`],
  [`engine.${side}.voltage`]: ["V", `${label} battery`],
  [`engine.${side}.boost`]: ["kPa", `${label} boost`],
  [`engine.${side}.intake`]: ["C", `${label} intake air`],
  [`engine.${side}.hours`]: ["h", `${label} hours`],
  [`engine.${side}.faults`]: ["text", `${label} faults`],
});

// name: [unit, plain label, seconds until it counts as old (30 if left out)]
export const TABLE = {
  "position.latitude": ["deg", "Latitude"],
  "position.longitude": ["deg", "Longitude"],
  "position.place": ["text", "Place"],
  "speed": ["kn", "Speed over the ground"],
  "heading": ["deg", "Heading"],
  "course": ["deg", "Course over the ground"],
  "depth": ["m", "Depth"],
  "water.temperature": ["C", "Water temperature"],
  "wind.speed": ["kn", "Wind"],
  "wind.gust": ["kn", "Gusts"],
  "wind.angle": ["deg", "Wind off the bow"],
  "wind.direction": ["deg", "Wind from"],
  "ais.nearest.name": ["text", "Nearest boat sending AIS"],
  "ais.nearest.distance": ["m", "Distance to the nearest boat sending AIS"],
  "battery.house.voltage": ["V", "House battery volts"],
  "battery.house.charge": ["%", "House battery charge"],
  "battery.house.current": ["A", "House battery current"],
  "battery.start.voltage": ["V", "Start battery"],
  "solar.power": ["W", "Solar"],
  "solar.today": ["kWh", "Solar today"],
  "shore.connected": ["on/off", "Shore power"],
  "generator.running": ["on/off", "Generator"],
  "generator.ready": ["on/off", "Generator ready"],
  "generator.last_run.ended": ["time", "Generator last ran"],
  "generator.last_run.minutes": ["min", "Generator last run"],
  ...engine("port", "Port engine"),
  ...engine("starboard", "Starboard engine"),
  "tank.fuel.level": ["%", "Fuel"],
  "tank.fuel.port.level": ["%", "Port fuel"],
  "tank.fuel.day.level": ["%", "Day tank"],
  "tank.fuel.starboard.level": ["%", "Starboard fuel"],
  "tank.water.level": ["%", "Fresh water"],
  "tank.waste.level": ["%", "Black water"],
  "bilge.pump.running": ["on/off", "Bilge pump"],
  "bilge.pump.last_run": ["time", "Bilge pump last ran"],
  "bilge.high_water": ["on/off", "High water in the bilge"],
  "switch.cockpit_light": ["on/off", "Cockpit light"],
  "switch.courtesy_lights": ["on/off", "Courtesy lights"],
  "switch.fridges": ["on/off", "Fridges"],
  "switch.fresh_water_pump": ["on/off", "Fresh water pump"],
  "switch.cabin_lights": ["on/off", "Cabin lights"],
  "internet.router": ["on/off", "Internet router"],
  // These come from a forecast over the internet, never from the boat.
  "forecast.sky": ["text", "Sky", DAY],
  "forecast.air": ["C", "Air", DAY],
  "forecast.rain": ["text", "Rain", DAY],
  "forecast.wind_low": ["kn", "Lightest wind", DAY],
  "forecast.wind_high": ["kn", "Strongest wind", DAY],
  "forecast.gust": ["kn", "Forecast gusts", DAY],
  "forecast.next_hours": ["text", "Wind, next few hours", DAY],
  "tide.state": ["text", "Tide", DAY],
  "tide.high_water": ["time", "High water", DAY],
  "tide.low_water": ["time", "Low water", DAY],
  "tide.low_water.depth": ["m", "Depth at low water", DAY],
};

export const labelOf = (name) => TABLE[name][1];
export const isNumber = (value) => typeof value === "number" && Math.abs(value) < 1e12;
export const isPosition = (name) => name.startsWith("position.");
/** Can this one be drawn as a line on a chart? */
export const isFigure = (name) => !["on/off", "text", "time"].includes(TABLE[name][0]);

const REFERENCES = new Set(["True", "Magnetic"]);
const REFERENCED = new Set(["heading", "course"]);

/** One reading as it arrived, or null if any part of it is wrong. */
export function clean(name, row, now) {
  if (!Object.hasOwn(TABLE, name) || !row || typeof row !== "object") return null;
  const [unit] = TABLE[name];
  const { value, at } = row;
  if (row.unit !== unit || !isNumber(at) || at > now + CLOCKS_DIFFER) return null;
  const good = unit === "on/off" ? typeof value === "boolean"
    : unit === "text" ? typeof value === "string" && value.trim() !== ""
      : isNumber(value);
  if (!good) return null;
  const cleaned = { value: unit === "text" ? value.slice(0, 80) : value, unit, at };
  if (REFERENCED.has(name) && REFERENCES.has(row.reference)) cleaned.reference = row.reference;
  return cleaned;
}

/** Puts what just arrived into the store. A bad one is dropped and the rest carry on. */
export function take(store, arrived, now) {
  for (const [name, row] of Object.entries(arrived || {})) {
    const reading = clean(name, row, now);
    if (reading && !(store[name] && store[name].at > reading.at)) store[name] = reading;
  }
  return store;
}

export const ageOf = (reading, now) => Math.max(0, now - reading.at);
export const isOld = (name, reading, now) => ageOf(reading, now) > (TABLE[name][2] || OLD_AFTER);

export function ago(seconds) {
  if (seconds < 5) return "just now";
  if (seconds < 120) return `${Math.floor(seconds)} s ago`;
  if (seconds < 7200) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 2 * DAY) return `${Math.floor(seconds / 3600)} h ago`;
  return `${Math.floor(seconds / DAY)} days ago`;
}

export function clock(seconds) {
  const d = new Date(seconds * 1000);
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

const POINTS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
export const compass = (degrees) => POINTS[Math.round((((degrees % 360) + 360) % 360) / 45) % 8];

const PLACES = { V: 2, A: 1, m: 1, "L/h": 1, h: 1, kWh: 1 };
const FEET = 3.28084;

/** A value in the owner's units: what to divide by, add and call it. */
export function inUnits(unit, units) {
  if (unit === "m" && units.length === "ft") return { times: FEET, plus: 0, unit: "ft" };
  if (unit === "C" && units.temperature === "F") return { times: 1.8, plus: 32, unit: "°F" };
  return { times: 1, plus: 0, unit: { C: "°C", deg: "°" }[unit] || unit };
}

/** What to print: {value: "12.86", unit: "V"}. */
export function show(name, value, units) {
  const unit = TABLE[name][0];
  if (unit === "on/off") return { value: value ? "On" : "Off", unit: "" };
  if (unit === "text") return { value, unit: "" };
  if (unit === "time") return { value: clock(value), unit: "" };
  if (name === "wind.direction") return { value: compass(value), unit: "" };
  const to = inUnits(unit, units);
  const places = name === "speed" ? 1 : name === "ais.nearest.distance" ? 0 : PLACES[unit] || 0;
  // "-0.0" is only ever a rounding of nothing.
  const text = (value * to.times + to.plus).toFixed(places).replace(/^-(0(\.0+)?)$/, "$1");
  const plus = name === "battery.house.current" && Number(text) > 0 ? "+" : "";
  return { value: plus + text, unit: to.unit };
}

export function words(name, value, units) {
  const shown = show(name, value, units);
  return shown.unit ? `${shown.value} ${shown.unit}` : shown.value;
}

/** Metres between two places close together. */
export function metresBetween(a, b) {
  const north = (b.latitude - a.latitude) * 111195;
  const east = (b.longitude - a.longitude) * 111195 * Math.cos((a.latitude * Math.PI) / 180);
  return { north, east, metres: Math.hypot(north, east) };
}
