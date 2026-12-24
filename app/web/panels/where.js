// Where she is, drawn from her own GPS with no map, and AnchorSafe: a circle round the anchor.
// Drag the handle on the circle to size it.

import { h, s } from "../draw.js";
import { figure, read } from "../figure.js";
import { metresBetween, words } from "../readings.js";
import { CIRCLE } from "../settings.js";

const SIZE = 300;
const MIDDLE = SIZE / 2;
let held = null; // the scale, kept still while the handle is being dragged

function degrees(value, positive, negative) {
  const whole = Math.floor(Math.abs(value));
  return `${whole}° ${((Math.abs(value) - whole) * 60).toFixed(3)}′ ${value < 0 ? negative : positive}`;
}

const metres = (app, value) => words("ais.nearest.distance", value, app.settings.units);

function resize(app, radius) {
  app.settings.anchor.radius = Math.round(Math.min(CIRCLE.largest, Math.max(CIRCLE.smallest, radius)));
  app.save();
}

/** The handle that sizes the circle, by finger or by arrow key. */
function handle(app, radius, scale) {
  const x = MIDDLE + radius * scale;
  const move = (event) => {
    if (!held) return;
    const box = event.currentTarget.ownerSVGElement.getBoundingClientRect();
    const px = ((event.clientX - box.left) / box.width) * SIZE - MIDDLE;
    const py = ((event.clientY - box.top) / box.height) * SIZE - MIDDLE;
    resize(app, Math.hypot(px, py) / held);
  };
  const drop = () => { held = null; app.render(); };
  return s("g", {
    class: "handle", tabindex: 0, role: "slider", "aria-label": "Size of the anchor circle",
    "aria-valuemin": CIRCLE.smallest, "aria-valuemax": CIRCLE.largest, "aria-valuenow": radius, "aria-valuetext": metres(app, radius),
    onpointerdown: (event) => { held = scale; event.currentTarget.setPointerCapture(event.pointerId); },
    onpointermove: move, onpointerup: drop, onpointercancel: drop,
    onkeydown: (event) => {
      const by = { ArrowRight: 5, ArrowUp: 5, ArrowLeft: -5, ArrowDown: -5 }[event.key];
      if (by) { event.preventDefault(); resize(app, app.settings.anchor.radius + by); }
    },
  }, s("circle", { cx: x, cy: MIDDLE, r: 26, class: "handle-reach" }), s("circle", { cx: x, cy: MIDDLE, r: 8, class: "handle-knob" }));
}

function picture(app, here) {
  const { anchor } = app.settings;
  const middle = anchor || here;
  const off = metresBetween(middle, here);
  const scale = held || (MIDDLE * 0.8) / Math.max(anchor ? anchor.radius : CIRCLE.start, off.metres * 1.1);
  const spot = (place) => {
    const { east, north } = metresBetween(middle, place);
    return `${(MIDDLE + east * scale).toFixed(1)},${(MIDDLE - north * scale).toFixed(1)}`;
  };
  const trail = app.trail();
  const heading = read(app, "heading");
  const out = app.decided.anchor?.state === "alert";
  const old = read(app, "position.latitude").old;
  const rules = [1, 2, 3, 4, 5].map((n) => (n * SIZE) / 6).map((n) => `M${n},0V${SIZE}M0,${n}H${SIZE}`).join("");
  const shape = heading && !heading.old
    ? s("path", { d: "M0-15C8-6 8 6 6 13H-6C-8 6-8-6 0-15Z", class: "her", transform: `translate(${spot(here)}) rotate(${Math.round(heading.raw)})` })
    : s("circle", { cx: spot(here).split(",")[0], cy: spot(here).split(",")[1], r: 8, class: "her" });
  return s("svg", { viewBox: `0 0 ${SIZE} ${SIZE}`, class: `where${old ? " old" : ""}`, role: "group", "aria-label": "Where she is" },
    s("path", { d: rules, class: "where-rules" }),
    anchor && s("circle", { cx: MIDDLE, cy: MIDDLE, r: anchor.radius * scale, class: `circle ${out ? "warn" : "good"}` }),
    trail.length > 1 && s("path", { d: `M${trail.map(spot).join("L")}`, class: "trail" }),
    anchor && s("path", { d: `M${MIDDLE - 6},${MIDDLE}h12M${MIDDLE},${MIDDLE - 6}v12`, class: "anchor-mark" }),
    shape,
    anchor && handle(app, anchor.radius, scale));
}

export default {
  id: "where",
  tab: "where",
  size: 15,
  needs: [["position.latitude", "position.longitude"]],
  likes: ["position.place", "speed", "heading", "course"],
  title: () => "Where she is",
  draw(app) {
    const latitude = read(app, "position.latitude");
    const longitude = read(app, "position.longitude");
    const here = { latitude: latitude.raw, longitude: longitude.raw };
    const place = read(app, "position.place");
    const { anchor } = app.settings;
    const set = () => {
      app.settings.anchor = { ...here, radius: anchor?.radius || CIRCLE.start };
      app.save();
    };
    const clear = () => { app.settings.anchor = null; app.save(); };
    const metrics = [
      figure(app, "speed", { label: "Speed" }),
      figure(app, "heading", { label: "Heading" }),
      figure(app, "course", { label: "Course" }),
    ].filter(Boolean);
    return [
      h("div.where-box", {}, picture(app, here), h("span.north", {}, "North up")),
      place && h("p.lead", {}, place.value),
      anchor && h("p", {}, `AnchorSafe: ${metres(app, metresBetween(anchor, here).metres)} from the anchor, circle ${metres(app, anchor.radius)}`),
      h("p", { class: latitude.old ? "note old" : "note" },
        `${degrees(here.latitude, "N", "S")}  ${degrees(here.longitude, "E", "W")}${latitude.old ? `, ${latitude.age}` : ""}`),
      metrics.length > 0 && h("div.figures.line", {}, metrics),
      h("div.pills", {},
        !latitude.old && h("button.pill", { type: "button", onclick: set }, anchor ? "Set the anchor here" : "AnchorSafe: set the anchor here"),
        anchor && h("button.pill", { type: "button", onclick: clear }, "Clear the circle")),
      latitude.old && h("p.note", {}, "Her GPS isn't sending, so AnchorSafe can't be set."),
      anchor && h("p.note", {}, "The circle is drawn in this app. Drag its handle to size it."),
    ];
  },
};
