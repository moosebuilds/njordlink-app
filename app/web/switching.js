// Switching things aboard: what may be pressed, what has been asked, and what the boat said back.
// A switch shows only what the boat last said. Asking changes nothing on the page but the words beside it.

import { h, openSheet, toast } from "./draw.js";
import { isNamedSwitch, isNumberedSwitch, isOld, labelOf, TABLE } from "./readings.js";

const WAIT = 10; // seconds for a reading that agrees
// This app never works these, whatever sends them. A name is all it can go by, so Settings says to leave them unnamed.
const NEVER = /windlass|anchor winch|thruster|auto ?pilot|auto ?helm|steering|rudder|ignition|starter|\bengines?\b(?! (room|bay|space|hatch|compartment|box|light|fan|blower|cover)s?\b)|\b(generator|genset|gen ?start)\b(?! (room|bay|space|light|fan|blower)s?\b)|\b(gas|lpg|propane)\b/i;

export const isSwitch = (name) => isNumberedSwitch(name) || isNamedSwitch(name);

/** The ones the app has names for, then a program's own, then the numbered ones in order. */
export function switchesIn(readings) {
  const listed = Object.keys(TABLE);
  const place = (name) => {
    const [, bank, n] = name.split(".").map(Number);
    return isNumberedSwitch(name) ? 1e6 + bank * 100 + n : listed.includes(name) ? listed.indexOf(name) : 1e5;
  };
  return Object.keys(readings).filter(isSwitch).sort((a, b) => place(a) - place(b) || a.localeCompare(b));
}

/** What a switch is called before the owner says: the boat's own name for it, or its number. */
export const givenName = (app, name) => app.source.switchNames?.[name] || app.seen[name]?.label || labelOf(name);
export const switchName = (app, name) => app.settings.names[name] || givenName(app, name);
/** Nobody has said what this one is. */
export const isUnnamed = (app, name) => isNumberedSwitch(name) && !app.settings.names[name] && !app.source.switchNames?.[name];

/** The switches of a source that can be asked, or null for one that only tells. */
export function makeSwitches(app) {
  const { source } = app;
  if (typeof source.ask !== "function") return null;
  const presses = {}; // name -> { want, at, failed }

  const waiting = (name) => Boolean(presses[name] && !presses[name].failed && app.now() - presses[name].at < WAIT);

  const switches = {
    asksFirst: (name) => app.settings.askFirst[name] ?? !source.pretend,

    /** Why this one is only words, or "" if it has a control. */
    wordsOnly(name) {
      if (source.canAsk && !source.canAsk(name)) return "cannot";
      if ([labelOf(name), givenName(app, name), switchName(app, name)].some((words) => NEVER.test(words))) return "never";
      if (!app.settings.switching) return "off";
      return isUnnamed(app, name) ? "unnamed" : "";
    },

    /** What to say beside a switch about its last press, or "". */
    note(name) {
      const press = presses[name];
      if (!press) return "";
      if (press.failed) return "That didn't get to her.";
      return waiting(name) ? "Asking her" : "No answer. Check it before you press again.";
    },
    waiting,

    /** The owner pressed it. */
    press(name) {
      if (waiting(name) || typeof app.readings[name]?.value !== "boolean") return;
      const want = !app.readings[name].value;
      if (!switches.asksFirst(name)) send(name, want);
      else {
        const sheet = openSheet(switchName(app, name), () => [
          h("p", {}, `She says it's ${want ? "off" : "on"} now.`),
          h("button.main", { type: "button", onclick: () => { sheet.close(); send(name, want); } }, want ? "Turn it on" : "Turn it off"),
        ]);
      }
    },

    /** Readings have just arrived. One that agrees settles a press, and nothing else does. */
    heard(arrived) {
      for (const [name, { want }] of Object.entries(presses)) {
        const now = app.seen[name];
        if (Object.hasOwn(arrived, name) && now?.value === want && !isOld(name, now, app.now())) delete presses[name];
      }
    },
  };

  /** The one place an order leaves from. Things may have changed while a question was up, so it looks again. */
  function send(name, want) {
    const now = app.readings[name];
    if (waiting(name) || now?.value === want) return;
    if (typeof now?.value !== "boolean" || switches.wordsOnly(name) || app.quiet() || isOld(name, now, app.now())) {
      toast("It can't be switched just now, so nothing was sent.");
      return;
    }
    const press = presses[name] = { want, at: app.now(), failed: false };
    Promise.resolve().then(() => source.ask(name, want)).catch(() => { press.failed = true; app.render(); });
    app.render();
  }
  return switches;
}
