// Settings, "What this app shows": a row for each thing found, with its name, whether it shows and
// its alerts, then what isn't on the network, the units and starting again.

import { ALERTS } from "./alerts.js";
import { h, openSheet } from "./draw.js";
import { foundThings, KIT, nameOf } from "./kit.js";
import { inUnits, labelOf, TABLE } from "./readings.js";
import { givenName, isUnnamed, switchesIn, switchName } from "./switching.js";

/** How a limit is shown in the owner's units. */
const unitOf = (alert, units) => (alert.unit === "minutes" ? { times: 1, plus: 0, unit: "minutes" } : inUnits(TABLE[alert.unit][0], units));

function alertRow(app, id, change) {
  const alert = ALERTS[id];
  const mine = app.settings.alerts[id];
  const label = app.alertName(id);
  const to = alert.unit && unitOf(alert, app.settings.units);
  return h("div.alert-row", { "data-id": id },
    h("label.tick", {}, h("input", {
      type: "checkbox", checked: mine.on, onchange: (event) => { const on = event.currentTarget.checked; change(() => { mine.on = on; }); },
    }), h("span", {}, to ? `Alert me: ${label} ${alert.sense}` : `Alert me: ${label}${id === "anchor" ? ", outside the circle" : ""}`)),
    to && h("span.limit", {}, h("input", {
      type: "number", step: "any", inputmode: "decimal", "aria-label": `${label} ${alert.sense}, ${to.unit}`,
      value: String(Number((mine.limit * to.times + to.plus).toFixed(2))),
      onchange: (event) => {
        const typed = event.currentTarget.valueAsNumber;
        change(() => { if (Number.isFinite(typed)) mine.limit = (typed - to.plus) / to.times; });
      },
    }), h("span", {}, to.unit)));
}

function thingRow(app, thing, change) {
  const { settings } = app;
  const name = app.thing(thing.id);
  const rename = (event) => {
    const typed = event.currentTarget.value.trim();
    change(() => {
      delete settings.names[thing.id];
      if (typed && typed !== nameOf(thing.id, settings, app.seen)) settings.names[thing.id] = typed;
    });
  };
  const show = (event) => {
    const on = event.currentTarget.checked;
    change(() => { if (on) delete settings.hidden[thing.id]; else settings.hidden[thing.id] = true; });
  };
  const alerts = Object.keys(ALERTS).filter((id) => ALERTS[id].thing === thing.id && ALERTS[id].names.every((one) => app.seen[one]));
  return h("li.thing", { "data-id": thing.id },
    h("div.thing-top", {},
      h("input", { type: "text", maxlength: 30, value: name, "aria-label": `Name for ${thing.label}`, autocomplete: "off", onchange: rename }),
      h("label.tick", {}, h("input", { type: "checkbox", checked: !settings.hidden[thing.id], "aria-label": `Show ${name}`, onchange: show }), h("span", {}, "Show"))),
    alerts.map((id) => alertRow(app, id, change)));
}

/** A switch's name and whether to ask before it's pressed. A numbered one shows its number until the owner names it. */
function switchRow(app, name, change) {
  const { settings, switches } = app;
  const given = givenName(app, name);
  return h("li.thing", { "data-id": name }, h("div.thing-top", {},
    h("input", {
      type: "text", maxlength: 30, value: isUnnamed(app, name) ? "" : switchName(app, name), placeholder: labelOf(name), "aria-label": `Name for ${labelOf(name)}`, autocomplete: "off",
      onchange: (event) => {
        const typed = event.currentTarget.value.trim();
        change(() => { delete settings.names[name]; if (typed && typed !== given) settings.names[name] = typed; });
      },
    }),
    settings.switching && h("label.tick", {}, h("input", {
      type: "checkbox", checked: switches.asksFirst(name), "aria-label": `Ask me first: ${switchName(app, name)}`,
      onchange: (event) => { const on = event.currentTarget.checked; change(() => { settings.askFirst[name] = on; }); },
    }), h("span", {}, "Ask me first"))));
}

function switching(app, change) {
  const names = switchesIn(app.seen);
  if (!app.switches || !names.length) return [];
  return [
    h("h3", {}, "Switching"),
    h("label.tick", {}, h("input", {
      type: "checkbox", checked: app.settings.switching,
      onchange: (event) => { const on = event.currentTarget.checked; change(() => { app.settings.switching = on; }); },
    }), h("span", {}, "Let this app switch things")),
    h("p.note", {}, "Anyone holding this app can then switch what's listed here. A numbered switch can't be pressed until you name it, so leave steering, engines, generators, windlasses, thrusters and gas without a name."),
    h("ul.things", { "data-id": "switching" }, names.map((name) => switchRow(app, name, change))),
  ];
}

export function openSettings(app) {
  let sure = false;
  let sheet = null;
  const change = (act) => { act(); app.save(); sheet.redraw(); };
  const choice = (label, kind, value) => h("button.pill", {
    type: "button", "aria-pressed": String(app.settings.units[kind] === value),
    onclick: () => change(() => { app.settings.units[kind] = value; }),
  }, label);
  const ask = (answer) => () => { sure = answer; sheet.redraw(); };
  sheet = openSheet("What this app shows", () => {
    const missing = KIT.filter((kind) => !foundThings(kind, app.seen).length);
    return [
      h("label.field", {}, h("span", {}, "Boat's name"), h("input", {
        type: "text", maxlength: 40, autocomplete: "off", value: app.boatName(),
        onchange: (event) => { const typed = event.currentTarget.value.trim(); change(() => { app.settings.boatName = typed; }); },
      })),
      h("h3", {}, "On your network"),
      h("ul.things", {}, KIT.flatMap((kind) => foundThings(kind, app.seen)).map((thing) => thingRow(app, thing, change))),
      h("p.note", {}, "Hiding something leaves its alerts on. This page looks only while it's open. It can't warn you once it's closed."),
      ...switching(app, change),
      missing.length > 0 && h("h3", {}, "Not on your network"),
      missing.length > 0 && h("dl.missing", {}, missing.map((kind) => h("div", { "data-id": kind.label }, h("dt", {}, kind.label), h("dd", {}, kind.adds)))),
      h("h3", {}, "Units"),
      h("div.pills", {}, choice("Metres", "length", "m"), choice("Feet", "length", "ft")),
      h("div.pills", {}, choice("Celsius", "temperature", "C"), choice("Fahrenheit", "temperature", "F")),
      h("p.note", {}, "Speeds are in knots. All of this is kept in this browser and goes nowhere else."),
      h("h3", {}, "Start again"),
      sure
        ? h("div.pills", { "data-id": "sure" }, h("button.pill.danger", { type: "button", onclick: () => app.startAgain() }, "Yes, clear it all"),
          h("button.pill", { type: "button", onclick: ask(false) }, "Keep it"))
        : h("div.pills", { "data-id": "ask" }, h("button.pill", { type: "button", onclick: ask(true) }, "Clear every name, alert and panel")),
    ];
  });
}
