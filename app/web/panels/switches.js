// What digital switching says is on. Words, not switches: this app only reads.

import { h } from "../draw.js";
import { isOn, read } from "../figure.js";
import { labelOf } from "../readings.js";

const NAMES = ["cockpit_light", "courtesy_lights", "fridges", "fresh_water_pump", "cabin_lights"].map((part) => `switch.${part}`);

export default {
  id: "switches",
  tab: "boat",
  size: 5,
  needs: NAMES.map((name) => [name]),
  likes: [],
  title: (app) => (app.thing("switches") === "Switches" ? "What's on" : app.thing("switches")),
  draw(app) {
    return h("dl.pairs", {}, NAMES.map((name) => {
      const now = read(app, name);
      return now && h("div", { "data-id": name }, h("dt", {}, labelOf(name)),
        h("dd", { class: now.old ? "old" : isOn(app, name) ? "good" : "" }, now.old ? `${now.value}, ${now.age}` : now.value));
    }));
  },
};
