// The house battery over the last 24 hours. Drag along the line to read it.

import { chart } from "../chart.js";
import { h } from "../draw.js";

const pick = (app) => ["battery.house.charge", "battery.house.voltage"].find((name) => app.readings[name]);

export default {
  id: "battery-day",
  tab: "power",
  size: 6,
  needs: [["battery.house.charge"], ["battery.house.voltage"]],
  likes: [],
  title: (app) => `${app.thing("battery.house")}, last 24 hours`,
  draw(app) {
    const points = app.history(pick(app), 24);
    return points ? chart(pick(app), points, 24, app.now(), app.settings.units) : h("p.note", {}, "Looking.");
  },
};
