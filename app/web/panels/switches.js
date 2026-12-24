// What's switched on, with a control for each one the owner lets this app switch. Words for the rest.

import { h } from "../draw.js";
import { isOn, read } from "../figure.js";
import { isPower, labelOf, TABLE } from "../readings.js";
import { isSwitch, switchesIn, switchName } from "../switching.js";

const powerOf = (name) => name.replace("switch.", "power.");

/** What goes through something that reports its power and has no switch of its own. */
function powerRow(app, name) {
  const now = read(app, name);
  return h("div", { "data-id": name }, h("dt", {}, labelOf(name)),
    h("dd", { class: now.old ? "old" : "" }, `${now.value} ${now.unit}${now.old ? `, ${now.age}` : ""}`));
}

function row(app, name, quiet) {
  const now = read(app, name);
  const label = switchName(app, name);
  if (now.raw === null) {
    const { trouble } = app.readings[name];
    return h("div", { "data-id": name }, h("dt", {}, label), h("dd.old", {}, now.value),
      h("dd.note", {}, `${trouble[0].toUpperCase()}${trouble.slice(1)}${/[.!?]$/.test(trouble) ? "" : "."}`));
  }
  const watts = read(app, powerOf(name));
  const note = app.switches?.note(name);
  const words = now.old ? `${now.value}, ${now.age}` : now.value;
  const control = app.switches && !app.switches.wordsOnly(name);
  return h("div", { "data-id": name },
    h("dt", {}, label, watts && h("small", { class: watts.old ? "old" : "", "data-id": powerOf(name) }, `${watts.value} ${watts.unit}`)),
    control
      ? h("dd", {}, h("button.switch", {
        type: "button", role: "switch", "aria-checked": String(now.raw), "aria-label": label, "aria-busy": app.switches.waiting(name) && "true",
        disabled: now.old || quiet, onclick: () => app.switches.press(name),
      }, h("span", {}, words), h("span.knob")))
      : h("dd", { class: now.old ? "old" : isOn(app, name) ? "good" : "" }, words),
    note && h("dd.note", { "aria-live": "polite" }, note));
}

const LIGHT = /light|lamp|\bleds?\b/i;

/** Lights together, then the rest, each with how many are on. A handful needs no headings. */
function groups(app, names, quiet) {
  const lights = names.filter((name) => LIGHT.test(switchName(app, name)));
  const rest = names.filter((name) => !lights.includes(name));
  const list = (some) => h("dl.pairs.presses", {}, some.map((name) => row(app, name, quiet)));
  if (names.length < 5 || !lights.length || !rest.length) return names.length ? [list(names)] : [];
  return [["Lights", lights], ["On board", rest]].map(([label, some]) => h("section", { "data-id": label },
    h("header.group", {}, h("h3", {}, label), h("span.note", {}, `${some.filter((name) => isOn(app, name)).length} of ${some.length} on`)), list(some)));
}

/** Why some of them can't be pressed, once for the panel. */
function reasons(app, names, quiet) {
  if (!app.switches) return [];
  const why = new Set(names.map(app.switches.wordsOnly));
  const say = (words) => h("p.note", {}, words);
  return [
    why.has("off") && say("To switch these from here, turn that on in Settings."),
    quiet && why.has("") && say("She isn't answering, so these can't be pressed."),
    !quiet && why.has("") && names.some((name) => read(app, name).old) && say("One that hasn't been heard from can't be pressed."),
    why.has("unnamed") && say("Give a numbered switch its name in Settings and you can press it."),
    why.has("cannot") && say("This box can't switch those."),
    why.has("never") && say("This app never works steering, engines, generators, windlasses, thrusters or gas."),
  ];
}

export default {
  id: "switches",
  tab: "switches",
  size: 5,
  needs: Object.keys(TABLE).filter(isSwitch).map((name) => [name]),
  starts: ["switch.", "power."],
  likes: [],
  title: (app) => (app.thing("switches") === "Switches" ? "What's on" : app.thing("switches")),
  draw(app) {
    const names = switchesIn(app.readings);
    const alone = Object.keys(app.readings).filter((name) => isPower(name) && !names.some((one) => powerOf(one) === name)).sort();
    const quiet = app.quiet();
    return [
      ...groups(app, names, quiet),
      alone.length > 0 && h("dl.pairs", {}, alone.map((name) => powerRow(app, name))),
      ...reasons(app, names.filter((name) => app.readings[name].value !== null), quiet),
    ];
  },
};
