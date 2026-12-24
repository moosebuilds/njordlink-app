// What the owner has chosen, kept in this browser and nowhere else, one set for each boat.
// Rubbish in storage is dropped piece by piece. Without storage the app runs on defaults.

import { ALERTS } from "./alerts.js";
import { isNumber } from "./readings.js";

const PREFIX = "njordlink-app.";
export const MOST_PANELS = 12;
export const LARGEST_PANEL = 200 * 1024; // bytes
export const CIRCLE = { smallest: 10, start: 40, largest: 200 }; // metres

const isObject = (x) => !!x && typeof x === "object" && !Array.isArray(x);
const text = (x, most) => (typeof x === "string" ? x.trim().slice(0, most) : "");

function anchorFrom(raw) {
  if (!isObject(raw) || !isNumber(raw.latitude) || !isNumber(raw.longitude)) return null;
  const radius = isNumber(raw.radius) ? raw.radius : CIRCLE.start;
  return {
    latitude: raw.latitude,
    longitude: raw.longitude,
    radius: Math.min(CIRCLE.largest, Math.max(CIRCLE.smallest, radius)),
  };
}

/** Any value at all in, a complete set of settings out. `boat` may bring its own anchor. */
export function tidy(raw, boat = {}) {
  const from = isObject(raw) ? raw : {};
  const pairs = (x) => Object.entries(isObject(x) ? x : {});
  const alerts = {};
  for (const [id, alert] of Object.entries(ALERTS)) {
    const mine = isObject(from.alerts) && isObject(from.alerts[id]) ? from.alerts[id] : {};
    alerts[id] = {
      on: typeof mine.on === "boolean" ? mine.on : true,
      limit: isNumber(mine.limit) ? mine.limit : alert.limit,
    };
  }
  return {
    ready: from.ready === true,
    boatName: text(from.boatName, 40),
    hidden: Object.fromEntries(pairs(from.hidden).filter(([, on]) => on === true)),
    names: Object.fromEntries(pairs(from.names).map(([id, x]) => [id, text(x, 30)]).filter(([, x]) => x)),
    units: {
      length: from.units?.length === "ft" ? "ft" : "m",
      temperature: from.units?.temperature === "F" ? "F" : "C",
    },
    alerts,
    // On a real boat the owner has to turn this on. `askFirst` holds only what they changed for a switch.
    switching: typeof from.switching === "boolean" ? from.switching : boat.pretend === true,
    askFirst: Object.fromEntries(pairs(from.askFirst).filter(([, on]) => typeof on === "boolean")),
    anchor: "anchor" in from ? anchorFrom(from.anchor) : anchorFrom(boat.anchor),
  };
}

function panelsFrom(raw) {
  return (Array.isArray(raw) ? raw : [])
    .filter((p) => isObject(p) && typeof p.html === "string" && p.html.length <= LARGEST_PANEL)
    .slice(0, MOST_PANELS)
    .map((p, i) => ({
      id: text(p.id, 40) || `panel-${i}`,
      title: text(p.title, 60) || "My panel",
      html: p.html,
      message: typeof p.message === "string" ? p.message : "",
      seesPosition: p.seesPosition === true,
    }));
}

/** Reads and writes one boat's settings. `works` turns false the first time storage lets us down. */
export function openSettings(boat) {
  const key = PREFIX + boat.id;
  const book = {
    works: true,
    settings: tidy(null, boat),
    panels: [],
    save: () => write(key, book.settings),
    savePanels: () => write(`${key}.panels`, book.panels),
    /** A note that outlives a crash: which panel was starting when the page went. */
    starting(id) {
      try {
        if (id === undefined) return localStorage.getItem(`${key}.starting`);
        if (id) localStorage.setItem(`${key}.starting`, id);
        else localStorage.removeItem(`${key}.starting`);
      } catch { /* the panel still runs, only without the note */ }
      return null;
    },
    forgetEverything() {
      try {
        Object.keys(localStorage).filter((k) => k.startsWith(PREFIX)).forEach((k) => localStorage.removeItem(k));
      } catch { book.works = false; }
      book.settings = tidy(null, boat);
      book.panels = [];
    },
  };
  function write(where, value) {
    try {
      localStorage.setItem(where, JSON.stringify(value));
      return true;
    } catch {
      book.works = false;
      return false;
    }
  }
  function read(where) {
    try {
      return JSON.parse(localStorage.getItem(where));
    } catch {
      book.works = false;
      return null;
    }
  }
  book.settings = tidy(read(key), boat);
  book.panels = panelsFrom(read(`${key}.panels`));
  return book;
}
