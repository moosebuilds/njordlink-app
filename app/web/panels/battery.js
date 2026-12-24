// The house battery as a picture: what the sun puts in, how full she is, and what's going in or out.
// The front page has the short of it, and the Power page the rest.

import { h, s } from "../draw.js";
import { figure, figures, read } from "../figure.js";
import { inUnits } from "../readings.js";

const RISK = ["battery_volts", "battery_charge"];
const STEADY = 0.2; // amps either way that count as nothing

function ring(charge, state) {
  const full = Math.min(100, Math.max(0, charge));
  return s("svg", { viewBox: "0 0 120 120", class: `ring ${state}`, "aria-hidden": "true" },
    s("circle", { cx: 60, cy: 60, r: 53, class: "ring-track" }),
    s("circle", {
      cx: 60, cy: 60, r: 53, class: "ring-full", pathLength: 100,
      "stroke-dasharray": `${full} 100`, transform: "rotate(-90 60 60)",
    }));
}

/** An arrow for power that's moving: into the ring, or out of it. */
const arrow = (way, state) => s("svg", { viewBox: "0 0 60 14", class: `arrow ${state}`, "aria-hidden": "true" },
  s("path", { d: way === "left" ? "M58 7H4M11 1L4 7L11 13" : "M2 7H56M49 1L56 7L49 13" }));

/** Watts from her own volts and amps, so the three always agree, even with two monitors on one battery. */
function watts(app) {
  const [volts, amps] = ["battery.house.voltage", "battery.house.current"].map((name) => read(app, name));
  if (!volts || !amps || volts.old || amps.old) return figure(app, "battery.house.power", { label: "Watts" });
  const now = Math.round(volts.raw * amps.raw);
  return h("div.figure", { "data-id": "watts" }, h("span.label", {}, "Watts"),
    h("span.value", {}, h("b", {}, `${now > 0 ? "+" : ""}${now}`), h("small", {}, " W")));
}

/** How long is left, but only while it's emptying. A monitor may go on saying it after that. */
function left(app, amps) {
  const time = read(app, "battery.house.time_remaining");
  if (!time || (amps && !amps.old && amps.raw > -STEADY)) return null;
  const { times } = inUnits("min", app.settings.units);
  return figure(app, "battery.house.time_remaining", { label: time.raw * times >= 48 ? "Left, about" : "Time left" });
}

export default {
  id: "battery",
  tab: "boat",
  also: "power",
  size: 5,
  needs: ["charge", "voltage", "current", "power"].map((part) => [`battery.house.${part}`]),
  likes: ["solar.power", "solar.today", "battery.house.temperature", "battery.house.time_remaining"],
  title: (app) => app.thing("battery.house"),
  draw(app, whole) {
    const charge = read(app, "battery.house.charge");
    const amps = read(app, "battery.house.current");
    const sun = read(app, "solar.power");
    const low = RISK.some((id) => app.decided[id]?.state === "alert");
    const fresh = amps && !amps.old;
    const flow = !fresh || Math.abs(amps.raw) < STEADY ? 0 : Math.sign(amps.raw);
    const state = charge?.old ? "old" : low ? "warn" : "good";
    return [
      h("div.flow", {},
        sun && h("div.flow-side", {}, figure(app, "solar.power", { label: `${app.thing("solar")} in`, state: sun.raw > 0 ? "good" : "" }),
          !sun.old && sun.raw > 0 && arrow("right", "good")),
        charge && h("div.dial", {}, ring(charge.raw, state),
          h("div.dial-middle", {}, figure(app, "battery.house.charge", { label: "Charge", big: true }),
            fresh && h("span.note", {}, flow > 0 ? "Charging" : flow < 0 ? "Using power" : "Holding steady"))),
        amps && h("div.flow-side", {}, figure(app, "battery.house.current", {
          label: flow > 0 ? "Going in" : flow < 0 ? "Going out" : "Amps", state: flow > 0 ? "good" : flow < 0 ? "out" : "",
        }), flow !== 0 && arrow(flow > 0 ? "left" : "right", flow > 0 ? "good" : "out"))),
      figures(app, [
        ["battery.house.voltage", { label: "Volts", state: app.decided.battery_volts?.state === "alert" ? "warn" : "" }],
        left(app, amps),
        !whole && ["solar.today", { label: `${app.thing("solar")} today` }],
        whole && watts(app),
        whole && ["battery.house.temperature", { label: "Temperature" }],
      ], "tiles"),
    ];
  },
};
