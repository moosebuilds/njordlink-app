// Shore power and the generator, as plain words. There is nothing here to press.

import { h } from "../draw.js";
import { figures, isOn, read } from "../figure.js";
import { ago, clock } from "../readings.js";

function lastRun(app) {
  const ended = read(app, "generator.last_run.ended");
  const ran = read(app, "generator.last_run.minutes");
  if (!ended) return null;
  const hours = ran && Math.floor(ran.raw / 60);
  const long = ran ? `, for ${hours ? `${hours} h ` : ""}${Math.round(ran.raw % 60)} min` : "";
  return h("p.note", {}, `The generator last ran ${ago(app.now() - ended.raw)}, until ${clock(ended.raw)}${long}.`);
}

export default {
  id: "supply",
  tab: "power",
  size: 4,
  needs: [["shore.connected"], ["generator.running"]],
  likes: ["generator.ready", "generator.last_run.ended", "generator.last_run.minutes"],
  title: (app) => {
    const both = app.readings["shore.connected"] && app.readings["generator.running"];
    if (both) return `${app.thing("shore")} and ${app.thing("generator").toLowerCase()}`;
    return app.thing(app.readings["shore.connected"] ? "shore" : "generator");
  },
  draw(app) {
    const ready = isOn(app, "generator.ready") && !isOn(app, "generator.running");
    const last = lastRun(app);
    return [
      figures(app, [
        ["shore.connected", { label: app.thing("shore"), state: isOn(app, "shore.connected") ? "good" : "" }],
        ["generator.running", { label: app.thing("generator"), state: isOn(app, "generator.running") ? "good" : "" }],
      ], "tiles"),
      (ready || last) && h("div.notes", {}, ready && h("p.good-note", {}, "Generator ready to start"), last),
    ];
  },
};
