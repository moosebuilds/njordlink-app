// A figure as every panel draws it: its label, the value, and how old it is if it has gone old.
// Returns null when the reading has never arrived, so a panel leaves no gap and no dash.

import { openHistory } from "./chart.js";
import { h } from "./draw.js";
import { ago, ageOf, isFigure, isOld, labelOf, show, words } from "./readings.js";

/** null, or {value, unit, reference?, old, age} for a reading. */
export function read(app, name) {
  const reading = app.readings[name];
  if (!reading) return null;
  const now = app.now();
  return {
    ...show(name, reading.value, app.settings.units),
    ...(reading.reference ? { reference: reading.reference } : {}),
    raw: reading.value,
    old: isOld(name, reading, now),
    age: ago(ageOf(reading, now)),
  };
}

export function figure(app, name, { label = labelOf(name), big = false, state = "" } = {}) {
  const now = read(app, name);
  if (!now) return null;
  const suffix = [now.unit, now.reference].filter(Boolean).join(" ");
  const parts = [
    h("span.label", {}, label),
    h("span.value", {}, h("b", {}, now.value), suffix && h("small", {}, ` ${suffix}`)),
    now.old && h("span.age", {}, now.age),
  ];
  const kind = `figure${big ? " big" : ""}${now.old ? " old" : ""}${state && !now.old ? ` ${state}` : ""}`;
  if (!isFigure(name)) return h("div", { class: kind, "data-id": name }, parts);
  const spoken = `${words(name, now.raw, app.settings.units)}${now.reference ? ` ${now.reference}` : ""}`;
  return h("button", {
    type: "button", class: kind, "data-id": name, onclick: () => openHistory(name, app),
    "aria-label": `${label}: ${spoken}${now.old ? `, ${now.age}` : ""}. Show its history.`,
  }, parts);
}

/** A row of figures, or null if none of them is there. An entry is [name, options], one already drawn, or nothing. */
export function figures(app, list, kind = "") {
  const drawn = list.map((entry) => (Array.isArray(entry) ? figure(app, ...entry) : entry)).filter(Boolean);
  return drawn.length ? h("div", { class: `figures ${kind}`.trim() }, drawn) : null;
}

/** Is it on, by a reading that is still fresh? */
export const isOn = (app, name) => app.readings[name]?.value === true && !read(app, name).old;
