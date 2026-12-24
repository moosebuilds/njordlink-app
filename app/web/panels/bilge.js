// The bilge: is the pump running, is the water high, and when did the pump last run.

import { h } from "../draw.js";
import { figures, read } from "../figure.js";
import { ago } from "../readings.js";

export default {
  id: "bilge",
  tab: "boat",
  size: 3,
  needs: [["bilge.pump.running"], ["bilge.high_water"]],
  likes: ["bilge.pump.last_run"],
  title: (app) => app.thing("bilge"),
  draw(app) {
    const last = read(app, "bilge.pump.last_run");
    const wrong = (id) => (app.decided[id]?.state === "alert" ? "warn" : "");
    return [
      figures(app, [
        ["bilge.pump.running", { label: "Pump", state: wrong("bilge_pump") }],
        ["bilge.high_water", { label: "High water", state: wrong("high_water") }],
      ], "tiles"),
      last && h("p.note", {}, `The pump last ran ${ago(app.now() - last.raw)}.`),
    ];
  },
};
