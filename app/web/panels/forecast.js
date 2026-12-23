// Weather and tide from the internet. Always labelled forecast, never live.

import { h } from "../draw.js";
import { read } from "../figure.js";
import { clock } from "../readings.js";

export default {
  id: "forecast",
  tab: "where",
  size: 10,
  needs: ["forecast.sky", "forecast.air", "forecast.rain", "forecast.wind_low", "forecast.wind_high", "forecast.gust",
    "forecast.next_hours", "tide.state", "tide.high_water", "tide.low_water", "internet.router"].map((name) => [name]),
  likes: ["tide.low_water.depth"],
  title: (app) => app.thing("forecast"),
  draw(app) {
    const get = (name) => read(app, name);
    const say = (name) => (get(name) ? `${get(name).value} ${get(name).unit}`.trim() : null);
    const range = get("forecast.wind_low") && get("forecast.wind_high")
      && `${get("forecast.wind_low").value} to ${get("forecast.wind_high").value} kn`;
    const low = [say("tide.low_water"), say("tide.low_water.depth")].filter(Boolean).join(", ");
    const issued = app.readings["forecast.sky"];
    const rows = [
      ["Sky", say("forecast.sky")], ["Air", say("forecast.air")], ["Rain", say("forecast.rain")],
      ["Wind today", range], ["Gusts", say("forecast.gust")], ["Next few hours", say("forecast.next_hours")],
      ["Tide", say("tide.state")], ["High water", say("tide.high_water")], ["Low water", low],
      ["Internet router", say("internet.router")],
    ];
    return [
      issued && h("p", { class: get("forecast.sky").old ? "note old" : "note" }, `Forecast issued ${clock(issued.at)}`),
      h("dl.pairs", {}, rows.map(([label, words]) => words && h("div", { "data-id": label }, h("dt", {}, label), h("dd", {}, words)))),
    ];
  },
};
