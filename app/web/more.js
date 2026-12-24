// The More page: the way in to everything that isn't a panel, and "Take the lot".

import { openAsk } from "./ask-screen.js";
import { h, openSheet } from "./draw.js";
import { openSettings } from "./settings-screen.js";

// Where the source can be downloaded. While this is empty the screen shows no link.
export const SOURCE_URL = "";

export const FOLDER = [
  ["README.md", "How to run it, what each file does, how to add a panel"],
  ["AGENTS.md", "The rules for an AI agent working on it"],
  ["web", "The whole app. It runs as it is, with nothing to build"],
  ["web/panels", "One short file for each panel"],
  ["web/sources", "The pretend boats, and reading a boat over HTTP"],
  ["examples", "Two panels written by chat assistants"],
  ["LICENSE", "Apache 2.0, for the code"],
  ["LICENSE-WORDS", "CC BY 4.0, for the words"],
  ["NOTICE", "Who made it"],
];

function openLot() {
  openSheet("Take the lot", () => [
    h("p", {}, "This whole app is open. Here's the source, and the recipes."),
    SOURCE_URL && h("p", {}, h("a", { href: SOURCE_URL, rel: "noreferrer" }, SOURCE_URL)),
    h("dl.missing", {}, FOLDER.map(([name, what]) => h("div", {}, h("dt", {}, name), h("dd", {}, what)))),
  ]);
}

const ABOUT = { where: "Her place, and AnchorSafe", engine: "Revs, temperatures and hours", alerts: "What's watched, and what's wrong", switches: "What's on" };

/** In the iPhone app this goes back to its first screen. Null in a browser. */
const inApp = window.webkit?.messageHandlers?.start;
const changeBoat = inApp && (() => inApp.postMessage({ change: true }));

/** `pages` are the ones with no room in the bar: [[id, label]]. */
export function drawMore(app, pages, go) {
  const row = (label, what, open, id) => h("li", {}, h("button.row", { type: "button", "data-go": id, onclick: open }, h("b", {}, label), h("span", {}, what)));
  return h("ul.rows", { "data-id": "more" },
    pages.map(([id, label]) => row(label, ABOUT[id], () => go(id), id)),
    row("Ask My Boat", "Questions she can answer from what she sends", () => openAsk(app)),
    row("Settings", "What this app shows, names, alerts and units", () => openSettings(app)),
    row("Add my own panel", "Written by any chat assistant, pasted in here", () => app.addPanel()),
    row("Take the lot", "This whole app is open", openLot),
    changeBoat && row(...(!window.BOAT_VIA_VIAM ? ["Open my own boat", "Sign in, if you have a box"] : ["Change boat", "Another boat, or a pretend one"]), changeBoat));
}
