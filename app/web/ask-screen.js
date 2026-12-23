// The Ask My Boat sheet: tap a question, read the answer and what it went by.

import { askMyBoat, canAnswer, QUESTIONS } from "./ask.js";
import { h, openSheet } from "./draw.js";

/** One this boat can answer, to show on the way in. */
export const firstQuestion = (app) => QUESTIONS.find((question) => canAnswer(question, app));

export function openAsk(app) {
  const answers = {};
  let sheet = null;
  const ask = async (text) => {
    answers[text] = { words: "Looking.", used: [] };
    sheet.redraw();
    answers[text] = await askMyBoat(text, app);
    sheet.redraw();
  };
  const row = ({ text }) => h("li", { "data-id": text },
    h("button.question", { type: "button", onclick: () => ask(text) }, text),
    answers[text] && h("div.answer", { role: "status" }, h("p", {}, answers[text].words),
      answers[text].used.length > 0 && h("p.note", {}, `From: ${answers[text].used.join(", ")}`)));
  sheet = openSheet("Ask My Boat", () => {
    const can = QUESTIONS.filter((question) => canAnswer(question, app));
    const cannot = QUESTIONS.filter((question) => !canAnswer(question, app));
    return [
      h("ul.questions", {}, can.map(row)),
      cannot.length > 0 && h("h3", {}, "Needs something this boat doesn't send"),
      cannot.length > 0 && h("ul.questions", {}, cannot.map(row)),
    ];
  });
}
