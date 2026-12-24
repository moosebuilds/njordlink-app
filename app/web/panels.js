// Which panels to show, and in what order. To add one, write its file and put it in this list.
//
// A panel is {id, tab, size, needs, likes, title, draw}:
//   needs   lists of reading names. The panel appears once every name in any one list has arrived.
//   starts  or how names start, for what can't be listed beforehand. Any reading that begins with one of them will do.
//   likes   names it also draws when they're there.
//   also    a second page it's on. There, draw() is told to show the whole of it.
//   size    roughly how tall it is, so the columns come out even.
//   title   (app) => words
//   draw    (app, whole) => nodes. Called every second with fresh readings.

import { visible } from "./kit.js";
import alerts from "./panels/alerts.js";
import around from "./panels/around.js";
import batteries from "./panels/batteries.js";
import battery from "./panels/battery.js";
import batteryDay from "./panels/battery-day.js";
import bilge from "./panels/bilge.js";
import { port, starboard } from "./panels/engine.js";
import forecast from "./panels/forecast.js";
import solar from "./panels/solar.js";
import supply from "./panels/supply.js";
import switches from "./panels/switches.js";
import tanks from "./panels/tanks.js";
import where from "./panels/where.js";

export const PANELS = [battery, batteryDay, solar, batteries, supply, around, tanks, bilge, switches, port, starboard, where, forecast, alerts];
// In the order they matter with nobody aboard. The bar holds the first few this boat has, and More holds the rest.
export const TABS = { boat: "Boat", power: "Power", switches: "Switches", where: "Where", engine: "Engine", alerts: "Alerts" };
export const IN_BAR = 4;

/** The readings seen so far and the settings in, the panels to show out, in order, each with its tab. */
export function choose(seen, settings) {
  const left = visible(seen, settings);
  const shown = PANELS.filter((panel) => {
    // Hiding a thing never hides its alerts.
    const names = panel.id === "alerts" ? seen : left;
    return panel.needs.some((list) => list.every((name) => name in names))
      || (panel.starts && Object.keys(names).some((name) => panel.starts.some((start) => name.startsWith(start))));
  });
  // A boat with little aboard gets one page, not a row of tabs with one card behind each.
  const alone = shown.filter((panel) => panel.id !== "alerts").length < 4 || !shown.some((panel) => panel.tab === "boat");
  return shown.map((panel) => (alone ? { ...panel, tab: "boat", also: null, whole: true } : panel));
}
