// Solar: what it's making, what it has made today, and the shape of the last 24 hours.

import { chart } from "../chart.js";
import { h } from "../draw.js";
import { figures, read } from "../figure.js";

export default {
  id: "solar",
  tab: "power",
  size: 6,
  needs: [["solar.power"]],
  likes: ["solar.today"],
  title: (app) => app.thing("solar"),
  draw(app) {
    const points = app.history("solar.power", 24);
    return [
      figures(app, [
        ["solar.power", { label: "Now", state: read(app, "solar.power").raw > 0 ? "good" : "" }],
        ["solar.today", { label: "Today" }],
      ], "tiles"),
      points ? chart("solar.power", points, 24, app.now(), app.settings.units) : h("p.note", {}, "Looking."),
    ];
  },
};
