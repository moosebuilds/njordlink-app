// Runs one pasted panel in a sandboxed frame. Whatever comes back from the frame is a stranger's:
// four kinds of message are understood, each is checked, and the rest are ignored.

import { h } from "../draw.js";
import { ageOf, clean, isPosition, TABLE } from "../readings.js";

const EVERY = 5000; // milliseconds between readings
const QUIET = 10000; // no sign of life for this long and the panel has stopped
const FRAME = new URL("frame.html", import.meta.url).href;
let fenced = false;

/** Frames on this page may show our own frame page and nothing else, so a panel can't take its frame elsewhere. */
function fence() {
  if (fenced) return;
  fenced = true;
  document.head.append(h("meta", { "http-equiv": "Content-Security-Policy", content: `frame-src ${FRAME}` }));
}

/** What a panel is told: name -> {value, unit, age_s}, with position left out unless the owner allows it. */
export function readingsFor(seen, seesPosition, now) {
  const out = {};
  for (const [name, reading] of Object.entries(seen)) {
    if (seesPosition || !isPosition(name)) {
      out[name] = { value: reading.value, unit: reading.unit, age_s: Math.round(ageOf(reading, now)) };
    }
  }
  return out;
}

/**
 * seesPosition is asked each time, so turning it off works at once.
 * changed(state, error) hears "running", then perhaps "stopped". Returns {node, stop}.
 */
export function runPanel(html, app, seesPosition, changed) {
  fence();
  const { port1: port, port2: theirs } = new MessageChannel();
  const frame = h("iframe.own-frame", { sandbox: "allow-scripts", src: FRAME, title: "A panel you added", height: 120 });
  let timer = null;
  let unanswered = [];
  let done = false;

  function end(error) {
    if (done) return;
    done = true;
    clearInterval(timer);
    port.close();
    frame.remove();
    if (error) changed("stopped", error);
  }
  function send() {
    const now = Date.now();
    // Two unanswered as well as ten seconds, so a laptop that was asleep isn't taken for a quiet panel.
    if (unanswered.length > 1 && now - unanswered[0] >= QUIET - 500) {
      end("The panel said nothing for 10 seconds.");
      return;
    }
    unanswered.push(now);
    port.postMessage({ readings: readingsFor(app.seen, seesPosition(), app.now()) });
  }
  async function answer({ ask, name, hours }) {
    const known = typeof name === "string" && Object.hasOwn(TABLE, name) && (seesPosition() || !isPosition(name));
    const length = Math.min(168, Math.max(1, Number(hours) || 24));
    const points = known ? await app.source.history(name, length).catch(() => []) : [];
    if (done) return;
    const good = points.filter((p) => clean(name, { value: p.value, unit: TABLE[name][0], at: p.at }, app.now()));
    port.postMessage({ answer: ask, points: good.map((p) => ({ t: Math.round(p.at * 1000), value: p.value })) });
  }
  port.onmessage = ({ data }) => {
    if (done || !data || typeof data !== "object") return;
    if (typeof data.stopped === "string") end(data.stopped || "The panel stopped.");
    else if (data.ready === true) send();
    else if (data.alive === true) { unanswered = []; changed("running"); }
    else if (Number.isFinite(data.height)) frame.height = Math.min(1600, Math.max(60, data.height));
    else if (Number.isInteger(data.ask)) answer(data);
  };
  frame.addEventListener("load", () => {
    // "*" because a sandboxed frame has no address of its own to name.
    frame.contentWindow.postMessage({ html }, "*", [theirs]);
    unanswered = [Date.now()];
    timer = setInterval(send, EVERY);
  }, { once: true });
  return { node: frame, stop: () => end() };
}
