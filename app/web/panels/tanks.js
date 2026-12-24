// A gauge for each tank that reports.

import { h, s } from "../draw.js";
import { figure, read } from "../figure.js";

const TANKS = [
  ["tank.fuel", "fuel"], ["tank.fuel.port", "fuel"], ["tank.fuel.day", "fuel"], ["tank.fuel.starboard", "fuel"],
  ["tank.water", "water"], ["tank.waste", "waste"],
];

function gauge(level, kind) {
  const full = Math.min(100, Math.max(0, level)) * 0.56;
  return s("svg", { viewBox: "0 0 40 64", class: `tank ${kind}`, "aria-hidden": "true" },
    s("rect", { x: 1, y: 4, width: 38, height: 59, rx: 7, class: "tank-wall" }),
    s("rect", { x: 14, y: 0, width: 12, height: 3, rx: 1.5, class: "tank-cap" }),
    s("rect", { x: 3.5, y: 61.5 - full, width: 33, height: full, rx: 4, class: "tank-full" }));
}

export default {
  id: "tanks",
  tab: "boat",
  size: 4,
  needs: TANKS.map(([id]) => [`${id}.level`]),
  likes: TANKS.map(([id]) => `${id}.capacity`),
  title: () => "Tanks",
  draw(app) {
    const many = TANKS.filter(([id]) => app.readings[`${id}.level`]).length;
    return h("div", { class: many > 4 ? "tanks many" : "tanks" }, TANKS.map(([id, kind]) => {
      const level = read(app, `${id}.level`);
      const holds = read(app, `${id}.capacity`);
      return level && h("div.tank-box", { "data-id": id }, gauge(level.raw, level.old ? "old" : kind),
        figure(app, `${id}.level`, { label: app.thing(id) }),
        holds && h("p.note", { "data-id": `${id}.capacity` }, `of ${holds.value} ${holds.unit}`));
    }));
  },
};
