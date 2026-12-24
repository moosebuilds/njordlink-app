// One engine. A boat with two gets this panel twice, for port and starboard.

import { h } from "../draw.js";
import { figure, figures, read } from "../figure.js";

const PARTS = [["coolant", "Coolant"], ["oil_pressure", "Oil pressure"], ["oil_temperature", "Oil"], ["load", "Load"], ["throttle", "Throttle"],
  ["fuel_rate", "Fuel rate"], ["fuel_pressure", "Fuel pressure"], ["coolant_pressure", "Coolant pressure"], ["voltage", "Battery"],
  ["alternator_voltage", "Alternator"], ["boost", "Boost"], ["intake", "Intake air"], ["tilt", "Trim"], ["hours", "Hours"]];
const WARM = 60; // C

/** What an engine is doing, in a word, or null if its revs have gone old. */
export function doing(revs, coolant) {
  if (!revs || revs.old) return null;
  if (revs.raw < 1) return "Stopped";
  return coolant && !coolant.old && coolant.raw < WARM ? "Warming up" : "Running";
}

function engine(side) {
  const name = (part) => `engine.${side}.${part}`;
  return {
    id: `engine-${side}`,
    tab: "engine",
    size: 6,
    needs: [["rpm"], ...PARTS.map(([part]) => [part]), ["faults"]].map(([part]) => [name(part)]),
    likes: [],
    title: (app) => app.thing(`engine.${side}`),
    draw(app) {
      const state = doing(read(app, name("rpm")), read(app, name("coolant")));
      const faults = read(app, name("faults"));
      const hot = app.decided[`${side}_engine`]?.state === "alert" ? "warn" : "";
      return [
        h("div.figures.line", {}, figure(app, name("rpm"), { label: "Revs", big: true }),
          state && h("p.state", { class: `state ${state === "Stopped" ? "" : "good"}` }, state)),
        figures(app, PARTS.map(([part, label]) => [name(part), { label, state: part === "coolant" ? hot : "" }]), "tiles"),
        faults && h("p.note", {}, faults.old ? `Faults: ${faults.value}, ${faults.age}` : `Faults: ${faults.value}`),
      ];
    },
  };
}

export const port = engine("port");
export const starboard = engine("starboard");
