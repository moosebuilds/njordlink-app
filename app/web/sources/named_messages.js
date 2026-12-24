// Reads NMEA 2000 messages that arrive already translated: one object per message, with field names.
// Read-only and pure: it turns a message into app readings and never builds or sends one.
//
// Two spellings are known. Both use the key "<PGN>-<source>" or "<PGN>-<source>-<instance>", in decimal.
//   "Wind Angle": 163.46   spaced names, angles in degrees, temperatures in Celsius, pressures in bar.
//                          Viam's own boat reader sends these. It was run on made-up messages of known size
//                          on 23 December 2026 (0.3.26 and 0.3.27-rc1) to measure the units.
//   "windAngle": 2.85      joined-up names, angles in radians, temperatures in kelvin, pressures in pascals.
//                          Newer Signal K servers name the fields this way.
// Speeds are metres a second in both. The pascals come from the public CANboat database and are UNMEASURED here.

import { FLUID_TYPES, TEMP_SOURCES } from "./nmea2000.js";

const RAD_TO_DEG = 180 / Math.PI;
const MPS_TO_KN = 3600 / 1852;
const NAMED_KEY_RE = /^(\d{5,6})-\d{1,3}(?:-\d{1,3})?$/;
const ENVELOPE = new Set(["pgn", "src", "dst", "prio", "description", "timestamp", "list", "sid"]);

const FLUID_BY_NAME = {
  fuel: 0, water: 1, graywater: 2, greywater: 2, livewell: 3, oil: 4, blackwater: 5, fuelgasoline: 6, gasoline: 6,
};
const TEMP_BY_NAME = {
  seatemperature: 0, outsidetemperature: 1, insidetemperature: 2, engineroomtemperature: 3,
  maincabintemperature: 4, livewelltemperature: 5, baitwelltemperature: 6, refrigerationtemperature: 7,
  heatingsystemtemperature: 8, dewpointtemperature: 9, apparentwindchilltemperature: 10,
  theoreticalwindchilltemperature: 11, heatindextemperature: 12, freezertemperature: 13,
  exhaustgastemperature: 14, shaftsealtemperature: 15,
};
const ENGINE_BY_NAME = { singleengineordualengineport: 0, dualenginestarboard: 1 };

const squash = (text) => String(text).toLowerCase().replace(/[^a-z0-9]/g, "");
const isNumber = (v) => typeof v === "number" && Number.isFinite(v);
const round = (v, places) => Math.round(v * 10 ** places) / 10 ** places;

/** "7h24m0s" or "97:18:00" -> seconds, or null. */
function seconds(text) {
  if (typeof text !== "string") return null;
  let m = /^(\d+):(\d{1,2}):(\d{1,2}(?:\.\d+)?)$/.exec(text);
  if (!m) m = /^(?=\d)(?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?$/.exec(text);
  return m ? Number(m[1] || 0) * 3600 + Number(m[2] || 0) * 60 + Number(m[3] || 0) : null;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "24 Dec 26 10:48 -0500" -> seconds since 1970, or null. A box that has no time sends year 1. */
function stampOf(text) {
  const m = /^(\d{2}) ([A-Z][a-z]{2}) (\d{2}) (\d{2}):(\d{2}) ([+-])(\d{2})(\d{2})$/.exec(String(text ?? ""));
  if (!m || Number(m[3]) < 20 || !MONTHS.includes(m[2])) return null;
  const east = (m[6] === "-" ? -60 : 60) * (Number(m[7]) * 60 + Number(m[8]));
  return Date.UTC(2000 + Number(m[3]), MONTHS.indexOf(m[2]), Number(m[1]), Number(m[4]), Number(m[5])) / 1000 - east;
}

/** An instance is a whole number from 0 to 252, or one of the names given for it. */
function instance(value, names = {}) {
  const n = typeof value === "string" ? names[squash(value)] : value;
  return Number.isInteger(n) && n >= 0 && n <= 252 ? n : null;
}

function reader(message) {
  const fields = {};
  let joined = false;
  for (const [name, value] of Object.entries(message)) {
    fields[squash(name)] = value;
    if (!ENVELOPE.has(name) && /^[a-z]/.test(name)) joined = true;
  }
  const readings = [];
  return {
    fields,
    readings,
    joined,
    degrees(value) {
      if (!isNumber(value)) return null;
      const deg = joined ? value * RAD_TO_DEG : value;
      if (deg < 0 || deg > 360.02) return null;
      const rounded = round(deg, 2);
      return rounded >= 360 ? 0 : rounded;
    },
    kilopascals: (value) => (isNumber(value) ? value * (joined ? 0.001 : 100) : null),
    celsius: (value) => (isNumber(value) ? (joined ? value - 273.15 : value) : null),
    /** Adds one reading if the value is a number inside its range. */
    add(name, value, unit, min, max, extra = {}, places = 2) {
      if (!isNumber(value) || value < min || value > max) return;
      readings.push({ name, value: round(value, places), unit, ...extra });
    },
  };
}

const named = (n, first, second) => (n === 0 ? first : n === 1 ? second : String(n));
const scaled = (value, by) => (isNumber(value) ? value * by : null);
const north = (value) => (value === "True" || value === "Magnetic" ? value : null);

function heading(r) {
  const reference = north(r.fields.reference);
  if (reference) r.add("heading", r.degrees(r.fields.heading), "deg", 0, 360, { reference });
}

function engineRapid(r) {
  const n = instance(r.fields.instance, ENGINE_BY_NAME);
  if (n === null) return;
  const engine = `engine.${named(n, "port", "starboard")}`;
  r.add(`${engine}.rpm`, r.fields.speed, "rpm", 0, 12000);
  r.add(`${engine}.boost_pressure`, r.kilopascals(r.fields.boostpressure), "kPa", 0, 1000);
  r.add(`${engine}.tilt`, r.fields.tilttrim, "%", -100, 100);
}

const NOT_FAULTS = new Set(["preheatindicator", "neutralstartprotect"]);

/**
 * The engine's own warning lights, as two lists of 16: a name or a number for each one that's lit and 0 for the rest.
 * Viam's reader was measured on 24 December 2026. It leaves a list out when nothing in it is lit, and shows all 16 lit when
 * the engine says it doesn't know. Null when nothing's lit in what can be read and the rest isn't known.
 */
function warnings({ fields, joined }) {
  const lists = [fields.discretestatus1, fields.discretestatus2];
  const known = lists.filter((list) => Array.isArray(list) && !(list.length >= 16 && list.every(Boolean)));
  const none = joined ? 0 : lists.filter((list) => list === undefined).length;
  const lit = known.flat().filter((it) => typeof it === "string" && it && !NOT_FAULTS.has(squash(it)));
  if (lit.length) return lit.join(", ").slice(0, 200);
  return known.length && joined || known.length + none === lists.length ? "No active faults" : null;
}

function engineDynamic(r) {
  const f = r.fields;
  const n = instance(f.instance, ENGINE_BY_NAME);
  if (n === null) return;
  const engine = `engine.${named(n, "port", "starboard")}`;
  r.add(`${engine}.oil_pressure`, r.kilopascals(f.oilpressure), "kPa", 0, 2000);
  r.add(`${engine}.oil_temperature`, r.celsius(f.oiltemperature), "C", -40, 250);
  r.add(`${engine}.coolant`, r.celsius(f.temperature), "C", -40, 200);
  r.add(`${engine}.alternator_voltage`, f.alternatorpotential, "V", 0, 100);
  r.add(`${engine}.fuel_rate`, f.fuelrate, "L/h", 0, 2000);
  r.add(`${engine}.hours`, scaled(seconds(f.totalenginehours), 1 / 3600), "h", 0, 200000);
  r.add(`${engine}.coolant_pressure`, r.kilopascals(f.coolantpressure), "kPa", 0, 1000);
  r.add(`${engine}.fuel_pressure`, r.kilopascals(f.fuelpressure), "kPa", 0, 10000);
  r.add(`${engine}.load`, f.engineload, "%", 0, 125);
  r.add(`${engine}.torque`, f.enginetorque, "%", 0, 125);
  const faults = warnings(r);
  if (faults) r.readings.push({ name: `${engine}.faults`, value: faults, unit: "text" });
}

function switches(r) {
  const bank = instance(r.fields.instance);
  if (bank === null) return;
  for (let n = 1; n <= 28; n++) {
    const state = r.fields[`indicator${n}`];
    if (state === "On" || state === "Off") {
      r.readings.push({ name: `switch.${bank}.${n}`, value: state === "On", unit: "on/off" });
    }
  }
}

function tank(r) {
  const n = instance(r.fields.instance);
  const type = FLUID_TYPES[FLUID_BY_NAME[squash(r.fields.type)]];
  if (n === null || n > 14 || !type) return;
  const name = n === 0 ? `tank.${type}` : `tank.${type}.${n}`;
  r.add(`${name}.level`, r.fields.level, "%", 0, 100);
  r.add(`${name}.capacity`, r.fields.capacity, "L", 0, 1000000);
}

function batteryDetail(r) {
  const f = r.fields;
  const n = instance(f.instance);
  if (n === null || f.dctype !== "Battery") return;
  const battery = `battery.${named(n, "house", "start")}`;
  r.add(`${battery}.charge`, f.stateofcharge, "%", 0, 100);
  r.add(`${battery}.health`, f.stateofhealth, "%", 0, 100);
  r.add(`${battery}.time_remaining`, scaled(seconds(f.timeremaining), 1 / 60), "min", 0, 65532);
}

function batteryStatus(r) {
  const n = instance(r.fields.instance);
  if (n === null) return;
  const battery = `battery.${named(n, "house", "start")}`;
  r.add(`${battery}.voltage`, r.fields.voltage, "V", 0, 100);
  r.add(`${battery}.current`, r.fields.current, "A", -2000, 2000);
  r.add(`${battery}.temperature`, r.celsius(r.fields.temperature), "C", -40, 120);
}

function depth(r) {
  const below = r.fields.depth;
  if (!isNumber(below) || below < 0 || below > 12000) return;
  const offset = r.fields.offset;
  const raised = isNumber(offset) && offset > 0 && offset <= 20;
  r.add("depth", raised ? below + offset : below, "m", 0, 12020, {}, 3);
  r.readings.push({ name: "depth.reference", value: raised ? "below surface" : "below transducer", unit: "text" });
}

function position(r) {
  r.add("position.latitude", r.fields.latitude, "deg", -90, 90, {}, 9);
  r.add("position.longitude", r.fields.longitude, "deg", -180, 180, {}, 9);
}

function course(r) {
  const reference = north(r.fields.cogreference);
  if (reference) r.add("course", r.degrees(r.fields.cog), "deg", 0, 360, { reference });
  r.add("speed", scaled(r.fields.sog, MPS_TO_KN), "kn", 0, 100);
}

function aisId(r) {
  const mmsi = r.fields.userid;
  if (!Number.isInteger(mmsi) || mmsi < 1 || mmsi > 999999999) return false;
  r.readings.push({ name: "ais.target.mmsi", value: mmsi, unit: "" });
  return true;
}

function aisPosition(r) {
  const { latitude, longitude } = r.fields;
  if (!isNumber(latitude) || Math.abs(latitude) > 90 || !isNumber(longitude) || Math.abs(longitude) > 180) return;
  if (!aisId(r)) return;
  r.add("ais.target.latitude", latitude, "deg", -90, 90, {}, 9);
  r.add("ais.target.longitude", longitude, "deg", -180, 180, {}, 9);
  r.add("ais.target.course", r.degrees(r.fields.cog), "deg", 0, 360);
  r.add("ais.target.speed", scaled(r.fields.sog, MPS_TO_KN), "kn", 0, 100);
}

function aisName(r) {
  const text = typeof r.fields.name === "string" ? r.fields.name.split("@")[0].trim() : "";
  if (!text || text.length > 20 || !/^[\x20-\x7e]+$/.test(text) || !aisId(r)) return;
  r.readings.push({ name: "ais.target.name", value: text, unit: "text" });
}

const WIND = {
  apparent: ["wind.speed", "wind.angle"],
  truegroundreferencedtonorth: ["wind.true.speed", "wind.direction"],
  magneticgroundreferencedtomagneticnorth: ["wind.magnetic.speed", "wind.magnetic.angle"],
  trueboatreferenced: ["wind.true.speed", "wind.true.angle"],
  truewaterreferenced: ["wind.true.speed", "wind.true.angle"],
};

function wind(r) {
  const names = WIND[squash(r.fields.reference)];
  if (!names) return;
  r.add(names[0], scaled(r.fields.windspeed, MPS_TO_KN), "kn", 0, 150);
  r.add(names[1], r.degrees(r.fields.windangle), "deg", 0, 360);
}

function temperature(r) {
  const n = instance(r.fields.instance);
  const source = TEMP_SOURCES[TEMP_BY_NAME[squash(r.fields.source)]];
  if (n === null || !source) return;
  const name = n === 0 ? source.name : `${source.name}.${n}`;
  r.add(`${name}.temperature`, r.celsius(r.fields.actualtemperature ?? r.fields.temperature), "C", source.min, source.max);
}

const READERS = {
  127250: heading,
  127488: engineRapid,
  127489: engineDynamic,
  127501: switches,
  127505: tank,
  127506: batteryDetail,
  127508: batteryStatus,
  128267: depth,
  129025: position,
  129026: course,
  129029: position,
  129038: aisPosition,
  129039: aisPosition,
  129794: aisName,
  129809: aisName,
  130306: wind,
  130312: temperature,
  130316: temperature,
};

/** True when a reply's entry is a translated message, whatever it says. */
export function isNamedMessage(key, value) {
  return NAMED_KEY_RE.test(key) && value !== null && typeof value === "object" && !Array.isArray(value) && "pgn" in value;
}

/** The message as text, the same whatever order its fields came in. */
const inOneOrder = (message) => JSON.stringify(message, (_, it) =>
  it && typeof it === "object" && !Array.isArray(it) ? Object.fromEntries(Object.entries(it).sort(([a], [b]) => (a < b ? -1 : 1))) : it);

/**
 * Read one translated message. Never throws.
 * `stamp` is the real time it carries (to the minute), in seconds, or null.
 * `raw` changes whenever the message does, and not when a box sends the same fields in another order, as it does each time.
 */
export function readNamedMessage(key, message) {
  const pgn = Number(message.pgn);
  const none = { pgn, readings: [], stamp: null, raw: "" };
  if (Number(NAMED_KEY_RE.exec(key)[1]) !== pgn) return { ...none, ok: false, reason: "pgnMismatch" };
  const read = READERS[pgn];
  if (!read) return { ...none, ok: false, reason: "unknownPgn", stamp: stampOf(message.timestamp) };
  const r = reader(message);
  read(r);
  return {
    ok: true, reason: null, pgn, readings: r.readings,
    stamp: stampOf(message.timestamp),
    raw: inOneOrder(message),
  };
}
