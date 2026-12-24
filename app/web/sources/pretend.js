// A pretend boat that runs in the browser. The same three functions as every other source:
// start(onReadings), stop() and history(name, hours). Her switches work too, here in the page: ask(name, on).

import { TABLE } from "../readings.js";
import { BOATS } from "./boats.js";

const EVERY = 2000; // milliseconds between readings
const TURNS = 400; // milliseconds a switch takes
const FROM_INTERNET = /^(forecast|tide)\./;
// What an engine reads when it's stopped. Both warmed up from cold twelve minutes ago.
const COLD = { rpm: 0, coolant: 17, oil_pressure: 0, load: 0, throttle: 0, fuel_rate: 0, voltage: 12.7, boost: 0, intake: 17 };

/** A smooth wander that is nothing at time 0, and different for each name. */
function wander(name, seconds, size) {
  const seed = [...name].reduce((sum, letter) => (sum * 31 + letter.charCodeAt(0)) % 628, 7) / 100;
  const at = (t) => 0.6 * Math.sin(t / 17 + seed) + 0.4 * Math.sin(t / 5 + 2 * seed);
  return (size / 2) * (at(seconds) - at(0));
}

/** Follows a shape's points: how far from now's value it was, some hours ago. */
function along(shape, hours) {
  const h = hours % 24;
  const next = Math.max(1, shape.findIndex(([at]) => at >= h));
  const [[a, from], [b, to]] = [shape[next - 1], shape[next]];
  return from + ((to - from) * (h - a)) / (b - a);
}

const tidy = (value) => Number(value.toFixed(6));

export function pretendBoat(id) {
  const boat = BOATS.find((one) => one.id === id) || BOATS.at(-1);
  const began = Date.now() / 1000;
  let timer;
  let tell;
  let event = null;
  let eventBegan = 0;
  const switched = {}; // what's been switched since the page opened

  /** Where she lies, `hours` before now. */
  function place(now, hours = 0) {
    const turn = 1.1 + 0.5 * Math.sin((now - began) / 90) + 2.2 * Math.sin(hours / 2.1);
    let metres = boat.swing + (hours ? 4 * Math.sin(hours * 1.9) ** 2 : 0);
    if (event?.drags && !hours) metres = Math.min(2000, 60 + 0.3 * (now - eventBegan));
    return {
      "position.latitude": tidy(boat.anchor.latitude + (metres * Math.cos(turn)) / 111195),
      "position.longitude": tidy(boat.anchor.longitude
        + (metres * Math.sin(turn)) / (111195 * Math.cos((boat.anchor.latitude * Math.PI) / 180))),
    };
  }

  function readings(now) {
    const out = {};
    const put = (name, value, reference) => {
      const at = FROM_INTERNET.test(name) ? began + boat.issued : now;
      out[name] = reference ? { value, unit: TABLE[name][0], at, reference } : { value, unit: TABLE[name][0], at };
    };
    for (const [name, value] of Object.entries(place(now))) put(name, value);
    for (const [name, [value, size, reference]] of Object.entries({ ...boat.readings, ...event?.readings })) {
      put(name, size ? tidy(value + wander(name, now - began, size)) : value, reference);
    }
    for (const [name, from] of Object.entries(boat.times || {})) put(name, began + from);
    for (const [name, on] of Object.entries(switched)) put(name, on);
    return out;
  }

  function past(name, value, hours, now) {
    if (name.startsWith("position.")) return place(now, hours)[name];
    const part = name.split(".")[2];
    if (name.startsWith("engine.") && hours > 0.2 && part in COLD) return COLD[part];
    if (boat.shapes?.[name]) return value + along(boat.shapes[name], hours);
    if (name === "battery.house.voltage" && boat.shapes) return value + 0.011 * along(boat.shapes["battery.house.charge"], hours);
    // The tide: four metres between low and high, low water about an hour and a half ago.
    if (name === "depth") return value + 2 * (Math.cos(0.678) - Math.cos(0.678 - (hours / 6.21) * Math.PI));
    const size = boat.readings[name]?.[1] || 0;
    return Math.max(0, value + 2 * wander(name, hours * 40, size));
  }

  const send = () => tell?.(readings(Date.now() / 1000), boat.name);

  const source = {
    id: boat.id,
    name: boat.name,
    pretend: true,
    anchor: boat.anchor,
    events: boat.events.map(({ id: name, label }) => ({ id: name, label })),
    showing: null,
    start(onReadings) {
      tell = onReadings;
      timer = setInterval(send, EVERY);
      send();
    },
    stop() {
      clearInterval(timer);
      tell = null;
    },
    async ask(name, on) {
      if (!/^switch\./.test(name) || !Object.hasOwn(boat.readings, name)) throw new Error("she has no such switch");
      setTimeout(() => { switched[name] = on; send(); }, TURNS);
    },
    async history(name, hours) {
      const now = Date.now() / 1000;
      const latest = readings(now)[name];
      if (!latest || typeof latest.value !== "number") return [];
      const steps = 120;
      return Array.from({ length: steps + 1 }, (_, i) => {
        const back = (hours * (steps - i)) / steps;
        return { at: now - back * 3600, value: tidy(back ? past(name, latest.value, back, now) : latest.value) };
      });
    },
    /** Pretend boats only: start one of `events`, or null to stop. */
    show(name) {
      event = boat.events.find((one) => one.id === name) || null;
      eventBegan = Date.now() / 1000;
      source.showing = event?.id || null;
      send();
    },
  };
  return source;
}
