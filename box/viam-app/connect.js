// Joins the app to a box through Viam. Runs before app.js and leaves it one thing: window.BOAT_VIA_VIAM.
// It asks the box what sensors it has, and asks those for their readings. Nothing here can change anything aboard.
(() => {
  "use strict";
  const PREFERRED = "all-pgn"; // the sensor's name in the settings this package and Digital Yacht's 2025 ones use
  const GIVE_UP = 30000; // milliseconds for the link and an answer. The app says it's quiet long before this
  const MESSAGE = /^(\d{5,6}-\d+(-\d+)?|[0-9a-f]{4,5}-[0-9a-f]{2})$/i; // how a sensor that sends NMEA 2000 messages names them

  /** Viam signs the owner in, then leaves the machine's address and key in a cookie named by the machine. */
  function signedIn() {
    const wanted = decodeURIComponent(location.pathname.match(/\/machine\/([^/]+)/)?.[1] || "");
    for (const part of document.cookie.split(";")) {
      const [name, ...value] = part.trim().split("=");
      try {
        const it = JSON.parse(decodeURIComponent(value.join("=")));
        if (it?.hostname && it.credentials && [name, it.machineId, it.hostname].includes(wanted || name)) return it;
      } catch { /* somebody else's cookie */ }
    }
    return null;
  }

  const machine = signedIn();
  if (!machine) {
    // At a box's address without its key: say it isn't answering. A pretend boat here could be taken for the real one.
    const asked = location.pathname.match(/\/machine\/([^/]+)/)?.[1];
    if (asked) window.BOAT_VIA_VIAM = { address: asked, fetchReply: async () => { throw new Error("not signed in to this box"); } };
    return;
  }

  let link = null;

  async function dial() {
    const robot = await sdk.createRobotClient({
      host: machine.hostname,
      credentials: machine.credentials,
      signalingAddress: "https://app.viam.com:443",
      dialTimeoutMs: 20000,
      noReconnect: true,
    });
    const names = (await robot.resourceNames()).filter((r) => r.type === "component" && r.subtype === "sensor").map((r) => r.name);
    names.sort((a, b) => (b === PREFERRED) - (a === PREFERRED));
    return { robot, sensors: names.map((name) => new sdk.SensorClient(robot, name)), found: null };
  }

  function within(call) {
    let timer;
    const late = new Promise((_, no) => { timer = setTimeout(() => no(new Error("no answer from the box")), GIVE_UP); });
    return Promise.race([call, late]).finally(() => clearTimeout(timer));
  }

  /** The first sensor that sends NMEA 2000 messages is the one, and it's kept for as long as the link lasts. */
  async function ask(on) {
    if (on.found) return on.found.getReadings();
    let problem = new Error("the box has no sensor that sends NMEA 2000 messages");
    for (const sensor of on.sensors) {
      try {
        const reply = await sensor.getReadings();
        if (Object.keys(reply).some((key) => MESSAGE.test(key))) {
          on.found = sensor;
          return reply;
        }
      } catch (error) { problem = error; }
    }
    throw problem;
  }

  window.BOAT_VIA_VIAM = {
    address: machine.hostname,
    async fetchReply() {
      const mine = link ||= dial();
      try {
        return await within(mine.then(ask));
      } catch (error) {
        if (link === mine) link = null; // dial again next time
        mine.then(({ robot }) => robot.disconnect()).catch(() => {});
        console.warn("Viam:", String(error?.message || error).replaceAll(machine.credentials.payload, "<key>"));
        throw error;
      }
    },
  };
})();
