// The start battery, and any others by their number.

import { figures } from "../figure.js";
import { NUMBERED } from "../readings.js";

const ALL = ["battery.start", ...NUMBERED];
const PARTS = [["voltage", "volts"], ["charge", "charge"], ["current", "amps"]];

const reporting = (app) => ALL.filter((id) => PARTS.some(([part]) => app.readings[`${id}.${part}`]));

export default {
  id: "batteries",
  tab: "power",
  size: 3,
  needs: ALL.flatMap((id) => PARTS.map(([part]) => [`${id}.${part}`])),
  likes: [],
  title(app) {
    const found = reporting(app);
    if (found.length === 1) return app.thing(found[0]);
    return app.readings["battery.house.voltage"] || app.readings["battery.house.charge"] ? "Other batteries" : "Batteries";
  },
  draw(app) {
    const found = reporting(app);
    const called = (id, what) => (found.length > 1 ? `${app.thing(id)} ${what}` : what[0].toUpperCase() + what.slice(1));
    return figures(app, found.flatMap((id) => PARTS.map(([part, what]) => [`${id}.${part}`, { label: called(id, what) }])), "tiles");
  },
};
