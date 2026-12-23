// The house battery: a ring for how full, volts, amps, and solar if it reports.

import { h, s } from "../draw.js";
import { figure, figures, read } from "../figure.js";

const RISK = ["battery_volts", "battery_charge"];

function ring(charge, state) {
  const full = Math.min(100, Math.max(0, charge));
  return s("svg", { viewBox: "0 0 120 120", class: `ring ${state}`, "aria-hidden": "true" },
    s("circle", { cx: 60, cy: 60, r: 52, class: "ring-track" }),
    s("circle", {
      cx: 60, cy: 60, r: 52, class: "ring-full", pathLength: 100,
      "stroke-dasharray": `${full} 100`, transform: "rotate(-90 60 60)",
    }));
}

function flow(app) {
  const amps = read(app, "battery.house.current");
  if (!amps || amps.old) return null;
  if (Math.abs(amps.raw) < 0.2) return "Holding steady";
  return amps.raw > 0 ? "Charging" : "Using power";
}

export default {
  id: "battery",
  tab: "boat",
  size: 5,
  needs: [["battery.house.charge"], ["battery.house.voltage"], ["battery.house.current"], ["battery.start.voltage"], ["solar.power"]],
  likes: ["solar.today"],
  title: (app) => {
    if (["charge", "voltage", "current"].some((part) => app.readings[`battery.house.${part}`])) return app.thing("battery.house");
    return app.readings["solar.power"] ? app.thing("solar") : app.thing("battery.start");
  },
  draw(app) {
    const charge = read(app, "battery.house.charge");
    const low = RISK.some((id) => app.decided[id]?.state === "alert");
    const doing = flow(app);
    return [h("div.bank", {},
      charge && h("div.dial", {},
        ring(charge.raw, charge.old ? "old" : low ? "warn" : "good"),
        h("div.dial-middle", {}, figure(app, "battery.house.charge", { label: "Charge", big: true }),
          doing && h("span.note", {}, doing))),
      figures(app, [
        ["battery.house.voltage", { label: "Volts", state: app.decided.battery_volts?.state === "alert" ? "warn" : "" }],
        ["battery.house.current", { label: "Amps", state: charge && read(app, "battery.house.current")?.raw > 0 ? "good" : "" }],
        ["solar.power", { label: app.thing("solar"), state: read(app, "solar.power")?.raw > 0 ? "good" : "" }],
        ["solar.today", { label: `${app.thing("solar")} today` }],
        ["battery.start.voltage", { label: app.thing("battery.start") }],
      ])),
    ];
  },
};
