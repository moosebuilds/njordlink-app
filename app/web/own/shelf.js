// The owner's own panels on the Boat page. Their frames are never redrawn, because moving a frame
// reloads it: each card is made once and stays until the panel goes.

import { copy, h, openSheet, toast } from "../draw.js";
import { openAdd, stoppedCard } from "./add.js";
import { runPanel } from "./host.js";

export function makeShelf(app) {
  const { book } = app;
  const box = h("div.own");
  const running = new Map();
  // Still set from last time: that panel was starting when the page died, so it doesn't get to try again.
  const froze = book.starting();
  book.starting(null);

  function remove(panel) {
    const at = book.panels.indexOf(panel);
    book.panels.splice(at, 1);
    book.savePanels();
    running.get(panel.id)?.stop();
    running.delete(panel.id);
    box.querySelector(`[data-id="${CSS.escape(panel.id)}"]`)?.remove();
    toast("Panel removed", "Undo", () => { book.panels.splice(at, 0, panel); book.savePanels(); card(panel); });
  }

  function card(panel) {
    const hold = h("div");
    const stopped = (error) => hold.replaceChildren(stoppedCard(error, panel.message, () => remove(panel)));
    box.append(h("section.card", { "data-id": panel.id, "aria-label": panel.title },
      h("header.card-head", {}, h("h2", {}, panel.title),
        h("button.quiet", { type: "button", "aria-label": `Options for ${panel.title}`, onclick: () => options(panel) }, "Options")),
      hold));
    if (panel.id === froze) {
      stopped("The panel froze the whole page while it was starting.");
      return;
    }
    book.starting(panel.id);
    const run = runPanel(panel.html, app, () => panel.seesPosition, (state, error) => {
      if (book.starting() === panel.id) book.starting(null);
      if (state === "stopped") stopped(error);
    });
    running.set(panel.id, run);
    hold.append(run.node);
  }

  function options(panel) {
    const sheet = openSheet(panel.title, () => [
      h("label.tick", {}, h("input", {
        type: "checkbox", checked: panel.seesPosition,
        onchange: (event) => { panel.seesPosition = event.currentTarget.checked; book.savePanels(); },
      }), h("span", {}, "Let this panel see where she is")),
      h("div.pills", {},
        h("button.pill", { type: "button", onclick: () => copy(panel.html) }, "Share this panel"),
        h("button.pill.danger", { type: "button", onclick: () => { sheet.close(); remove(panel); } }, "Remove")),
      h("p.note", {}, "Sharing copies the panel's text. Anyone with this app can paste it into theirs."),
    ]);
  }

  function keep(panel) {
    book.panels.push(panel);
    if (!book.savePanels()) {
      book.panels.pop();
      toast("This browser has no room to keep that panel.");
      return false;
    }
    card(panel);
    return true;
  }

  book.panels.forEach(card);
  // Leaving in the ordinary way isn't a freeze.
  addEventListener("pagehide", () => book.starting(null));
  return { box, add: () => openAdd(app, keep) };
}
