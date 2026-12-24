// The first look: what's on the network ticks in as it's found, then "Is this right?".

import { h } from "./draw.js";
import { foundThings, KIT } from "./kit.js";

const EACH = 0.4; // seconds between ticks, so they can be read
const SETTLE = 1.2; // seconds with nothing new before asking
const USUAL = 10; // seconds most boxes answer well inside

/** What shows until the boat's first answer: something moving, and words that keep up with how long it has been. */
export function waiting(app) {
  const words = !app.connecting() ? "Still trying. Check that the box has power and internet."
    : app.waited() > USUAL ? "Still connecting. This can take up to half a minute."
      : "This usually takes a few seconds.";
  return h("div.waiting", { "data-id": "waiting", role: "status" },
    h("span.turning", { "aria-hidden": "true" }),
    h("div", {}, h("h2", {}, app.connecting() ? "Connecting to your boat" : "Your boat isn't answering"), h("p.note", {}, words)));
}

export function firstRun(app) {
  let shown = 0;
  let changed = app.now();
  let asking = false;
  let typed = null;
  const timer = setInterval(app.render, 200);

  return function draw() {
    const found = KIT.filter((kind) => foundThings(kind, app.seen).length);
    const now = app.now();
    if (shown < found.length && now - changed >= EACH) { shown += 1; changed = now; }
    if (shown && shown === found.length && now - changed >= SETTLE) asking = true;
    if (asking) shown = found.length;
    const done = () => {
      clearInterval(timer);
      app.settings.boatName = (typed ?? app.source.name).trim().slice(0, 40);
      app.settings.ready = true;
      app.save();
      scrollTo(0, 0);
    };
    if (!app.answered()) return h("section.first", { "data-id": "first" }, waiting(app));
    return h("section.first", { "data-id": "first" },
      h("h2", {}, asking ? "Is this right?" : "Looking at your network"),
      h("ul.found", {}, found.slice(0, shown).map((kind) => h("li", { "data-id": kind.label }, kind.label))),
      asking && h("div.first-form", {},
        h("label.field", {}, h("span", {}, "What's she called?"), h("input", {
          type: "text", maxlength: 40, autocomplete: "off", value: typed ?? app.source.name,
          oninput: (event) => { typed = event.currentTarget.value; },
        })),
        h("button.main", { type: "button", onclick: done }, "Show me my boat"),
        h("p.note", {}, "You can hide or rename anything later, in Settings.")));
  };
}
