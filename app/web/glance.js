// The rest of the boat in a few words, on the front page. Each tile opens the page it speaks for.

import { isUp } from "./alerts.js";
import { h } from "./draw.js";
import { read } from "./figure.js";
import { doing } from "./panels/engine.js";
import { isSwitch } from "./switching.js";

const wordsOf = (now) => (now.old ? { note: now.age, state: "old" } : { state: now.raw ? "good" : "" });

function engineTile(app, side) {
  const revs = read(app, `engine.${side}.rpm`);
  if (!revs) return null;
  const label = app.thing(`engine.${side}`);
  if (revs.old) return { label, value: revs.value, note: revs.age, state: "old" };
  const now = doing(revs, read(app, `engine.${side}.coolant`));
  const stopped = now === "Stopped";
  return { label, value: now === "Warming up" ? "Warming" : now, note: stopped ? "" : `${revs.value} rpm`, state: stopped ? "" : "good" };
}

/** One tile for two engines doing the same thing. */
function engineTiles(app) {
  const [port, starboard] = ["port", "starboard"].map((side) => engineTile(app, side));
  if (!port || !starboard || port.value !== starboard.value || port.state === "old" || starboard.state === "old") {
    return [["engine-port", port], ["engine-starboard", starboard]];
  }
  const note = port.note && `${port.note.replace(" rpm", "")}, ${starboard.note}`;
  return [["engine-port", { ...port, label: "Engines", note }]];
}

function plainTile(app, name, thing) {
  const now = read(app, name);
  return now && { label: app.thing(thing), value: now.value, ...wordsOf(now) };
}

function switchTile(app) {
  const all = Object.keys(app.readings).filter(isSwitch).map((name) => read(app, name)).filter((now) => typeof now.raw === "boolean");
  const fresh = all.filter((now) => !now.old);
  if (!all.length) return null;
  if (!fresh.length) return { label: "Switches", value: "Not heard", note: all[0].age, state: "old" };
  return { label: "Switches", value: `${fresh.filter((now) => now.raw).length} on`, note: `of ${fresh.length}` };
}

function alertTile(app) {
  const up = isUp(app.decided);
  const states = Object.values(app.decided);
  if (up.length) return { label: "Alerts", value: String(up.length), note: app.alertName(up[0]), state: "warn" };
  if (states.some((now) => now.state === "cannot tell" || now.cannotTell)) return { label: "Alerts", value: "Can't tell", state: "old" };
  return { label: "Alerts", value: "None", note: states.length ? "All quiet" : "Nothing to watch" };
}

/** Tiles for what has a page of its own, or null if everything is on this one. */
export function glance(app, panels, go) {
  const page = (id) => panels.find((panel) => panel.id === id)?.tab;
  const tiles = [
    ["alerts", alertTile(app)],
    ...engineTiles(app),
    ["switches", switchTile(app)],
    ["supply", plainTile(app, "shore.connected", "shore")],
    ["supply", plainTile(app, "generator.running", "generator")],
  ].filter(([id, tile]) => tile && page(id) && page(id) !== "boat");
  if (!tiles.length) return null;
  return h("div.glance", { "data-id": "glance" }, tiles.map(([id, { label, value, note, state = "" }]) => h("button", {
    type: "button", class: `tile ${state}`, "data-id": label, onclick: () => go(page(id)),
  }, h("span.label", {}, label), h("b", {}, value), note && h("span.note", {}, note))));
}
