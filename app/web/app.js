// Starts here. Picks a source, keeps the store, and draws the page once a second.

import { ALERTS, decide, isUp } from "./alerts.js";
import { firstQuestion, openAsk } from "./ask-screen.js";
import { h, openSheet, patchChildren, toast } from "./draw.js";
import { firstRun, waiting } from "./first-run.js";
import { glance } from "./glance.js";
import { nameOf, visible } from "./kit.js";
import { keepMenuSide, phoneMenu } from "./menu-side.js";
import { drawMore } from "./more.js";
import { makeShelf } from "./own/shelf.js";
import { choose, IN_BAR, TABS } from "./panels.js";
import { take } from "./readings.js";
import { openSettings as readSettings } from "./settings.js";
import { openSettings } from "./settings-screen.js";
import { BOATS } from "./sources/boats.js";
import { httpBoat } from "./sources/http.js";
import { pretendBoat } from "./sources/pretend.js";
import { viamBoat } from "./sources/viam.js";
import { makeSwitches } from "./switching.js";

const QUIET = 10; // seconds without an answer before the chip says so
const CONNECTING = 40; // seconds the first answer may take: a link through Viam can miss twice and then join
const REFRESH = 300; // seconds a stored history is used for
const KEPT = 2000; // samples of each reading held since the page opened

const asked = new URLSearchParams(location.search);
const address = asked.get("source") || "";
const joined = window.BOAT_VIA_VIAM; // there only when the page is joined to Viam
const source = /^https?:\/\//i.test(address) ? httpBoat(address)
  : joined && !asked.has("boat") ? viamBoat(joined)
  : pretendBoat(asked.get("boat"));
const book = readSettings(source);
const samples = {};
const histories = {};
const opened = Date.now() / 1000;
const find = (what) => document.querySelector(what);
let heard = 0;
let tab = "boat";
let shelf = null;
let first = null;
let forgetful = false;

/** Everything a panel or a screen may use. */
const app = {
  source,
  joined: Boolean(joined), // a boat reached through Viam
  book,
  seen: {}, // every reading so far
  readings: {}, // the same without the things the owner hid
  decided: {}, // what alerts.js made of them
  get settings() { return book.settings; },
  now: () => Date.now() / 1000,
  quiet: () => app.now() - (heard || opened) > QUIET,
  answered: () => heard > 0,
  waited: () => app.now() - opened,
  /** Nothing has come yet, and it's too soon to say it won't. */
  connecting: () => !heard && !source.signedOut && app.waited() <= CONNECTING,
  thing: (id) => nameOf(id, book.settings, app.seen),
  boatName: () => book.settings.boatName || source.name || "My boat",
  alertName: (id) => (ALERTS[id].alone ? ALERTS[id].label : `${app.thing(ALERTS[id].thing)} ${ALERTS[id].label}`),

  /** Stored history for a panel: null until it has come, then its points, fetched again now and then. */
  history(name, hours) {
    const key = `${name} ${hours}`;
    const had = histories[key];
    if (!had || app.now() - had.asked > REFRESH) {
      histories[key] = { asked: app.now(), points: had?.points || null };
      source.history(name, hours).catch(() => []).then((points) => { histories[key].points = points; });
    }
    const { points } = histories[key];
    return points && points.length < 2 ? app.seenSince(name) : points;
  },
  /** What this page has seen of a reading since it was opened. */
  seenSince: (name) => samples[name] || [],
  /** Where she's been: [{latitude, longitude}], oldest first. */
  trail() {
    // Stored points come a minute or more apart, so the second is near enough to match the two halves.
    const pairs = (points, key) => {
      const [north, east] = ["position.latitude", "position.longitude"].map(points);
      const across = new Map(east.map((p) => [key(p.at), p.value]));
      return north.filter((p) => across.has(key(p.at))).map((p) => ({ latitude: p.value, longitude: across.get(key(p.at)) }));
    };
    return [
      ...pairs((name) => (app.history(name, 24) || []).filter((p) => p.at < opened), Math.round),
      ...pairs(app.seenSince, (at) => at),
    ];
  },
  save() {
    if (!book.save()) sayForgetful();
    render();
  },
  render,
  openSettings: () => openSettings(app),
  addPanel: () => shelf.add(),
  /** Pretend boats only: start one of the source's events, or stop it if it's the one showing. */
  event(id) {
    const start = source.showing !== id;
    if (start && id === "dragging") book.settings.anchor = { ...source.anchor };
    source.show(start ? id : null);
    app.save();
  },
  startAgain() {
    book.forgetEverything();
    location.reload();
  },
};

app.switches = makeSwitches(app); // null when this boat can't be asked

function sayForgetful() {
  if (forgetful) return;
  forgetful = true;
  toast("This browser won't remember your settings, so the app starts fresh each time.");
}

function remember() {
  for (const [name, { value, at }] of Object.entries(app.seen)) {
    const list = samples[name] ||= [];
    if (typeof value === "number" && list.at(-1)?.at !== at) list.push({ at, value });
    if (list.length > KEPT) list.shift();
  }
}

function pickBoat() {
  openSheet("Pretend boats", () => [
    h("p", {}, "Each has different kit aboard. The app builds itself from what it finds."),
    joined && h("button.row", { type: "button", onclick: () => { location.search = ""; } }, h("b", {}, "The box on Viam")),
    h("ul.rows", {}, BOATS.map((boat) => h("li", {}, h("button.row", {
      type: "button", "aria-pressed": String(boat.id === source.id), onclick: () => { location.search = `?boat=${boat.id}`; },
    }, h("b", {}, boat.name), h("span", {}, boat.about))))),
  ]);
}

function drawHead(quiet) {
  const chip = find("#chip");
  const connecting = app.connecting();
  const says = connecting ? "CONNECTING" : quiet ? "NOT ANSWERING" : source.pretend ? "PRETEND BOAT" : "LIVE";
  chip.textContent = says;
  chip.className = quiet && !connecting ? "chip warn" : "chip";
  chip.title = source.name || "Your box";
  find("#name").textContent = !book.settings.ready ? "NjordLINK" : tab === "boat" ? app.boatName() : tab === "more" ? "More" : TABS[tab];
}

function go(id) {
  tab = id;
  render();
  scrollTo(0, 0);
}

/** The bar, with More lit while one of its pages is up. */
function drawTabs(tabs) {
  const lit = tabs.some(([id]) => id === tab) ? tab : "more";
  if (phoneMenu(tabs, lit)) return;
  patchChildren(find("#tabs"), tabs.map(([id, label]) => h("button", {
    type: "button", "data-id": id, "aria-current": lit === id ? "page" : null, onclick: () => go(id),
  }, find(`#icons [data-icon=${id}]`).cloneNode(true), h("span", {}, label))));
}

const addButton = () => h("button.add", { type: "button", "data-id": "add", onclick: () => shelf.add() }, "Add my own panel");

/** Each panel goes in the shortest column so far, so a card keeps its place as its figures change. `last` ends the shortest. */
function drawColumns(panels, last) {
  const fit = innerWidth >= 1200 ? 3 : innerWidth >= 700 ? 2 : 1;
  const shortest = () => columns.reduce((a, b) => (b.height < a.height ? b : a));
  const columns = Array.from({ length: Math.min(fit, panels.length) }, () => ({ height: 0, cards: [] }));
  for (const panel of panels) {
    if (panel.node) { // drawn already, and not a card
      const column = shortest();
      column.height += panel.size;
      column.cards.push(panel.node);
      continue;
    }
    const title = panel.title(app);
    const column = shortest();
    column.height += panel.size;
    column.cards.push(h("section.card", { "data-id": panel.id, "aria-label": title },
      h("header.card-head", {}, h("h2", {}, title)), panel.draw(app, panel.whole || panel.tab !== tab)));
  }
  if (last && columns.length) shortest().cards.push(last);
  return h("div.columns", { "data-id": "columns" }, columns.map(({ cards }) => h("div.column", {}, cards)));
}

/** An alert shows on every page but the one that lists them. */
function drawBanner(panels) {
  const up = isUp(app.decided);
  const alerts = panels.find((panel) => panel.id === "alerts");
  if (!up.length || !alerts || (tab === "alerts" && alerts.tab === "alerts")) return null;
  const show = () => {
    go(alerts.tab);
    find(".card[data-id=alerts]").scrollIntoView();
  };
  return h("button.banner", { type: "button", "data-id": "banner", onclick: show },
    h("b", {}, app.alertName(up[0])), h("span", {}, app.decided[up[0]].words), up.length > 1 && h("span", {}, `And ${up.length - 1} more`));
}

function putShelf() {
  shelf = makeShelf(app);
  find("#shelf").append(shelf.box, addButton());
}

/** The panels of the page that's up. On the front page the tiles and Ask My Boat come after the first. */
function onPage(panels) {
  const here = panels.filter((panel) => panel.tab === tab || panel.also === tab);
  if (tab !== "boat" || !here.length) return here;
  const question = firstQuestion(app);
  const between = [
    glance(app, panels, go),
    question && h("button.ask", { type: "button", "data-id": "ask", onclick: () => openAsk(app) }, h("b", {}, "Ask My Boat"), h("span", {}, question.text)),
  ].filter(Boolean);
  if (between.length) here.splice(1, 0, { size: 3, node: h("div.between", { "data-id": "between" }, between) });
  return here;
}

function render() {
  const quiet = app.quiet();
  const page = find("#page");
  if (!book.settings.ready) {
    drawHead(quiet);
    first ||= firstRun(app);
    patchChildren(page, [first()]);
    return;
  }
  if (!shelf) putShelf();
  app.readings = visible(app.seen, book.settings);
  app.decided = decide(app.seen, book.settings, app.decided, app.now());
  const panels = choose(app.seen, book.settings);
  const pages = Object.entries(TABS).filter(([id]) => id === "boat" || panels.some((panel) => panel.tab === id));
  if (tab !== "more" && !pages.some(([id]) => id === tab)) tab = "boat";
  drawHead(quiet);
  drawTabs([...pages.slice(0, IN_BAR), ["more", "More"]]);
  // The button follows the owner's own panels; with none yet it fills the shortest column.
  const addsInColumn = tab === "boat" && panels.length > 0 && !book.panels.length;
  patchChildren(page, [
    drawBanner(panels),
    tab === "more" && drawMore(app, pages.slice(IN_BAR), go),
    tab !== "more" && !panels.length && (heard ? h("p.note", { "data-id": "none" }, "Looking at your network.") : waiting(app)),
    tab !== "more" && drawColumns(onPage(panels), addsInColumn && addButton()),
  ].filter(Boolean));
  find("#shelf").hidden = tab !== "boat" || addsInColumn;
}

keepMenuSide();
addEventListener("menu", (pressed) => { // from the iPhone app, whose menu can be pressed with a screen open
  document.querySelectorAll("dialog[open]").forEach((open) => open.close());
  go(pressed.detail);
});
find("#chip").onclick = pickBoat;
source.start((arrived) => {
  heard = app.now();
  take(app.seen, arrived, heard);
  app.switches?.heard(arrived);
  remember();
  render();
});
render();
if (!book.works) sayForgetful();
setInterval(render, 1000);
addEventListener("resize", render);
