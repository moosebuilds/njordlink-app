// The words that go to a chat assistant, and getting the panel out of what comes back.

import { isPosition, words } from "../readings.js";
import { LARGEST_PANEL } from "../settings.js";

/** Everything this boat sends, with its value now. Her position is a name only, never a value. */
function whatSheSends(seen, units) {
  return Object.keys(seen).sort().map((name) => (isPosition(name) ? name : `${name} ${words(name, seen[name].value, units)}`)).join(", ");
}

export function buildMessage(wish, seen) {
  // Panels are given metres and Celsius whatever the owner looks at, so the message says the same.
  const units = { length: "m", temperature: "C" };
  return `Write one panel for this boat app. Reply with one HTML code block and nothing the owner must edit.
What I'd like to see: ${wish.trim() || "a clear picture of how the boat is now"}
Rules:
- One self-contained HTML fragment: a <style>, markup and a <script>. No outside files, no network calls, no libraries.
- No on... attributes in the markup (onclick and the like). Use addEventListener in the script.
- The app calls window.boat.onReadings(fn) for you to register; it calls fn(readings) every 5 seconds.
- readings is an object: name -> {value, unit, age_s}. The names have dots in them, so write readings["depth"]. A name is missing if the boat doesn't send it. A reading older than 60 s is old: say so, never show it as live.
- An on/off value is true or false. A time value is seconds since 1970. A text value is a string.
- window.boat.history(name, hours) returns a Promise of [{t, value}], t in milliseconds, oldest first, maybe empty.
- Names starting "position." are missing unless the owner lets this panel see where the boat is.
- Panels only read. There is no way to switch anything.
- Width 340 px, dark background #0f1722, text #e8eef6, good colour #3ddc84, warning #f0a030.
What this boat sends now:
${whatSheSends(seen, units)}`;
}

const LOOKS_LIKE_HTML = /<(!doctype|html|head|body|style|script|div|section|article|main|svg|p|h[1-6]|table|ul|canvas)[\s>]/i;

/** The panel inside an assistant's answer: {html} or {problem} in words for the owner. */
export function panelFrom(answer) {
  const fences = [...answer.matchAll(/^[ \t]*(`{3,}|~{3,})[^\n]*\n([\s\S]*?)(?:^[ \t]*\1|$(?![\s\S]))/gm)]
    .map((match) => match[2]).filter((text) => LOOKS_LIKE_HTML.test(text));
  let html = fences.sort((a, b) => b.length - a.length)[0];
  if (!html) {
    const start = answer.search(LOOKS_LIKE_HTML);
    if (start >= 0) html = answer.slice(start, answer.lastIndexOf(">") + 1);
  }
  if (!html) {
    return { problem: "There's no panel in that yet. Copy the assistant's whole answer, with the block of code in it, and paste it here." };
  }
  if (new Blob([html]).size > LARGEST_PANEL) return { problem: "That panel is over 200 KB, more than this app keeps. Ask for a smaller one." };
  return { html: html.trim() };
}
