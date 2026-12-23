// "Add my own panel": say what you'd like, copy the message to an assistant, paste its answer back.

import { copy, h, openSheet, toast } from "../draw.js";
import { MOST_PANELS } from "../settings.js";
import { runPanel } from "./host.js";
import { buildMessage, panelFrom } from "./message.js";

/** Shown in place of a panel that failed, here and on the Boat page. */
export function stoppedCard(error, message, remove) {
  const problem = `The panel stopped with this error: ${error}\nPlease fix it and send the whole panel again.\n\n${message}`;
  return h("div.stopped", { role: "status" },
    h("p", {}, "This panel stopped. The rest of your app is fine."),
    h("div.pills", {},
      h("button.pill", { type: "button", onclick: () => copy(problem) }, "Copy the problem"),
      h("button.pill", { type: "button", onclick: remove }, "Remove")));
}

export function openAdd(app, keep) {
  if (app.book.panels.length >= MOST_PANELS) {
    toast(`You have ${MOST_PANELS} panels, the most this app keeps. Remove one first.`);
    return;
  }
  let wish = "";
  let running = null;
  let html = "";
  const message = () => buildMessage(wish, app.seen);
  const words = h("textarea.paste", { rows: 7, readonly: true, "aria-label": "The message to copy", value: message() });
  const preview = h("div.preview");
  const pasted = h("textarea", { rows: 3, spellcheck: "false", oninput: () => tryIt(pasted.value) });
  const keepIt = h("button.main", {
    type: "button",
    disabled: true,
    onclick: () => {
      const title = wish.trim().split("\n")[0].slice(0, 60) || "My panel";
      if (keep({ id: `panel-${Date.now()}`, title, html, message: message(), seesPosition: false })) sheet.close();
    },
  }, "Keep it");

  function tryIt(answer) {
    running?.stop();
    keepIt.disabled = true;
    preview.replaceChildren();
    if (!answer.trim()) return;
    const got = panelFrom(answer);
    if (got.problem) {
      preview.append(h("p.note", { role: "status" }, got.problem));
      return;
    }
    html = got.html;
    running = runPanel(html, app, () => false, (state, error) => {
      keepIt.disabled = state !== "running";
      if (state === "stopped") preview.replaceChildren(stoppedCard(error, message(), () => { pasted.value = ""; tryIt(""); }));
    });
    preview.append(running.node);
  }

  const sheet = openSheet("Add my own panel", () => h("ol.steps", {},
    h("li", {}, h("label.field", {}, h("span", {}, "What would you like to see?"), h("textarea", {
      rows: 2, maxlength: 500, placeholder: "One big number: hours until the battery is low",
      oninput: (event) => { wish = event.currentTarget.value; words.value = message(); },
    }))),
    h("li", {}, h("p", {}, "Copy this into ChatGPT, Claude or any assistant."), words,
      h("div.pills", {}, h("button.pill", { type: "button", onclick: () => copy(message()) }, "Copy the message")),
      h("p.note", {}, "It lists what your boat sends and the values now. Where she is stays out of it.")),
    h("li", {}, h("label.field", {}, h("span", {}, "Paste the whole answer here."), pasted), preview, keepIt)),
  () => running?.stop());
}
