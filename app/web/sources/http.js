// A boat that answers GET /readings and GET /history, in the shape the recipes use.
// When it stops answering this says nothing at all, and the app notices the quiet.

const EVERY = 2000; // milliseconds
const GIVE_UP = 5000;
const KEEP = 60000; // how long one /history reply is used for
// The names /history carries, and what it calls them.
const STORED = { "position.latitude": "latitude", "position.longitude": "longitude", "speed": "speed" };

async function get(address) {
  const reply = await fetch(address, { signal: AbortSignal.timeout(GIVE_UP), cache: "no-store", credentials: "omit" });
  if (!reply.ok) throw new Error(`answered ${reply.status}`);
  return reply.json();
}

export function httpBoat(address) {
  const base = address.replace(/\/+$/, "");
  let timer;
  let running = false;
  let stored = null;

  const source = {
    id: `http-${base.replace(/[^a-z0-9]+/gi, "-")}`,
    name: "",
    pretend: false,
    start(onReadings) {
      running = true;
      const ask = async () => {
        try {
          const reply = await get(`${base}/readings`);
          if (running && reply && typeof reply.readings === "object" && reply.readings) {
            source.pretend = Boolean(reply.pretend);
            source.name = typeof reply.boat === "string" ? reply.boat.slice(0, 40) : "";
            onReadings(reply.readings, source.name);
          }
        } catch { /* no answer this time: ask again */ }
        if (running) timer = setTimeout(ask, EVERY);
      };
      ask();
    },
    stop() {
      running = false;
      clearTimeout(timer);
    },
    async history(name, hours) {
      if (!STORED[name]) return [];
      const now = Date.now();
      if (!stored || now - stored.asked > KEEP) stored = { asked: now, reply: get(`${base}/history`).catch(() => null) };
      const reply = await stored.reply;
      return (Array.isArray(reply?.points) ? reply.points : [])
        .map((point) => ({ at: point?.at, value: point?.[STORED[name]] }))
        .filter((p) => Number.isFinite(p.at) && Number.isFinite(p.value) && p.at >= now / 1000 - hours * 3600);
    },
  };
  return source;
}
