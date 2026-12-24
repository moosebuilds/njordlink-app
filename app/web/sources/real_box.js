// Real NjordLINK+ reading source.
// Takes a fetchReply() function so this module has no Viam SDK dependency and never writes or sends frames.
// Exposes the app source interface: start(onReadings), stop(), history(name, hours).

import { isNamedSwitch, isPower } from "../readings.js";
import { isNamedMessage, readNamedMessage } from "./named_messages.js";
import { RAPID_PGNS, decodeFrame, distanceMetres, headerTimeNear } from "./nmea2000.js";

const KEY_RE = /^[0-9a-fA-F]{1,6}-[0-9a-fA-F]{1,2}$/;
const DEFAULT_POLL_MS = 2000;
const DEFAULT_FETCH_TIMEOUT_MS = 10000;
const DEFAULT_RAPID_STALE_SEC = 60;
const STAMPED_STALE_SEC = 120; // a translated message's time is only to the minute
const DEFAULT_TIME_WINDOW_SEC = 60;
const DEFAULT_AIS_EXPIRE_SEC = 600;
const DEFAULT_MAX_HISTORY = 12000;
const AIS_PGNS = new Set([129038, 129039, 129794, 129809]);
const VALID_REFERENCES = new Set(["True", "Magnetic"]);
const REFERENCE_NAMES = new Set(["heading", "course"]);

// Units accepted when a Viam sensor returns already-decoded { value, unit } objects.
// This decoded-by-name form is UNMEASURED against a real box; bare numbers without
// a documented unit are skipped rather than guessed.
const KNOWN_UNITS = {
  "position.latitude": { unit: "deg", min: -90, max: 90 },
  "position.longitude": { unit: "deg", min: -180, max: 180 },
  heading: { unit: "deg", min: 0, max: 360 },
  course: { unit: "deg", min: 0, max: 360 },
  speed: { unit: "kn", min: 0, max: 100 },
  depth: { unit: "m", min: 0, max: 12020 },
  "wind.speed": { unit: "kn", min: 0, max: 150 },
  "wind.angle": { unit: "deg", min: 0, max: 360 },
  "wind.direction": { unit: "deg", min: 0, max: 360 },
  "wind.true.speed": { unit: "kn", min: 0, max: 150 },
  "wind.true.angle": { unit: "deg", min: 0, max: 360 },
  "wind.gust": { unit: "kn", min: 0, max: 150 },
  "water.temperature": { unit: "C", min: -5, max: 50 },
  "engine.port.rpm": { unit: "rpm", min: 0, max: 12000 },
  "engine.starboard.rpm": { unit: "rpm", min: 0, max: 12000 },
  "engine.port.coolant": { unit: "C", min: -40, max: 200 },
  "engine.starboard.coolant": { unit: "C", min: -40, max: 200 },
  "engine.port.oil_pressure": { unit: "kPa", min: 0, max: 2000 },
  "engine.starboard.oil_pressure": { unit: "kPa", min: 0, max: 2000 },
  "engine.port.load": { unit: "%", min: 0, max: 125 },
  "engine.starboard.load": { unit: "%", min: 0, max: 125 },
  "engine.port.fuel_rate": { unit: "L/h", min: 0, max: 2000 },
  "engine.starboard.fuel_rate": { unit: "L/h", min: 0, max: 2000 },
  "engine.port.hours": { unit: "h", min: 0, max: 200000 },
  "engine.starboard.hours": { unit: "h", min: 0, max: 200000 },
  "engine.port.throttle": { unit: "%", min: 0, max: 100 },
  "engine.starboard.throttle": { unit: "%", min: 0, max: 100 },
  "engine.port.boost": { unit: "kPa", min: 0, max: 500 },
  "engine.starboard.boost": { unit: "kPa", min: 0, max: 500 },
  "engine.port.intake": { unit: "C", min: -40, max: 200 },
  "engine.starboard.intake": { unit: "C", min: -40, max: 200 },
  "engine.port.voltage": { unit: "V", min: 0, max: 100 },
  "engine.starboard.voltage": { unit: "V", min: 0, max: 100 },
  "engine.port.faults": { unit: "text", type: "text" },
  "engine.starboard.faults": { unit: "text", type: "text" },
  "battery.house.voltage": { unit: "V", min: 0, max: 100 },
  "battery.start.voltage": { unit: "V", min: 0, max: 100 },
  "battery.house.current": { unit: "A", min: -2000, max: 2000 },
  "battery.start.current": { unit: "A", min: -2000, max: 2000 },
  "battery.house.power": { unit: "W", min: -100000, max: 100000 },
  "battery.house.charge": { unit: "%", min: 0, max: 100 },
  "battery.start.charge": { unit: "%", min: 0, max: 100 },
  "tank.fuel.level": { unit: "%", min: 0, max: 100 },
  "tank.water.level": { unit: "%", min: 0, max: 100 },
  "tank.waste.level": { unit: "%", min: 0, max: 100 },
  "bilge.pump.running": { unit: "on/off", type: "boolean" },
  "bilge.high_water": { unit: "on/off", type: "boolean" },
  "shore.connected": { unit: "on/off", type: "boolean" },
  "generator.running": { unit: "on/off", type: "boolean" },
  "solar.power": { unit: "W", min: 0, max: 50000 },
  "solar.today": { unit: "kWh", min: 0, max: 1000 },
};

const A_SWITCH = { unit: "on/off", type: "boolean" }; // switch.<id>, from a program that gives its switches names
const A_POWER = { unit: "W", min: -100000, max: 100000 }; // power.<id>, what goes through that switch

function isFiniteNumber(v) {
  return typeof v === "number" && Number.isFinite(v);
}

function isPlainObject(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

function resolveTimestamp(candidateAt, arrivedAt, windowSec) {
  if (isFiniteNumber(candidateAt) && Math.abs(candidateAt - arrivedAt) <= windowSec) {
    return candidateAt;
  }
  return arrivedAt;
}

/**
 * Decode already-decoded fields where the unit is known (UNMEASURED against a real box):
 * coordinate, compass_heading, or explicit { value, unit } objects.
 */
function decodeNamedField(key, val, arrivedAt, windowSec) {
  const out = [];

  // Viam MovementSensor GetPosition returns GeoPoint (latitude, longitude); GetReadings keys are sensor-dependent.
  if (key === "coordinate" && isPlainObject(val)) {
    if (isFiniteNumber(val.latitude) && val.latitude >= -90 && val.latitude <= 90) {
      out.push({ name: "position.latitude", value: val.latitude, unit: "deg", at: arrivedAt });
    }
    if (isFiniteNumber(val.longitude) && val.longitude >= -180 && val.longitude <= 180) {
      out.push({ name: "position.longitude", value: val.longitude, unit: "deg", at: arrivedAt });
    }
    return out;
  }

  // Viam MovementSensor GetCompassHeading returns degrees without specifying true or magnetic north, so no reference is set.
  if (key === "compass_heading" && isFiniteNumber(val) && val >= 0 && val <= 360) {
    const deg = val === 360 ? 0 : Math.round(val * 100) / 100;
    out.push({ name: "heading", value: deg, unit: "deg", at: arrivedAt });
    return out;
  }

  // Explicit { value, unit, at?, reference? } entry matching a known reading name and unit.
  const spec = KNOWN_UNITS[key] || (isNamedSwitch(key) ? A_SWITCH : isPower(key) ? A_POWER : null);
  if (spec && isPlainObject(val) && val.unit === spec.unit) {
    // A reader that has lost its engine or battery keeps the last figure with its old time. However old that is, it's
    // the truth, and a new time would show a dead figure as live.
    const isPast = isFiniteNumber(val.at) && val.at <= arrivedAt;
    const at = isPast ? val.at : resolveTimestamp(val.at, arrivedAt, windowSec);
    if (spec.type === "text") {
      if (typeof val.value === "string" && val.value.trim() !== "") {
        out.push({ name: key, value: val.value, unit: spec.unit, at });
      }
    } else if (spec.type === "boolean") {
      if (typeof val.value === "boolean") {
        out.push({ name: key, value: val.value, unit: spec.unit, at, ...(spec === A_SWITCH ? { label: val.label } : {}) });
      } else if (spec === A_SWITCH && val.value === null && typeof val.trouble === "string") {
        // The program knows of this switch and has never been able to read it. That isn't off.
        out.push({ name: key, value: null, unit: spec.unit, at, label: val.label, trouble: val.trouble });
      }
    } else if (isFiniteNumber(val.value) && val.value >= spec.min && val.value <= spec.max) {
      const entry = { name: key, value: val.value, unit: spec.unit, at };
      if (REFERENCE_NAMES.has(key) && VALID_REFERENCES.has(val.reference)) {
        entry.reference = val.reference;
      }
      out.push(entry);
    }
  }

  return out;
}

/**
 * Create a real NjordLINK+ source backed by `fetchReply()`.
 *
 * @param {() => Promise<Record<string, unknown>> | Record<string, unknown>} fetchReply
 * @param {object} [options]
 * @param {number} [options.pollMs=2000]
 * @param {number} [options.fetchTimeoutMs=10000]
 * @param {() => number} [options.now] - Current Unix timestamp in seconds.
 * @param {number} [options.rapidStaleSec=60]
 * @param {number} [options.aisExpireSec=600]
 * @param {number} [options.maxHistoryPoints=12000]
 */
export function createRealBoxSource(fetchReply, options = {}) {
  const pollMs = options.pollMs ?? DEFAULT_POLL_MS;
  const fetchTimeoutMs = options.fetchTimeoutMs ?? DEFAULT_FETCH_TIMEOUT_MS;
  const now = options.now ?? (() => Date.now() / 1000);
  const rapidStaleSec = options.rapidStaleSec ?? DEFAULT_RAPID_STALE_SEC;
  const timeWindowSec = options.timeWindowSec ?? DEFAULT_TIME_WINDOW_SEC;
  const aisExpireSec = options.aisExpireSec ?? DEFAULT_AIS_EXPIRE_SEC;
  const maxHistoryPoints = options.maxHistoryPoints ?? DEFAULT_MAX_HISTORY;

  let running = false;
  let runId = 0;
  let timerId = null;
  let listener = null;

  // Per-key cache to detect stuck rapid frames (> rapidStaleSec) and repeated AIS frames.
  const lastFrameByKey = new Map();
  // AIS targets keyed by MMSI: { latitude?, longitude?, name?, at }.
  const aisTargets = new Map();
  // Own latest position for nearest-boat AIS distance.
  let ownPos = { latitude: null, longitude: null, latAt: 0, lonAt: 0, at: 0 };
  // In-memory history per reading name: Array<{ at, value }>.
  const historyByName = new Map();

  const counters = {
    decoded: 0,
    skipped: 0,
    badKey: 0,
    badBase64: 0,
    tooShort: 0,
    pgnMismatch: 0,
    lengthMismatch: 0,
    unknownPgn: 0,
    emptyReplies: 0,
    fetchErrors: 0,
    listenerErrors: 0,
  };

  function recordHistory(name, value, at) {
    if (typeof value !== "number" && typeof value !== "boolean") return;
    let list = historyByName.get(name);
    if (!list) {
      list = [];
      historyByName.set(name, list);
    }
    const prev = list.length > 0 ? list[list.length - 1] : null;
    if (prev && (at < prev.at || (prev.at === at && prev.value === value))) return;
    list.push({ at, value });
    if (list.length > maxHistoryPoints) {
      const recentCutoff = at - 3600;
      const thinned = [];
      let lastMinute = null;
      for (const pt of list) {
        if (pt.at < recentCutoff) {
          const minute = Math.floor(pt.at / 60);
          if (minute === lastMinute) continue;
          lastMinute = minute;
        }
        thinned.push(pt);
      }
      if (thinned.length > maxHistoryPoints) {
        thinned.splice(0, thinned.length - maxHistoryPoints);
      }
      historyByName.set(name, thinned);
    }
  }

  function updateAisFromReadings(readings, at) {
    let mmsi = null;
    let lat = null;
    let lon = null;
    let name = null;
    for (const r of readings) {
      if (r.name === "ais.target.mmsi") mmsi = r.value;
      else if (r.name === "ais.target.latitude") lat = r.value;
      else if (r.name === "ais.target.longitude") lon = r.value;
      else if (r.name === "ais.target.name") name = r.value;
    }
    if (mmsi === null) return;
    const prev = aisTargets.get(mmsi);
    const mergedAt = prev ? Math.max(prev.at, at) : at;
    aisTargets.set(mmsi, {
      latitude: lat !== null ? lat : prev?.latitude ?? null,
      longitude: lon !== null ? lon : prev?.longitude ?? null,
      name: name !== null ? name : prev?.name ?? null,
      at: mergedAt,
    });
  }

  function computeNearestAis(arrivedAt) {
    for (const [mmsi, target] of aisTargets.entries()) {
      if (arrivedAt - target.at > aisExpireSec) {
        aisTargets.delete(mmsi);
      }
    }
    if (ownPos.latitude === null || ownPos.longitude === null) return null;
    let best = null;
    let bestDist = Infinity;
    for (const target of aisTargets.values()) {
      if (target.latitude === null || target.longitude === null) continue;
      const dist = distanceMetres(ownPos.latitude, ownPos.longitude, target.latitude, target.longitude);
      if (dist < bestDist) {
        bestDist = dist;
        best = target;
      }
    }
    if (!best || !Number.isFinite(bestDist)) return null;
    return {
      distance: Math.round(bestDist),
      name: best.name,
      at: Math.min(ownPos.at, best.at),
    };
  }

  function ingest(reply) {
    const arrivedAt = now();
    if (!isPlainObject(reply)) {
      counters.emptyReplies += 1;
      return {};
    }
    const entries = Object.entries(reply);
    if (entries.length === 0) {
      counters.emptyReplies += 1;
      return {};
    }

    const out = {};
    const frozenWinners = new Set();
    let sawAis = false;

    function offer(r, at, frozen) {
      const existing = out[r.name];
      if (existing && existing.at > at) return;
      const entry = { value: r.value, unit: r.unit, at };
      if (r.reference && VALID_REFERENCES.has(r.reference)) {
        entry.reference = r.reference;
      }
      if (typeof r.label === "string") entry.label = r.label;
      if (typeof r.trouble === "string") entry.trouble = r.trouble;
      out[r.name] = entry;
      if (frozen) frozenWinners.add(r.name);
      else frozenWinners.delete(r.name);
    }

    // A box keeps the last of every message for days. Its newest one says what time it thinks it is, right or wrong,
    // and how far the others are behind that is how old they are.
    const translated = new Map();
    let newest = null;
    for (const [key, val] of entries) {
      if (!isNamedMessage(key, val)) continue;
      const res = readNamedMessage(key, val);
      translated.set(key, res);
      if (isFiniteNumber(res.stamp) && (newest === null || res.stamp > newest)) newest = res.stamp;
    }

    for (const [key, val] of entries) {
      // A message comes as a binary frame, "<PGN hex>-<source hex>": "<base64>", or already translated.
      const isFrame = KEY_RE.test(key) && typeof val === "string";
      if (isFrame || translated.has(key)) {
        const res = isFrame ? decodeFrame(key, val) : translated.get(key);
        if (!res.ok) {
          counters.skipped += 1;
          if (res.reason && res.reason in counters) {
            counters[res.reason] += 1;
          }
          continue;
        }
        counters.decoded += 1;
        if (res.readings.length === 0) continue;

        const raw = isFrame ? val : res.raw;
        let candidateAt = null;
        if (isFrame) {
          candidateAt = res.frameTime !== null ? res.frameTime : headerTimeNear(res.headerView, arrivedAt, timeWindowSec);
        }
        let at = resolveTimestamp(candidateAt, arrivedAt, timeWindowSec);
        let frozen = false;
        const stamped = isFiniteNumber(res.stamp);
        const behind = stamped ? newest - res.stamp : 0;
        const past = behind >= STAMPED_STALE_SEC ? arrivedAt - behind : null;

        if (AIS_PGNS.has(res.pgn)) {
          const prev = lastFrameByKey.get(key);
          if (prev && prev.raw === raw) {
            at = prev.firstSeenAt;
          } else {
            at = past ?? at;
            lastFrameByKey.set(key, { raw, firstSeenAt: at });
          }
          updateAisFromReadings(res.readings, at);
          sawAis = true;
          continue;
        }

        // A message with a real time changes every minute while its sender is alive, so any kind can go stale.
        // Without one, only the kinds sent every second or so can be told from a figure that is just steady.
        if (stamped || RAPID_PGNS.has(res.pgn)) {
          const prev = lastFrameByKey.get(key);
          if (prev && prev.raw === raw) {
            if (arrivedAt - prev.firstSeenAt > (stamped ? STAMPED_STALE_SEC : rapidStaleSec)) {
              at = prev.firstSeenAt;
              frozen = true;
            }
          } else {
            lastFrameByKey.set(key, { raw, firstSeenAt: past ?? arrivedAt });
          }
          if (past !== null) {
            at = lastFrameByKey.get(key).firstSeenAt;
            frozen = true;
          }
        }

        for (const r of res.readings) {
          offer(r, at, frozen);
        }
        continue;
      }

      // If key looks like a hex frame key but value is not a string, count as bad frame.
      if (KEY_RE.test(key)) {
        counters.skipped += 1;
        counters.badBase64 += 1;
        continue;
      }

      // Unmeasured decoded-by-name form: accept only documented Viam fields or explicit { value, unit }.
      const named = decodeNamedField(key, val, arrivedAt, timeWindowSec);
      if (named.length > 0) {
        counters.decoded += 1;
        for (const r of named) {
          offer(r, r.at, false);
        }
      } else {
        counters.skipped += 1;
      }
    }

    for (const [name, reading] of Object.entries(out)) {
      if (!frozenWinners.has(name)) {
        recordHistory(name, reading.value, reading.at);
      }
    }
    const latWinner = out["position.latitude"];
    if (latWinner && latWinner.at >= ownPos.latAt) {
      ownPos.latitude = latWinner.value;
      ownPos.latAt = latWinner.at;
    }
    const lonWinner = out["position.longitude"];
    if (lonWinner && lonWinner.at >= ownPos.lonAt) {
      ownPos.longitude = lonWinner.value;
      ownPos.lonAt = lonWinner.at;
    }
    if (ownPos.latitude !== null && ownPos.longitude !== null) {
      ownPos.at = Math.min(ownPos.latAt, ownPos.lonAt);
    }

    if (sawAis || aisTargets.size > 0) {
      const nearest = computeNearestAis(arrivedAt);
      if (nearest) {
        out["ais.nearest.distance"] = { value: nearest.distance, unit: "m", at: nearest.at };
        recordHistory("ais.nearest.distance", nearest.distance, nearest.at);
        if (nearest.name) {
          out["ais.nearest.name"] = { value: nearest.name, unit: "text", at: nearest.at };
        }
      }
    }

    return out;
  }

  function fetchWithTimeout() {
    let fetchPromise;
    try {
      fetchPromise = Promise.resolve(fetchReply());
    } catch (err) {
      return Promise.reject(err);
    }
    if (!(fetchTimeoutMs > 0) || !Number.isFinite(fetchTimeoutMs)) {
      return fetchPromise;
    }
    return new Promise((resolve, reject) => {
      let settled = false;
      const timeoutId = setTimeout(() => {
        if (settled) return;
        settled = true;
        reject(new Error("fetch timeout"));
      }, fetchTimeoutMs);
      fetchPromise.then(
        (val) => {
          if (settled) return;
          settled = true;
          clearTimeout(timeoutId);
          resolve(val);
        },
        (err) => {
          if (settled) return;
          settled = true;
          clearTimeout(timeoutId);
          reject(err);
        },
      );
    });
  }

  async function pollInternal(expectedRun) {
    let reply;
    try {
      reply = await fetchWithTimeout();
    } catch {
      if (expectedRun !== null && (!running || expectedRun !== runId)) return {};
      counters.fetchErrors += 1;
      return {};
    }
    if (expectedRun !== null && (!running || expectedRun !== runId)) return {};
    const readings = ingest(reply);
    if (listener && Object.keys(readings).length > 0) {
      try {
        listener(readings);
      } catch {
        counters.listenerErrors += 1;
      }
    }
    return readings;
  }

  function pollOnce() {
    return pollInternal(null);
  }

  function scheduleNext(myRun) {
    if (!running || myRun !== runId) return;
    timerId = setTimeout(async () => {
      timerId = null;
      if (!running || myRun !== runId) return;
      await pollInternal(myRun);
      if (running && myRun === runId) {
        scheduleNext(myRun);
      }
    }, pollMs);
  }

  return {
    start(onReadings) {
      listener = typeof onReadings === "function" ? onReadings : null;
      if (running) return;
      running = true;
      runId += 1;
      const myRun = runId;
      pollInternal(myRun).then(() => {
        if (running && myRun === runId) {
          scheduleNext(myRun);
        }
      });
    },

    stop() {
      running = false;
      runId += 1;
      listener = null;
      if (timerId !== null) {
        clearTimeout(timerId);
        timerId = null;
      }
    },

    history(name, hours) {
      if (typeof name !== "string" || !isFiniteNumber(hours) || hours <= 0) return [];
      const list = historyByName.get(name);
      if (!list || list.length === 0) return [];
      const cutoff = now() - hours * 3600;
      return list.filter((p) => p.at >= cutoff).map((p) => ({ at: p.at, value: p.value }));
    },

    pollOnce,
    ingest,
    stats() {
      return { ...counters };
    },
  };
}

export default createRealBoxSource;
