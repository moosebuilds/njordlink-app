// The page the NjordLINK iPhone app signs in at. It finds the owner's boats and opens the right page for the one they pick:
// the page their agent made if there is one, and the standard page if not.

import { h } from "./draw.js";
import { boats, signIn } from "./account.js";

const LIVE = 60; // seconds since a box last spoke to Viam
const phone = window.webkit?.messageHandlers?.start; // the iPhone app, or nothing in a browser
const asked = new URLSearchParams(location.search);
const page = document.querySelector("#page");

/** `again` is where the app starts next time. The standard page goes by way of here, in case an agent has made one since. */
function open(boat) {
  const go = boat.page
    ? new URL(`machine/${encodeURIComponent(boat.address)}/`, boat.page).href
    : new URL(`boat.html?box=${encodeURIComponent(boat.address)}`, document.baseURI).href;
  const again = boat.page ? go : new URL(`index.html?box=${encodeURIComponent(boat.id)}`, document.baseURI).href;
  if (phone) phone.postMessage({ open: go, again });
  else location.href = go;
}

const back = () => phone && h("button.row", { type: "button", "data-id": "back", onclick: () => phone.postMessage({ change: true }) },
  h("b", {}, "Back to the start"), h("span", {}, "Sign out there if this is the wrong account"));
const say = (...what) => page.replaceChildren(...what.filter(Boolean));
const said = (title, words, button, press) => say(
  h("h2", {}, title), h("p.note", {}, words), h("button.main", { type: "button", onclick: press }, button), back());

/** `rest` is behind a button: an account can hold machines that aren't boats. */
function choose(found, rest, silent) {
  const several = new Set([...found, ...rest].map((boat) => boat.org)).size > 1;
  const more = rest.length && h("button.add", { type: "button", onclick: () => choose([...found, ...rest], [], silent) },
    `Not here? Show ${rest.length === 1 ? "one more machine" : `${rest.length} more machines`}`);
  say(h("h2", {}, found.some((boat) => boat.reads) ? "Which boat?" : "None of these looks like a boat"), h("ul.rows", {}, found.map((boat) => {
    const about = [Date.now() / 1000 - boat.seen < LIVE ? "Online" : "Offline", boat.page ? "Her own page" : "The standard page", several && boat.org];
    return h("li", {}, h("button.row", { type: "button", "data-box": boat.id, onclick: () => open(boat) },
      h("b", {}, boat.name), h("span", {}, about.filter(Boolean).join(" · "))));
  })), more, silent.length > 0 && h("p.note", {}, `Viam kept back some of what's in ${silent.join(" and ")}.`), back());
}

async function start() {
  say(h("div.waiting", { role: "status" }, h("span.turning", { "aria-hidden": "true" }),
    h("div", {}, h("h2", {}, "Finding your boat"), h("p.note", {}, "Asking your Viam account what it holds."))), back());
  try {
    const token = signIn();
    if (!token) throw new Error("not signed in");
    const { found, rest, silent } = await boats(token);
    const all = [...found, ...rest];
    const wanted = all.find((boat) => boat.id === asked.get("box"));
    if (wanted || (found.length === 1 && !rest.length && !silent.length)) open(wanted || all[0]);
    else if (found.length) choose(found, rest, silent);
    else if (rest.length) choose(rest, [], silent);
    else if (silent.length) said("Viam wouldn't say", `It kept back what's in ${silent.join(" and ")}. Ask whoever runs that account.`, "Look again", start);
    else said("No boat here yet", "This Viam account has no box on it. If your box is new, set it up first, then look again.", "Look again", start);
  } catch (problem) {
    console.warn(problem);
    said("Couldn't ask Viam", "Check the phone has internet, then try again. You may have to sign in once more.", "Try again", () => location.reload());
  }
}

start();
