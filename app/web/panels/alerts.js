// Every alert this boat can have, worst first, and the pretend events that set one off.

import { ALERTS, isUp } from "../alerts.js";
import { h } from "../draw.js";

const ORDER = ["alert", "cannot tell", "quiet", "off"];
const WORD = { alert: "Alert", "cannot tell": "Can't tell", quiet: "Fine", off: "Off" };

export default {
  id: "alerts",
  tab: "alerts",
  size: 12,
  needs: Object.values(ALERTS).map((alert) => alert.names),
  likes: [],
  title: () => "Alerts",
  draw(app) {
    const rows = Object.entries(app.decided).sort((a, b) => ORDER.indexOf(a[1].state) - ORDER.indexOf(b[1].state));
    const up = isUp(app.decided).length;
    const unsure = rows.filter(([, now]) => now.state === "cannot tell").length;
    const lead = up ? `${up} to look at` : unsure ? `Can't tell about ${unsure}` : rows.length ? "Nothing wrong" : "Nothing to watch yet";
    const events = app.source.events || [];
    return [
      h("p", { class: up ? "lead warn" : "lead" }, lead),
      app.seen["position.latitude"] && !app.settings.anchor && h("p.note", {}, "Set the anchor in Where she is, and AnchorSafe watches the circle."),
      h("ul.alerts", {}, rows.map(([id, now]) => h("li", { "data-id": id, class: now.state.replace(" ", "-") },
        h("span.alert-name", {}, `${app.alertName(id)}`),
        h("span.alert-state", {}, now.cannotTell ? WORD["cannot tell"] : WORD[now.state]),
        h("span.note", {}, now.words)))),
      h("div.pills", {}, h("button.pill", { type: "button", onclick: () => app.openSettings() }, "Change these alerts")),
      events.length > 0 && h("div.events", {},
        h("h3", {}, "Try one on this pretend boat"),
        h("div.pills", {}, events.map((event) => h("button.pill", {
          type: "button", "data-id": event.id, "aria-pressed": String(app.source.showing === event.id),
          onclick: () => app.event(event.id),
        }, app.source.showing === event.id ? "Stop pretending" : event.label)))),
      h("p.note", {}, "This page looks only while it's open. It can't warn you once it's closed."),
    ];
  },
};
