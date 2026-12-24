// The house battery: a ring for how full, volts, amps, and solar if it reports.
// Then the start battery, and any others by their number.

import { h, s } from "../draw.js";
import { figure, figures, read } from "../figure.js";
import { NUMBERED } from "../readings.js";

const RISK = ["battery_volts", "battery_charge"];
const PARTS = ["voltage", "charge", "current", "power"];

const reports = (app, id) => PARTS.some((part) => app.readings[`${id}.${part}`]);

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
  needs: [["battery.house.charge"], ["battery.house.voltage"], ["battery.house.current"], ["battery.house.power"], ["battery.start.voltage"], ["solar.power"],
    ...NUMBERED.flatMap((id) => PARTS.map((part) => [`${id}.${part}`]))],
  likes: ["solar.today", "battery.house.temperature", "battery.house.time_remaining", "battery.start.charge", "battery.start.current"],
  title: (app) => {
    if (reports(app, "battery.house")) return app.thing("battery.house");
    if (app.readings["solar.power"]) return app.thing("solar");
    return app.thing(app.readings["battery.start.voltage"] ? "battery.start" : NUMBERED.find((id) => reports(app, id)));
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
        ["battery.house.power", { label: "Watts" }],
        ["battery.house.time_remaining", { label: "Time left" }],
        ["battery.house.temperature", { label: "Temperature" }],
        ["solar.power", { label: app.thing("solar"), state: read(app, "solar.power")?.raw > 0 ? "good" : "" }],
        ["solar.today", { label: `${app.thing("solar")} today` }],
        ["battery.start.voltage", { label: app.thing("battery.start") }],
        ["battery.start.charge", { label: `${app.thing("battery.start")} charge` }],
        ["battery.start.current", { label: `${app.thing("battery.start")} amps` }],
        ...NUMBERED.filter((id) => reports(app, id)).flatMap((id) => [
          [`${id}.voltage`, { label: `${app.thing(id)} volts` }],
          [`${id}.charge`, { label: `${app.thing(id)} charge` }],
          [`${id}.current`, { label: `${app.thing(id)} amps` }],
        ]),
      ])),
    ];
  },
};
