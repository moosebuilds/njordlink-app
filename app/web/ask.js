// Ask My Boat: questions answered by plain code from the readings, each saying what it went by.
//
// askMyBoat() is the one place to plug in an assistant. Give it the same two arguments, return
// {words, used} and the screen needs no change.

import { ALERTS, isUp } from "./alerts.js";
import { KIT } from "./kit.js";
import { ageOf, ago, clock, isOld, labelOf, metresBetween, words } from "./readings.js";

const DAY = 24 * 3600;
const TANKS = ["tank.fuel", "tank.fuel.port", "tank.fuel.day", "tank.fuel.starboard", "tank.water", "tank.waste"];

function nextFriday(now) {
  const day = new Date(now * 1000);
  day.setDate(day.getDate() + (((5 - day.getDay() + 7) % 7) || 7));
  day.setHours(18, 0, 0, 0);
  return day.getTime() / 1000;
}

const closest = (points, at) => points.reduce((a, b) => (Math.abs(b.at - at) < Math.abs(a.at - at) ? b : a));
const distance = (boat, metres) => words("ais.nearest.distance", metres, boat.settings.units);

/** How the charge has changed a day, comparing the same time on earlier days so sunshine evens out. */
async function chargeADay(boat, charge) {
  const points = await boat.source.history("battery.house.charge", 73);
  for (const days of [3, 2, 1]) {
    const target = boat.now() - days * DAY;
    const then = points.length ? closest(points, target) : null;
    if (then && Math.abs(then.at - target) < 2 * 3600) return { change: (charge - then.value) / days, days };
  }
  return null;
}

// needs: every one of these must have arrived. any: at least one of these.
// answer(boat, value, say): value(name) is the figure, say(name) is it in words. Both note its use.
export const QUESTIONS = [
  {
    text: "Will the battery last until Friday?",
    needs: ["battery.house.charge"],
    async answer(boat, value, say) {
      const charge = value("battery.house.charge");
      const floor = boat.settings.alerts.battery_charge.limit;
      const now = `It's at ${say("battery.house.charge")} now`;
      if (charge <= floor) return `Not without a charge. ${now}, and your alert is at ${floor} %.`;
      const trend = await chargeADay(boat, charge);
      if (!trend) return `I can't tell yet. ${now}, but there isn't a day stored to go on.`;
      const days = (nextFriday(boat.now()) - boat.now()) / DAY;
      const then = Math.round(Math.max(0, charge + Math.min(0, trend.change) * days));
      const over = trend.days === 1 ? "last day" : `last ${trend.days} days`;
      const steady = Math.abs(trend.change) < 0.5 ? "it ended each day about where it began" : `it changed by about ${trend.change.toFixed(1)} % a day`;
      return then > floor
        ? `Yes, if nothing changes. ${now}, and over the ${over} ${steady}.`
        : `Probably not. ${now}, and over the ${over} ${steady}. That's about ${then} % by Friday evening.`;
    },
  },
  {
    text: "When did the bilge pump last run?",
    needs: ["bilge.pump.running"],
    answer(boat, value) {
      if (value("bilge.pump.running")) return "It's running now.";
      if (!boat.readings["bilge.pump.last_run"]) return "It's off now. This boat doesn't say when it last ran.";
      const last = value("bilge.pump.last_run");
      return `It ran ${ago(boat.now() - last)}, at ${clock(last)}. It's off now.`;
    },
  },
  {
    text: "Is she still where I left her?",
    needs: ["position.latitude", "position.longitude"],
    answer(boat, value) {
      const { anchor } = boat.settings;
      const here = { latitude: value("position.latitude"), longitude: value("position.longitude") };
      if (!anchor) return "I don't know where you left her. Set the anchor in Where she is, and I can tell you.";
      const { metres } = metresBetween(anchor, here);
      const out = metres > anchor.radius;
      return `${out ? "No" : "Yes"}. She's ${distance(boat, metres)} from the anchor, ${out ? "outside" : "inside"} your ${distance(boat, anchor.radius)} circle.`;
    },
  },
  {
    text: "What's the least water she's had under her today?",
    needs: ["depth"],
    async answer(boat, value, say) {
      const points = await boat.source.history("depth", 24);
      if (points.length < 2) return `It's ${say("depth")} now. There's nothing stored from earlier today.`;
      const least = points.reduce((a, b) => (b.value < a.value ? b : a));
      return `${words("depth", least.value, boat.settings.units)}, at ${clock(least.at)}. It's ${say("depth")} now.`;
    },
  },
  {
    text: "How full are the tanks?",
    any: TANKS.map((id) => `${id}.level`),
    answer: (boat, value, say) => `${TANKS.filter((id) => boat.readings[`${id}.level`])
      .map((id) => `${boat.thing(id)} ${say(`${id}.level`)}`).join(", ")}.`,
  },
  {
    text: "Is the engine too hot?",
    any: ["engine.port.coolant", "engine.starboard.coolant"],
    answer: (boat, value, say) => ["port", "starboard"].filter((side) => boat.readings[`engine.${side}.coolant`]).map((side) => {
      const { limit } = boat.settings.alerts[`${side}_engine`];
      const name = `engine.${side}.coolant`;
      return `${boat.thing(`engine.${side}`)}: ${value(name) > limit ? "yes" : "no"}, ${say(name)}. Your alert is at ${words(name, limit, boat.settings.units)}.`;
    }).join(" "),
  },
  {
    text: "What's the wind doing?",
    needs: ["wind.speed"],
    answer(boat, value, say) {
      const from = boat.readings["wind.direction"] ? ` from the ${say("wind.direction")}` : "";
      const gust = boat.readings["wind.gust"] ? `, gusting ${say("wind.gust")}` : "";
      return `${say("wind.speed")}${from}${gust}, measured aboard.`;
    },
  },
  {
    text: "Is anything wrong?",
    any: Object.values(ALERTS).flatMap((alert) => alert.names),
    answer(boat) {
      const up = isUp(boat.decided);
      const watched = Object.values(boat.decided).filter((one) => one.state !== "off").length;
      const unsure = Object.values(boat.decided).filter((one) => one.state === "cannot tell").length;
      const doubt = unsure ? ` I can't tell about ${unsure}, because the readings are old.` : "";
      if (up.length) return `Yes. ${up.map((id) => `${boat.alertName(id)}: ${boat.decided[id].words}.`.replace("..", ".")).join(" ")}${doubt}`;
      return watched ? `None of the ${watched} alerts you have on is up.${doubt}` : "You have no alerts on, so I'm not looking.";
    },
  },
];

function missingFrom({ needs, any }, boat) {
  if (needs) return needs.filter((name) => !boat.readings[name]);
  return any.some((name) => boat.readings[name]) ? [] : any.slice(0, 1);
}

export const canAnswer = (question, boat) => missingFrom(question, boat).length === 0;

/** boat is the app itself: readings, settings, decided, source, now(), thing(id), alertName(id). */
export async function askMyBoat(text, boat) {
  const question = QUESTIONS.find((one) => one.text === text);
  if (!question) return { words: "I don't have an answer for that one yet.", used: [] };
  const [missing] = missingFrom(question, boat);
  if (missing) {
    const kind = KIT.find((one) => one.things.some((thing) => thing.readings.includes(missing)));
    return { words: `I can't answer that on this boat. Missing: ${labelOf(missing).toLowerCase()}. What would add it: ${kind.adds}`, used: [] };
  }
  const used = new Set();
  const value = (name) => { used.add(name); return boat.readings[name].value; };
  const say = (name) => words(name, value(name), boat.settings.units);
  const answer = await question.answer(boat, value, say);
  const old = [...used].filter((name) => isOld(name, boat.readings[name], boat.now()));
  const age = ago(Math.max(0, ...old.map((name) => ageOf(boat.readings[name], boat.now()))));
  return {
    words: old.length ? `Going by a last reading from ${age}, so this is how she was then: ${answer}` : answer,
    used: [...used].map(labelOf),
  };
}
