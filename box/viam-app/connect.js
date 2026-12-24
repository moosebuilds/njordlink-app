// Joins the app to a box through Viam. Runs before app.js and leaves it one thing: window.BOAT_VIA_VIAM.
// It asks the box what sensors it has, asks them all for their readings, and hands the app one reply made of theirs.
// It can also ask for one switch to go on or off, by a name the box itself has just sent. It can send nothing else, and it
// never sends by itself: ask() runs when the app calls it, once for each call.
(() => {
  "use strict";
  const PREFERRED = "all-pgn"; // the sensor's name in the settings this package and Digital Yacht's 2025 ones use
  const GIVE_UP = 30000; // milliseconds for the link and an answer. The app says it's quiet long before this
  const MISSED = 12000; // for one try at the link. The box drops a try after 10 s, so waiting longer only delays the next
  const STUCK = 15000; // for a whole try, its sign-in and first look too. The next one gets twice as long, for a slow link
  const ONE_SENSOR = 6000; // for one sensor's answer. The app waits 10 s for them all, so a stuck one can't cost it the rest
  const LOOK_AGAIN = 60000; // between looks for a sensor that's new, or that has sent the app nothing yet
  const MESSAGE = /^(\d{5,6}-\d+(-\d+)?|[0-9a-f]{4,5}-[0-9a-f]{2})$/i; // how a sensor that sends NMEA 2000 messages names them
  const SENDER = "sender"; // the part of those settings that puts a message on the boat's network
  const BANK_SAYS = 127501; // NMEA 2000: a bank of up to 28 switches says how each one is
  const BANK_ORDER = 127502; // the order that changes it
  const ONE_ORDER = 8000; // for the box to take an order. The app says "No answer" at 10 s
  const NAMES_WAIT = 2000; // for this computer's own switch names file; missing or slow means none

  /** Viam signs the owner in, then leaves the machine's address and key in a cookie named by the machine. */
  function signedIn() {
    const wanted = decodeURIComponent(location.pathname.match(/\/machine\/([^/]+)/)?.[1] || "");
    for (const part of document.cookie.split(";")) {
      const [name, ...value] = part.trim().split("=");
      try {
        const it = JSON.parse(decodeURIComponent(value.join("=")));
        const whole = it?.hostname && typeof it.hostname === "string" && it.credentials && typeof it.credentials === "object";
        if (whole && [name, it.machineId, it.hostname].includes(wanted || name)) return it;
      } catch { /* somebody else's cookie */ }
    }
    return null;
  }

  const machine = window.BOAT_BOX || signedIn(); // BOAT_BOX is from a page that has its own way of signing in
  if (!machine) {
    // At a box's address without its key: say it isn't answering. A pretend boat here could be taken for the real one.
    const asked = location.pathname.match(/\/machine\/([^/]+)/)?.[1];
    if (asked) window.BOAT_VIA_VIAM = { address: asked, signedOut: true, fetchReply: async () => { throw new Error("not signed in to this box"); } };
    return;
  }

  let link = null;
  let stuck = 0; // tries in a row that came to nothing
  let latest = null; // the link the last reply came over, with the switches in it

  async function dial() {
    const robot = await sdk.createRobotClient({
      host: machine.hostname,
      credentials: machine.credentials,
      signalingAddress: "https://app.viam.com:443",
      dialTimeoutMs: MISSED,
      noReconnect: true,
    });
    const on = { robot, sensors: [], sender: null, looked: 0, switches: new Map() };
    await look(on);
    return on;
  }

  /** One try at the link, given up for everyone waiting on it at once. If it gets through after that, it's hung up. */
  function join() {
    const trying = dial();
    const joined = within(trying, stuck ? 2 * STUCK : STUCK);
    joined.then(() => { stuck = 0; }, () => {
      stuck += 1;
      trying.then(({ robot }) => robot.disconnect()).catch(() => {});
    });
    return joined;
  }

  /** See what sensors the box has now: a program may have been sent to it since. `useful` is one the app has had something from. */
  async function look(on) {
    on.looked = Date.now();
    const { robot } = on;
    const parts = (await robot.resourceNames()).filter((r) => r.type === "component");
    const names = parts.filter((r) => r.subtype === "sensor").map((r) => r.name);
    names.sort((a, b) => (b === PREFERRED) - (a === PREFERRED));
    on.sensors = names.map((name) => on.sensors.find((one) => one.name === name)
      || { name, sensor: new sdk.SensorClient(robot, name), useful: false, asked: 0 });
    on.sender = parts.some((r) => r.subtype === "generic" && r.name === SENDER) ? new sdk.GenericComponentClient(robot, SENDER) : null;
  }

  function within(call, limit = GIVE_UP) {
    let timer;
    const late = new Promise((_, no) => { timer = setTimeout(() => no(new Error("no answer from the box")), limit); });
    return Promise.race([call, late]).finally(() => clearTimeout(timer));
  }

  /** An app reading comes as { value, unit, at }. sources/real_box.js in the app knows the names and checks each one. */
  const isReading = (it) => typeof it?.unit === "string" && "value" in it;

  /** The bank a 127501 message is from and the switches it speaks for, or null. It comes translated or as a raw frame. */
  function bankIn(key, it) {
    try {
      let bank;
      let known;
      if (typeof it === "string") {
        if (parseInt(key, 16) !== BANK_SAYS) return null;
        const bytes = Uint8Array.from(atob(it), (c) => c.charCodeAt(0));
        const length = bytes[24] + bytes[25] * 256; // a 32-byte heading, with the message's length in it, then the message
        const said = bytes.slice(32, 32 + Math.min(length, 8));
        bank = said[0];
        known = (n) => (said[1 + ((n - 1) >> 2)] >> (2 * ((n - 1) % 4)) & 3) < 2 && 1 + ((n - 1) >> 2) < said.length;
      } else {
        if (it?.pgn !== BANK_SAYS) return null;
        const fields = Object.fromEntries(Object.entries(it).map(([name, value]) => [name.toLowerCase().replace(/[^a-z0-9]/g, ""), value]));
        bank = fields.instance;
        known = (n) => ["On", "Off"].includes(fields[`indicator${n}`]);
      }
      if (!Number.isInteger(bank) || bank < 0 || bank > 252) return null;
      return { bank, numbers: Array.from({ length: 28 }, (_, i) => i + 1).filter(known) };
    } catch {
      return null; // not a message after all
    }
  }

  /** Every switch in a reply, by the name the app gives it, with where an order for it goes. */
  function switchesIn(all, from) {
    const there = new Map();
    for (const [key, it] of Object.entries(all)) {
      const said = MESSAGE.test(key) && bankIn(key, it);
      if (said) said.numbers.forEach((n) => there.set(`switch.${said.bank}.${n}`, { bank: said.bank, n }));
      // A program's own switch is switch.<id>. An id is never a number alone.
      const id = /^switch\.(?=[0-9_]*[a-z_])([a-z0-9_]+)$/.exec(key)?.[1];
      if (id && it?.unit === "on/off" && typeof it.value === "boolean") there.set(key, { id, sensor: from[key] });
    }
    return there;
  }

  /** Every useful sensor's answer, side by side, as one reply. One that fails loses only its own part. */
  async function ask(on) {
    const now = Date.now();
    if (now - on.looked >= LOOK_AGAIN) look(on).catch(() => {}); // what it finds is asked next time
    const due = on.sensors.filter((one) => one.useful || now - one.asked >= LOOK_AGAIN);
    let problem = new Error("the box has no sensor that sends anything this app can read");
    const replies = await Promise.all(due.map(async (one) => {
      one.asked = now;
      const { sensor } = one;
      try {
        const reply = await within(sensor.getReadings(), ONE_SENSOR);
        one.useful ||= Object.entries(reply).some(([key, it]) => MESSAGE.test(key) || isReading(it));
        return one.useful ? { sensor, reply } : null;
      } catch (error) {
        problem = error;
        return null;
      }
    }));
    const answered = replies.filter(Boolean);
    if (!answered.length) throw problem;
    const all = {};
    const from = {};
    for (const { sensor, reply } of answered) {
      for (const [key, it] of Object.entries(reply)) {
        // The first sensor to send a message keeps it. Of two readings with one name, the later one is right.
        if (Object.hasOwn(all, key) && (MESSAGE.test(key) || !(it?.at > all[key]?.at))) continue;
        all[key] = it;
        from[key] = sensor;
      }
    }
    on.switches = switchesIn(all, from);
    latest = on;
    return all;
  }

  /** Ask for one switch to go on or off. It says only that the box took the order: a later reading says if she did it. */
  async function order(name, on) {
    const box = latest;
    const it = box?.switches.get(name);
    if (!it || typeof on !== "boolean") throw new Error("the box has no such switch");
    const numbered = it.n !== undefined;
    const sensor = numbered ? box.sender : it.sensor;
    if (!sensor) throw new Error("the box has no sender");
    // An order names one switch. Every other one in the bank goes as "leave it alone".
    const command = numbered
      ? { pgn: BANK_ORDER, src: 255, fields: { Instance: it.bank, [`Switch${it.n}`]: on ? "On" : "Off" } }
      : { switch: it.id, on };
    const reply = await within(sensor.doCommand(command), ONE_ORDER);
    if (reply?.[numbered ? "sent" : "asked"] !== true) throw new Error("the box didn't take it");
  }

  const ownSwitchNames = Object.create(null);
  const local = location.hostname === "127.0.0.1" || location.hostname === "localhost";
  const namesReady = local
    ? within(fetch("/switch-names.json", { cache: "no-store" })
      .then((reply) => (reply.ok ? reply.json() : null))
      .then((it) => {
        if (!it || typeof it !== "object" || Array.isArray(it)) return;
        for (const [key, value] of Object.entries(it)) {
          if (/^switch\.1\.([1-9]|1\d|2[0-8])$/.test(key) && typeof value === "string") {
            const clean = value.trim();
            if (clean && clean.length <= 40) ownSwitchNames[key] = clean;
          }
        }
      }), NAMES_WAIT).catch(() => {})
    : Promise.resolve();

  window.BOAT_VIA_VIAM = {
    address: machine.hostname,
    switchNames: ownSwitchNames,
    async fetchReply() {
      await namesReady;
      const mine = link ||= join();
      try {
        return await within(mine.then(ask));
      } catch (error) {
        if (link === mine) link = latest = null; // dial again next time
        mine.then(({ robot }) => robot.disconnect()).catch(() => {});
        console.warn("Viam:", String(error?.message || error).replaceAll(machine.credentials.payload, "<key>"));
        throw error;
      }
    },
    ask: order,
    /** False when a numbered switch has nothing to send its order: the box has no `sender`. */
    canAsk: (name) => !latest || latest.switches.get(name)?.n === undefined || Boolean(latest.sender),
  };
})();
