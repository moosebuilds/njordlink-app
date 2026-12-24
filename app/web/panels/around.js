// Around her: the depth, the wind and the nearest boat sending AIS.

import { h, s } from "../draw.js";
import { figure, figures, read } from "../figure.js";
import { compass } from "../readings.js";

const DEPTHS = { "below surface": "Depth from the surface", "below transducer": "Depth from the sounder" };

/** The wind as an arrow blowing across a bow-up boat. */
function windPicture(app) {
  const angle = read(app, "wind.angle");
  if (!angle || angle.old) return null;
  const side = angle.raw % 360 > 180 ? "port" : "starboard";
  const off = Math.round(angle.raw % 360 > 180 ? 360 - (angle.raw % 360) : angle.raw % 360);
  return h("div.wind", {},
    s("svg", { viewBox: "0 0 80 80", class: "wind-picture", "aria-hidden": "true" },
      s("circle", { cx: 40, cy: 40, r: 34, class: "wind-ring" }),
      s("path", { d: "M40 18C50 30 50 46 47 58H33C30 46 30 30 40 18Z", class: "hull" }),
      s("path", { d: "M40 1V16M34 9L40 17L46 9", class: "wind-arrow", transform: `rotate(${Math.round(angle.raw)} 40 40)` })),
    h("p.note", {}, `${off}° off the ${side} bow`));
}

function ais(app) {
  const name = read(app, "ais.nearest.name");
  const far = figure(app, "ais.nearest.distance", { label: name ? name.value : "Nearest boat sending AIS" });
  if (!far) return name && h("p.note", {}, `Nearest boat sending AIS: ${name.value}`);
  return h("div.figures.line", {}, far, name && h("p.note", {}, "The nearest boat sending AIS"));
}

export default {
  id: "around",
  tab: "boat",
  size: 4,
  needs: [["depth"], ["water.temperature"], ["wind.speed"], ["wind.true.speed"], ["wind.direction"], ["wind.angle"],
    ["ais.nearest.distance"], ["ais.nearest.name"]],
  likes: ["wind.gust", "depth.reference"],
  title: () => "Around her",
  draw(app) {
    const from = read(app, "wind.direction");
    const wind = from && !from.old ? `${app.thing("wind") === "Wind instrument" ? "Wind" : app.thing("wind")}, ${compass(from.raw)}` : "Wind";
    return [
      figures(app, [
        ["depth", { label: DEPTHS[read(app, "depth.reference")?.value] || "Depth", state: app.decided.depth?.state === "alert" ? "warn" : "" }],
        ["wind.speed", { label: wind }],
        !read(app, "wind.speed") && ["wind.true.speed", { label: wind.replace("Wind", "True wind") }],
        ["wind.gust", { label: "Gusts" }],
        ["water.temperature", { label: "Water" }],
      ].filter(Boolean), "tiles"),
      windPicture(app),
      ais(app),
    ];
  },
};
