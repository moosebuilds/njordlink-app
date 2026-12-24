// One chart: a line over time that you drag along to read. The words are ordinary text beside the
// picture, so they stay the same size on any screen.

import { h, openSheet, s } from "./draw.js";
import { clock, inUnits, labelOf, specOf, words } from "./readings.js";

const WIDTH = 300;
const HEIGHT = 100;
const SHORTEST = 600; // seconds of it before there's a line worth drawing
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

const when = (at, hours) => (hours > 24 ? `${DAYS[new Date(at * 1000).getDay()]} ${clock(at)}` : clock(at));

/** Round numbers that hold the whole line, in the units shown: [low, middle, high]. */
function scale(values, unit) {
  let low = Math.min(...values);
  let high = Math.max(...values);
  if (low < 0 && low > -0.02 * high) low = 0; // a hair under nothing is nothing
  if (unit === "%") [low, high] = [Math.min(low, 0), Math.max(high, 100)];
  const room = Math.max(high - low, Math.abs(high) * 0.02, 0.1);
  const step = [1, 2, 2.5, 5, 10].map((n) => n * 10 ** Math.floor(Math.log10(room / 2)))
    .find((n) => (Math.floor(low / n) + 2) * n >= high) || room;
  const from = Math.floor(low / step + 1e-9) * step;
  return [from, from + step, from + 2 * step];
}

/** A smooth line through the points. */
function curve(spots) {
  let d = `M${spots[0]}`;
  for (let i = 1; i < spots.length - 1; i += 1) {
    const [x, y] = spots[i];
    const [nextX, nextY] = spots[i + 1];
    d += `Q${x},${y} ${((x + nextX) / 2).toFixed(1)},${((y + nextY) / 2).toFixed(1)}`;
  }
  return `${d}L${spots.at(-1)}`;
}

/** points: [{at, value}], oldest first. */
export function chart(name, points, hours, now, units) {
  if (points.length < 2 || points.at(-1).at - points[0].at < SHORTEST) return h("p.note", {}, "Nothing stored for this yet. It fills in while the app is open.");
  const to = inUnits(specOf(name)[0], units);
  const convert = (value) => value * to.times + to.plus;
  const [low, middle, high] = scale(points.map((p) => convert(p.value)), specOf(name)[0]);
  const start = now - hours * 3600;
  const place = (p) => [
    Number((Math.min(1, Math.max(0, (p.at - start) / (now - start))) * WIDTH).toFixed(1)),
    Number((HEIGHT - ((convert(p.value) - low) / (high - low)) * HEIGHT).toFixed(1)),
  ];
  const spots = points.map(place);
  const line = curve(spots);
  const last = points.at(-1);
  const summary = `${labelOf(name)}, last ${hours > 24 ? "7 days" : "24 hours"}`;

  const read = (box, share) => {
    const at = start + Math.min(1, Math.max(0, share)) * (now - start);
    const near = points.reduce((a, b) => (Math.abs(b.at - at) < Math.abs(a.at - at) ? b : a));
    const [x, y] = place(near);
    box.querySelector(".chart-mark").replaceChildren(
      s("path", { d: `M${x},0V${HEIGHT}`, class: "chart-rule" }), s("path", { d: `M${x},${y}h0.01`, class: "chart-dot" }));
    box.querySelector(".chart-read").textContent = `${words(name, near.value, units)} at ${when(near.at, hours)}`;
    box.dataset.at = String((near.at - start) / (now - start));
  };
  const drag = (event) => {
    if (event.type === "pointermove" && !event.buttons && event.pointerType !== "mouse") return;
    const picture = event.currentTarget;
    if (event.type === "pointerdown") picture.setPointerCapture(event.pointerId);
    const { left, width } = picture.getBoundingClientRect();
    read(picture.closest(".chart"), (event.clientX - left) / width);
  };
  const keys = (event) => {
    const move = { ArrowLeft: -0.02, ArrowRight: 0.02 }[event.key];
    if (!move) return;
    event.preventDefault();
    const box = event.currentTarget.closest(".chart");
    read(box, Number(box.dataset.at ?? 1) + move);
  };
  const label = (n) => Number(n.toFixed(2)).toString();
  return h("div.chart", {},
    h("p.chart-read", { "data-keep": true, "aria-live": "polite" }, `${words(name, last.value, units)} at ${when(last.at, hours)}`),
    h("div.chart-area", {},
      h("div.chart-scale", { "aria-hidden": "true" }, h("span", {}, label(high)), h("span", {}, label(middle)), h("span", {}, label(low))),
      s("svg", {
        viewBox: `0 0 ${WIDTH} ${HEIGHT}`, preserveAspectRatio: "none", class: "chart-picture", tabindex: 0, role: "img",
        "aria-label": `${summary}. Arrow keys read along the line.`, onpointerdown: drag, onpointermove: drag, onkeydown: keys,
      },
      s("path", { d: `M0,0.5H${WIDTH}M0,${HEIGHT / 2}H${WIDTH}M0,${HEIGHT - 0.5}H${WIDTH}`, class: "chart-grid" }),
      s("path", { d: `${line}V${HEIGHT}H${spots[0][0]}Z`, class: "chart-fill" }),
      s("path", { d: line, class: "chart-line" }),
      s("g", { class: "chart-mark", "data-keep": true }, s("path", { d: `M${spots.at(-1)}h0.01`, class: "chart-dot" })))),
    h("p.chart-times", { "aria-hidden": "true" }, h("span", {}, when(start, hours)),
      h("span", {}, when((start + now) / 2, hours)), h("span", {}, "Now")));
}

/** Tap a figure and this opens: 24 hours or 7 days of it. */
export function openHistory(name, app) {
  let hours = 24;
  let points = null;
  let sheet = null;
  const load = async (length) => {
    hours = length;
    points = null;
    sheet?.redraw();
    const got = await app.source.history(name, length);
    if (hours !== length) return;
    // A source with nothing stored still leaves what this page has seen since it opened.
    points = got.length > 1 ? got : app.seenSince(name);
    sheet?.redraw();
  };
  load(24);
  const pick = (length, label) => h("button.pill", {
    type: "button", "aria-pressed": String(hours === length), onclick: () => load(length),
  }, label);
  sheet = openSheet(labelOf(name), () => [
    h("div", { "data-id": points ? `${name}-${hours}` : "wait" },
      points ? chart(name, points, hours, app.now(), app.settings.units) : h("p.note", {}, "Looking.")),
    h("div.pills", {}, pick(24, "24 hours"), pick(168, "7 days")),
  ]);
}
