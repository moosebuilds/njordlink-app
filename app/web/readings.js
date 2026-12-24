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
  [`engine.${side}.oil_temperature`]: ["C", `${label} oil temperature`],
  [`engine.${side}.coolant_pressure`]: ["kPa", `${label} coolant pressure`],
  [`engine.${side}.fuel_pressure`]: ["kPa", `${label} fuel pressure`],
  [`engine.${side}.load`]: ["%", `${label} load`],
  [`engine.${side}.throttle`]: ["%", `${label} throttle`],
  [`engine.${side}.fuel_rate`]: ["L/h", `${label} fuel rate`],
  [`engine.${side}.voltage`]: ["V", `${label} battery`],
  [`engine.${side}.alternator_voltage`]: ["V", `${label} alternator`],
  [`engine.${side}.boost`]: ["kPa", `${label} boost`],
  [`engine.${side}.intake`]: ["C", `${label} intake air`],
  [`engine.${side}.tilt`]: ["%", `${label} trim`],
  [`engine.${side}.hours`]: ["h", `${label} hours`],
  [`engine.${side}.faults`]: ["text", `${label} faults`],
});

// Batteries go by their number on the network. 0 and 1 are the house and start batteries, and 252 is
// the highest number a source accepts.
export const NUMBERED = Array.from({ length: 251 }, (_, i) => `battery.${i + 2}`);

const numbered = (id) => {
  const label = `Battery ${id.split(".")[1]}`;
  return [[`${id}.voltage`, ["V", `${label} volts`]], [`${id}.charge`, ["%", `${label} charge`]], [`${id}.current`, ["A", `${label} current`]]];
};

// name: [unit, plain label, seconds until it counts as old (30 if left out)]
export const TABLE = {
  "position.latitude": ["deg", "Latitude"],
  "position.longitude": ["deg", "Longitude"],
  "position.place": ["text", "Place"],
  "speed": ["kn", "Speed over the ground"],
  "heading": ["deg", "Heading"],
  "course": ["deg", "Course over the ground"],
  "depth": ["m", "Depth"],
  "depth.reference": ["text", "Depth is measured"],
  "water.temperature": ["C", "Water temperature"],
  "wind.speed": ["kn", "Wind"],
  "wind.gust": ["kn", "Gusts"],
  "wind.angle": ["deg", "Wind off the bow"],
  "wind.direction": ["deg", "Wind from"],
  "wind.true.speed": ["kn", "True wind"],
  "ais.nearest.name": ["text", "Nearest boat sending AIS"],
  "ais.nearest.distance": ["m", "Distance to the nearest boat sending AIS"],
  "battery.house.voltage": ["V", "House battery volts"],
  "battery.house.charge": ["%", "House battery charge"],
  "battery.house.current": ["A", "House battery current"],
  "battery.house.power": ["W", "House battery power"],
  "battery.house.temperature": ["C", "House battery temperature"],
  "battery.house.time_remaining": ["min", "House battery time left"],
  "battery.start.voltage": ["V", "Start battery"],
  "battery.start.charge": ["%", "Start battery charge"],
  "battery.start.current": ["A", "Start battery current"],
  ...Object.fromEntries(NUMBERED.flatMap(numbered)),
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
  "tank.fuel.capacity": ["L", "Fuel tank holds"],
  "tank.fuel.port.capacity": ["L", "Port fuel tank holds"],
  "tank.fuel.starboard.capacity": ["L", "Starboard fuel tank holds"],
  "tank.fuel.day.capacity": ["L", "Day tank holds"],
  "tank.water.capacity": ["L", "Fresh water tank holds"],
  "tank.waste.capacity": ["L", "Black water tank holds"],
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

// A boat's own switches can't be listed beforehand. switch.2.7 is the 7th in bank 2 of the network's digital switching,
// and switch.galley_lights comes from a program that gives its switches names. power.galley_lights is what goes through it.
const NUMBERED_SWITCH = /^switch\.(\d{1,3})\.([1-9]|1\d|2[0-8])$/;
const NAMED_SWITCH = /^switch\.(?=[0-9_]*[a-z_])([a-z0-9_]{1,40})$/;
const POWER = /^power\.(?=[0-9_]*[a-z_])([a-z0-9_]{1,40})$/;
export const isNumberedSwitch = (name) => NUMBERED_SWITCH.test(name);
export const isNamedSwitch = (name) => NAMED_SWITCH.test(name);
export const isPower = (name) => POWER.test(name);

function switchLabel(name) {
  const [, bank, n] = NUMBERED_SWITCH.exec(name) || [];
  if (n) return bank === "0" ? `Switch ${n}` : `Bank ${bank}, switch ${n}`;
  const words = name.slice(name.indexOf(".") + 1).replaceAll("_", " ").trim();
  return words ? words[0].toUpperCase() + words.slice(1) : "Switch";
}

/** What the app knows of a name: its row in the table, or the same for one of the boat's own switches. Otherwise null. */
export function specOf(name) {
  if (Object.hasOwn(TABLE, name)) return TABLE[name];
  if (isPower(name)) return ["W", `${switchLabel(name)} power`];
  return isNumberedSwitch(name) || isNamedSwitch(name) ? ["on/off", switchLabel(name)] : null;
}

export const labelOf = (name) => specOf(name)[1];
export const isNumber = (value) => typeof value === "number" && Math.abs(value) < 1e12;
export const isPosition = (name) => name.startsWith("position.");
/** Can this one be drawn as a line on a chart? */
export const isFigure = (name) => !["on/off", "text", "time"].includes(specOf(name)[0]);

const REFERENCES = new Set(["True", "Magnetic"]);
const REFERENCED = new Set(["heading", "course"]);
// One pressure that two kinds of reader name differently.
const oneName = (name) => name.replace(/^(engine\.\w+\.boost)_pressure$/, "$1");

/** One reading as it arrived, or null if any part of it is wrong. */
export function clean(name, row, now) {
  const spec = specOf(name);
  if (!spec || !row || typeof row !== "object") return null;
  const [unit] = spec;
  const { value, at } = row;
  if (row.unit !== unit || !isNumber(at) || at > now + CLOCKS_DIFFER) return null;
  // A switch nobody has been able to read yet comes with no value and the reason why.
  const trouble = value === null && isNamedSwitch(name) && typeof row.trouble === "string" ? row.trouble.trim().slice(0, 160) : "";
  const good = trouble !== "" ? true : unit === "on/off" ? typeof value === "boolean"
    : unit === "text" ? typeof value === "string" && value.trim() !== ""
      : isNumber(value);
  if (!good) return null;
  const cleaned = { value: unit === "text" ? value.slice(0, 80) : value, unit, at };
  if (REFERENCED.has(name) && REFERENCES.has(row.reference)) cleaned.reference = row.reference;
  if (isNamedSwitch(name) && typeof row.label === "string" && row.label.trim()) cleaned.label = row.label.trim().slice(0, 30);
  if (trouble) cleaned.trouble = trouble;
  return cleaned;
}

/** Puts what just arrived into the store. A bad one is dropped and the rest carry on. */
export function take(store, arrived, now) {
  for (const [given, row] of Object.entries(arrived || {})) {
    const name = oneName(given);
    const reading = clean(name, row, now);
    const had = store[name];
    // An older time for the same figure is the box finding out that its sender stopped a while ago, so it's believed.
    if (reading && !(had && had.at > reading.at && had.value !== reading.value)) store[name] = reading;
  }
  return store;
}

export const ageOf = (reading, now) => Math.max(0, now - reading.at);
export const isOld = (name, reading, now) => ageOf(reading, now) > (specOf(name)[2] || OLD_AFTER);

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

const PLACES = { V: 2, A: 1, m: 1, "L/h": 1, h: 1, kWh: 1, min: 1 };
const FEET = 3.28084;

/** A value in the owner's units: what to divide by, add and call it. */
export function inUnits(unit, units) {
  if (unit === "m" && units.length === "ft") return { times: FEET, plus: 0, unit: "ft" };
  if (unit === "C" && units.temperature === "F") return { times: 1.8, plus: 32, unit: "°F" };
  if (unit === "min") return { times: 1 / 60, plus: 0, unit: "h" };
  return { times: 1, plus: 0, unit: { C: "°C", deg: "°" }[unit] || unit };
}

/** What to print: {value: "12.86", unit: "V"}. */
export function show(name, value, units) {
  const [unit] = specOf(name);
  if (value === null) return { value: "Not answering", unit: "" };
  if (unit === "on/off") return { value: value ? "On" : "Off", unit: "" };
  if (unit === "text") return { value, unit: "" };
  if (unit === "time") return { value: clock(value), unit: "" };
  if (name === "wind.direction") return { value: compass(value), unit: "" };
  const to = inUnits(unit, units);
  const places = name === "speed" ? 1 : name === "ais.nearest.distance" ? 0 : PLACES[unit] || 0;
  // "-0.0" is only ever a rounding of nothing.
  const text = (value * to.times + to.plus).toFixed(places).replace(/^-(0(\.0+)?)$/, "$1");
  const plus = ["battery.house.current", "battery.house.power"].includes(name) && Number(text) > 0 ? "+" : "";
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
