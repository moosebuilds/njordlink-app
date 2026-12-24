// Decides which alerts are up, from the readings and the owner's settings. Nothing else goes in,
// and nothing here touches the page, so the same file can run on the box.
//
// An old reading never raises an alert and never clears one. It says it can't tell.

import { ageOf, ago, isOld, metresBetween, words } from "./readings.js";

const below = (thing, name, label, limit) => ({
  thing, label, limit, unit: name, sense: "below", names: [name], wrong: (value, max) => value < max,
});
const above = (thing, name, label, limit) => ({
  thing, label, limit, unit: name, sense: "above", names: [name], wrong: (value, max) => value > max,
});

const NO_FAULTS = /^no (active )?faults$/i;
const faults = (thing) => ({ thing, label: "warning", limit: 0, names: [`${thing}.faults`], wrong: (value) => !NO_FAULTS.test(value) });

// `label` follows what the owner calls the thing: "House battery volts". `alone` is used by itself.
export const ALERTS = {
  battery_volts: below("battery.house", "battery.house.voltage", "volts", 12),
  battery_charge: below("battery.house", "battery.house.charge", "charge", 40),
  bilge_pump: {
    thing: "bilge", label: "pump running", limit: 10, unit: "minutes", sense: "for longer than",
    names: ["bilge.pump.running"],
  },
  high_water: {
    thing: "bilge", label: "high water", limit: 0, names: ["bilge.high_water"], wrong: (value) => value,
  },
  port_engine: above("engine.port", "engine.port.coolant", "temperature", 95),
  starboard_engine: above("engine.starboard", "engine.starboard.coolant", "temperature", 95),
  port_warning: faults("engine.port"),
  starboard_warning: faults("engine.starboard"),
  depth: { ...below("depth", "depth", "Depth", 2), alone: true },
  anchor: { thing: "gps", label: "AnchorSafe", alone: true, limit: 0, names: ["position.latitude", "position.longitude"] },
};

/** One alert against fresh readings: {wrong, words, since}. */
function look(id, alert, limit, rows, settings, before) {
  const [first] = rows;
  if (id === "anchor") {
    const here = { latitude: rows[0].value, longitude: rows[1].value };
    const { metres } = metresBetween(settings.anchor, here);
    const far = words("ais.nearest.distance", metres, settings.units);
    const circle = words("ais.nearest.distance", settings.anchor.radius, settings.units);
    return { wrong: metres > settings.anchor.radius, words: `${far} from the anchor. The circle is ${circle}.` };
  }
  if (id === "bilge_pump") {
    if (!first.value) return { wrong: false, words: "Off" };
    const since = before?.since ?? first.at;
    const minutes = Math.floor((first.at - since) / 60);
    return { wrong: first.at - since > limit * 60, since, words: `Running for ${minutes} min` };
  }
  if (id === "high_water") return { wrong: first.value, words: first.value ? "High water" : "No high water" };
  if (id.endsWith("_warning")) return { wrong: alert.wrong(first.value), words: String(first.value) };
  return { wrong: alert.wrong(first.value, limit), words: words(alert.names[0], first.value, settings.units) };
}

/**
 * readings: the store. settings: from settings.js. before: what this returned last time.
 * Returns {id: {state: "quiet" | "alert" | "off" | "cannot tell", words, since}} for every
 * alert this boat has the readings for. "alert" with cannotTell set is one whose reading went old.
 */
export function decide(readings, settings, before, now) {
  const out = {};
  for (const [id, alert] of Object.entries(ALERTS)) {
    const rows = alert.names.map((name) => readings[name]);
    if (rows.some((row) => !row) || (id === "anchor" && !settings.anchor)) continue;
    const { on, limit } = settings.alerts[id];
    const last = before?.[id];
    if (!on) {
      out[id] = { state: "off", words: "Turned off" };
    } else if (alert.names.some((name, i) => isOld(name, rows[i], now))) {
      const age = ago(Math.max(...rows.map((row) => ageOf(row, now))));
      const was = last?.state === "alert";
      out[id] = {
        state: was ? "alert" : "cannot tell",
        cannotTell: true,
        since: last?.since,
        last: last?.last ?? last?.words,
        words: was ? `Can't tell if it has cleared. ${last.last ?? last.words}, ${age}.` : `Can't tell. Last reading ${age}.`,
      };
    } else {
      const found = look(id, alert, limit, rows, settings, last);
      out[id] = { state: found.wrong ? "alert" : "quiet", words: found.words, since: found.since };
    }
  }
  return out;
}

export const isUp = (decided) => Object.keys(decided).filter((id) => decided[id].state === "alert");
