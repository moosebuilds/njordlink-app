// Pure NMEA 2000 decoder for NjordLINK+ frames.
// Read-only: decodes incoming frames into app readings; never builds or sends frames.
//
// NjordLINK+ frame wrapper (unpacked from a July 2025 recording):
//   Bytes  0..3 : PGN, uint32 little-endian
//   Bytes  4..23: timestamps and padding (not relied on; 2025 firmware sent 1 Jan 2000)
//   Bytes 24..25: payload length, uint16 little-endian
//   Bytes 26..31: addressing and priority
//   Bytes 32..  : NMEA 2000 message payload
//
// PGN field layouts follow the public CANboat NMEA 2000 database (canboat/canboat pgns.json)
// and NMEA 2000 Appendix B / ISO 11783-7 sentinel conventions.

const HEADER_LEN = 32;
const KEY_RE = /^([0-9a-fA-F]{1,6})-([0-9a-fA-F]{1,2})$/;
const BASE64_RE = /^[A-Za-z0-9+/]+={0,2}$/;
const RAD_TO_DEG = 180 / Math.PI;
const MPS_TO_KN = 3600 / 1852;
const KELVIN_OFFSET = 273.15;
const TWO_PI = 2 * Math.PI;

// Rapid message types that transmit at <= 1 s intervals on an active bus.
// Used by real_box.js to mark an identical frame old after 60 s.
export const RAPID_PGNS = new Set([
  127250, // Vessel Heading
  127488, // Engine Parameters, Rapid Update
  127489, // Engine Parameters, Dynamic
  128267, // Water Depth
  129025, // Position, Rapid Update
  129026, // COG & SOG, Rapid Update
  129029, // GNSS Position Data
  130306, // Wind Data
]);

export const FLUID_TYPES = {
  0: "fuel",
  1: "water",
  2: "grey",
  3: "livewell",
  4: "oil",
  5: "waste",
  6: "gasoline",
};

// CANboat / NMEA 2000 temperature source table (PGNs 130312, 130316).
export const TEMP_SOURCES = {
  0: { name: "water", min: -5, max: 50 },
  1: { name: "air", min: -50, max: 80 },
  2: { name: "cabin", min: -40, max: 80 },
  3: { name: "engine_room", min: -40, max: 150 },
  4: { name: "main_cabin", min: -40, max: 80 },
  5: { name: "livewell", min: -5, max: 50 },
  6: { name: "baitwell", min: -5, max: 50 },
  7: { name: "fridge", min: -30, max: 50 },
  8: { name: "heating", min: -20, max: 150 },
  9: { name: "dew_point", min: -50, max: 60 },
  10: { name: "wind_chill", min: -60, max: 60 },
  11: { name: "wind_chill.theoretical", min: -60, max: 60 },
  12: { name: "heat_index", min: -50, max: 80 },
  13: { name: "freezer", min: -60, max: 40 },
  14: { name: "exhaust", min: -50, max: 1200 },
  15: { name: "shaft_seal", min: -20, max: 200 },
};

function round2(n) {
  return Math.round(n * 100) / 100;
}

function round3(n) {
  return Math.round(n * 1000) / 1000;
}

function inRange(val, min, max) {
  return Number.isFinite(val) && val >= min && val <= max;
}

// NMEA 2000 / ISO 11783-7 "not available" (all ones) and reserved/error sentinels below it.
function readU8(view, off) {
  if (off + 1 > view.byteLength) return null;
  const v = view.getUint8(off);
  return v >= 0xfe ? null : v;
}

function readInstance(view, off) {
  if (off + 1 > view.byteLength) return null;
  const v = view.getUint8(off);
  return v >= 0xfd ? null : v;
}

function readI8(view, off) {
  if (off + 1 > view.byteLength) return null;
  const v = view.getInt8(off);
  return v >= 0x7d ? null : v;
}

function readU16(view, off) {
  if (off + 2 > view.byteLength) return null;
  const v = view.getUint16(off, true);
  return v >= 0xfffd ? null : v;
}

function readI16(view, off) {
  if (off + 2 > view.byteLength) return null;
  const v = view.getInt16(off, true);
  return v >= 0x7ffd ? null : v;
}

function readU24(view, off) {
  if (off + 3 > view.byteLength) return null;
  const v = view.getUint8(off) | (view.getUint8(off + 1) << 8) | (view.getUint8(off + 2) << 16);
  return v >= 0xfffffd ? null : v;
}

function readU32(view, off) {
  if (off + 4 > view.byteLength) return null;
  const v = view.getUint32(off, true);
  return v >= 0xfffffffd ? null : v;
}

function readI32(view, off) {
  if (off + 4 > view.byteLength) return null;
  const v = view.getInt32(off, true);
  return v >= 0x7ffffffd ? null : v;
}

function readI64(view, off) {
  if (off + 8 > view.byteLength) return null;
  const v = view.getBigInt64(off, true);
  return v >= 0x7ffffffffffffffdn ? null : v;
}

function radToDeg(raw0001Rad) {
  if (raw0001Rad === null) return null;
  const rad = raw0001Rad * 0.0001;
  if (rad < 0 || rad > TWO_PI + 0.0002) return null;
  let deg = round2(rad * RAD_TO_DEG);
  if (deg >= 360) deg = 0;
  return deg;
}

function engineName(inst) {
  if (inst === 0) return "port";
  if (inst === 1) return "starboard";
  return String(inst);
}

function batteryName(inst) {
  if (inst === 0) return "house";
  if (inst === 1) return "start";
  return String(inst);
}

function decodeBase64Strict(b64) {
  if (typeof b64 !== "string" || b64.length === 0 || b64.length % 4 !== 0) return null;
  if (!BASE64_RE.test(b64)) return null;
  try {
    const bin = atob(b64);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  } catch {
    return null;
  }
}

function parseKey(key) {
  if (typeof key !== "string") return null;
  const m = KEY_RE.exec(key);
  if (!m) return null;
  return { pgn: parseInt(m[1], 16), source: parseInt(m[2], 16) };
}

function readAisString(view, off, len) {
  if (off + len > view.byteLength) return null;
  let chars = "";
  let ended = false;
  for (let i = 0; i < len; i++) {
    const c = view.getUint8(off + i);
    if (c === 0x00 || c === 0xff || c === 0x40) {
      // NUL, all-ones NA, or AIS '@' padding terminates the string.
      if (i === 0 && c === 0xff) return null;
      ended = true;
      continue;
    }
    if (ended) continue;
    if (c < 0x20 || c > 0x7e) return null;
    chars += String.fromCharCode(c);
  }
  const trimmed = chars.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function readAisMmsi(view, off) {
  const mmsi = readU32(view, off);
  if (mmsi === null || mmsi < 1 || mmsi > 999999999) return null;
  return mmsi;
}

// --- Per-PGN decoders ---

// PGN 127245 — Rudder (CANboat pgns.json). Intentionally skipped per spec.
function decode127245() {
  return { readings: [] };
}

// PGN 127250 — Vessel Heading (CANboat pgns.json).
// Byte 0: SID; 1..2: Heading (uint16, 0.0001 rad); 3..4: Deviation; 5..6: Variation; 7 bits 0..1: Reference (0=True, 1=Mag).
function decode127250(v) {
  const readings = [];
  if (v.byteLength < 8) return { readings };
  const ref = v.getUint8(7) & 0x03;
  if (ref >= 2) return { readings };
  const heading = radToDeg(readU16(v, 1));
  if (heading !== null) {
    readings.push({ name: "heading", value: heading, unit: "deg", reference: ref === 0 ? "True" : "Magnetic" });
  }
  return { readings };
}

// PGN 127488 — Engine Parameters, Rapid Update (CANboat pgns.json).
// Byte 0: Instance; 1..2: Speed (uint16, 0.25 rpm); 3..4: Boost (uint16, 100 Pa = 0.1 kPa); 5: Tilt/Trim (int8, 1 %).
function decode127488(v) {
  const readings = [];
  const inst = readInstance(v, 0);
  if (inst === null) return { readings };
  const prefix = `engine.${engineName(inst)}`;

  const rpmRaw = readU16(v, 1);
  if (rpmRaw !== null) {
    const rpm = round2(rpmRaw * 0.25);
    if (inRange(rpm, 0, 12000)) {
      readings.push({ name: `${prefix}.rpm`, value: rpm, unit: "rpm" });
    }
  }
  const boostRaw = readU16(v, 3);
  if (boostRaw !== null) {
    const boost = round2(boostRaw * 0.1);
    if (inRange(boost, 0, 1000)) {
      readings.push({ name: `${prefix}.boost_pressure`, value: boost, unit: "kPa" });
    }
  }
  const tilt = readI8(v, 5);
  if (tilt !== null && inRange(tilt, -100, 100)) {
    readings.push({ name: `${prefix}.tilt`, value: tilt, unit: "%" });
  }
  return { readings };
}

// PGN 127489 — Engine Parameters, Dynamic (CANboat pgns.json, fast packet 26 bytes).
// Byte 0: Instance; 1..2: Oil Pressure (uint16, 100 Pa); 3..4: Oil Temp (uint16, 0.1 K);
// 5..6: Coolant Temp (uint16, 0.01 K); 7..8: Alternator Potential (int16, 0.01 V);
// 9..10: Fuel Rate (int16, 0.1 L/h); 11..14: Total Hours (uint32, 1 s);
// 15..16: Coolant Pressure (uint16, 100 Pa); 17..18: Fuel Pressure (uint16, 1000 Pa);
// 24: Percent Engine Load (int8, 1 %); 25: Percent Engine Torque (int8, 1 %).
function decode127489(v) {
  const readings = [];
  const inst = readInstance(v, 0);
  if (inst === null) return { readings };
  const prefix = `engine.${engineName(inst)}`;

  const oilPressRaw = readU16(v, 1);
  if (oilPressRaw !== null) {
    const kpa = round2(oilPressRaw * 0.1);
    if (inRange(kpa, 0, 2000)) {
      readings.push({ name: `${prefix}.oil_pressure`, value: kpa, unit: "kPa" });
    }
  }
  const oilTempRaw = readU16(v, 3);
  if (oilTempRaw !== null) {
    const c = round2(oilTempRaw * 0.1 - KELVIN_OFFSET);
    if (inRange(c, -40, 250)) {
      readings.push({ name: `${prefix}.oil_temperature`, value: c, unit: "C" });
    }
  }
  const coolantRaw = readU16(v, 5);
  if (coolantRaw !== null) {
    const c = round2(coolantRaw * 0.01 - KELVIN_OFFSET);
    if (inRange(c, -40, 200)) {
      readings.push({ name: `${prefix}.coolant`, value: c, unit: "C" });
    }
  }
  const altRaw = readI16(v, 7);
  if (altRaw !== null) {
    const volts = round2(altRaw * 0.01);
    if (inRange(volts, 0, 100)) {
      readings.push({ name: `${prefix}.alternator_voltage`, value: volts, unit: "V" });
    }
  }
  const fuelRateRaw = readI16(v, 9);
  if (fuelRateRaw !== null) {
    const lph = round2(fuelRateRaw * 0.1);
    if (inRange(lph, 0, 2000)) {
      readings.push({ name: `${prefix}.fuel_rate`, value: lph, unit: "L/h" });
    }
  }
  const hoursRaw = readU32(v, 11);
  if (hoursRaw !== null) {
    const hours = round2(hoursRaw / 3600);
    if (inRange(hours, 0, 200000)) {
      readings.push({ name: `${prefix}.hours`, value: hours, unit: "h" });
    }
  }
  const coolPressRaw = readU16(v, 15);
  if (coolPressRaw !== null) {
    const kpa = round2(coolPressRaw * 0.1);
    if (inRange(kpa, 0, 1000)) {
      readings.push({ name: `${prefix}.coolant_pressure`, value: kpa, unit: "kPa" });
    }
  }
  const fuelPressRaw = readU16(v, 17);
  if (fuelPressRaw !== null) {
    const kpa = round2(fuelPressRaw);
    if (inRange(kpa, 0, 10000)) {
      readings.push({ name: `${prefix}.fuel_pressure`, value: kpa, unit: "kPa" });
    }
  }
  const load = readI8(v, 24);
  if (load !== null && inRange(load, 0, 125)) {
    readings.push({ name: `${prefix}.load`, value: load, unit: "%" });
  }
  const torque = readI8(v, 25);
  if (torque !== null && inRange(torque, 0, 125)) {
    readings.push({ name: `${prefix}.torque`, value: torque, unit: "%" });
  }
  return { readings };
}

// PGN 127501 — Binary Switch Bank Status (CANboat pgns.json).
// Byte 0: Bank Instance; Bytes 1..7: 28 switches, 2 bits each (0=Off, 1=On, 2=Error, 3=NA). Read-only.
function decode127501(v) {
  const readings = [];
  const bank = readInstance(v, 0);
  if (bank === null) return { readings };
  const maxBytes = Math.min(v.byteLength, 8);
  for (let byteIdx = 1; byteIdx < maxBytes; byteIdx++) {
    const b = v.getUint8(byteIdx);
    for (let slot = 0; slot < 4; slot++) {
      const state = (b >> (slot * 2)) & 0x03;
      if (state === 0 || state === 1) {
        const n = (byteIdx - 1) * 4 + slot + 1;
        readings.push({ name: `switch.${bank}.${n}`, value: state === 1, unit: "on/off" });
      }
    }
  }
  return { readings };
}

// PGN 127505 — Fluid Level (CANboat pgns.json).
// Byte 0: bits 0..3 Instance (0..14; 15=NA), bits 4..7 Fluid Type (0..6);
// Bytes 1..2: Level (int16, 0.004 %); Bytes 3..6: Capacity (uint32, 0.1 L).
function decode127505(v) {
  const readings = [];
  if (v.byteLength < 1) return { readings };
  const b0 = v.getUint8(0);
  const inst = b0 & 0x0f;
  const typeCode = (b0 >> 4) & 0x0f;
  const typeName = FLUID_TYPES[typeCode];
  if (inst === 0x0f || !typeName) return { readings };

  const prefix = inst === 0 ? `tank.${typeName}` : `tank.${typeName}.${inst}`;

  const levelRaw = readI16(v, 1);
  if (levelRaw !== null) {
    const pct = round2(levelRaw * 0.004);
    if (inRange(pct, 0, 100)) {
      readings.push({ name: `${prefix}.level`, value: pct, unit: "%" });
    }
  }
  const capRaw = readU32(v, 3);
  if (capRaw !== null) {
    const litres = round2(capRaw * 0.1);
    if (inRange(litres, 0, 1000000)) {
      readings.push({ name: `${prefix}.capacity`, value: litres, unit: "L" });
    }
  }
  return { readings };
}

// PGN 127506 — DC Detailed Status (CANboat pgns.json, fast packet 11 bytes).
// Byte 0: SID; 1: DC Instance (0=house, 1=start); 2: DC Type (0=Battery);
// 3: State of Charge (uint8, 1 %); 4: State of Health (uint8, 1 %); 5..6: Time Remaining (uint16, 1 min).
function decode127506(v) {
  const readings = [];
  if (v.byteLength < 3) return { readings };
  const inst = readInstance(v, 1);
  const dcType = v.getUint8(2);
  if (inst === null || dcType !== 0) return { readings };
  const prefix = `battery.${batteryName(inst)}`;

  const soc = readU8(v, 3);
  if (soc !== null && inRange(soc, 0, 100)) {
    readings.push({ name: `${prefix}.charge`, value: soc, unit: "%" });
  }
  const soh = readU8(v, 4);
  if (soh !== null && inRange(soh, 0, 100)) {
    readings.push({ name: `${prefix}.health`, value: soh, unit: "%" });
  }
  const timeRem = readU16(v, 5);
  if (timeRem !== null && inRange(timeRem, 0, 65532)) {
    readings.push({ name: `${prefix}.time_remaining`, value: timeRem, unit: "min" });
  }
  return { readings };
}

// PGN 127508 — Battery Status (CANboat pgns.json).
// Byte 0: Battery Instance (0=house, 1=start); 1..2: Voltage (int16, 0.01 V);
// 3..4: Current (int16, 0.1 A, negative when discharging); 5..6: Case Temp (uint16, 0.01 K); 7: SID.
function decode127508(v) {
  const readings = [];
  const inst = readInstance(v, 0);
  if (inst === null) return { readings };
  const prefix = `battery.${batteryName(inst)}`;

  const voltRaw = readI16(v, 1);
  if (voltRaw !== null) {
    const volts = round2(voltRaw * 0.01);
    if (inRange(volts, 0, 100)) {
      readings.push({ name: `${prefix}.voltage`, value: volts, unit: "V" });
    }
  }
  const currRaw = readI16(v, 3);
  if (currRaw !== null) {
    const amps = round2(currRaw * 0.1);
    if (inRange(amps, -2000, 2000)) {
      readings.push({ name: `${prefix}.current`, value: amps, unit: "A" });
    }
  }
  const tempRaw = readU16(v, 5);
  if (tempRaw !== null) {
    const c = round2(tempRaw * 0.01 - KELVIN_OFFSET);
    if (inRange(c, -40, 120)) {
      readings.push({ name: `${prefix}.temperature`, value: c, unit: "C" });
    }
  }
  return { readings };
}

// PGN 128267 — Water Depth (CANboat pgns.json).
// Byte 0: SID; 1..4: Depth below transducer (uint32, 0.01 m); 5..6: Offset (int16, 0.001 m); 7: Range (uint8, 10 m).
// Positive offset is transducer-to-waterline and is added to depth; negative offset (keel) is not added.
function decode128267(v) {
  const readings = [];
  const depthRaw = readU32(v, 1);
  if (depthRaw === null) return { readings };
  const belowTransducer = depthRaw * 0.01;
  if (!inRange(belowTransducer, 0, 12000)) return { readings };

  const offsetRaw = readI16(v, 5);
  const offset = offsetRaw !== null && inRange(offsetRaw * 0.001, -20, 20) ? offsetRaw * 0.001 : null;

  let value = belowTransducer;
  let reference = "below transducer";
  if (offset !== null && offset > 0) {
    value = belowTransducer + offset;
    reference = "below surface";
  }
  if (!inRange(value, 0, 12020)) return { readings };

  readings.push({ name: "depth", value: round3(value), unit: "m" });
  readings.push({ name: "depth.reference", value: reference, unit: "text" });
  return { readings };
}

// PGN 129025 — Position, Rapid Update (CANboat pgns.json).
// Bytes 0..3: Latitude (int32, 1e-7 deg); Bytes 4..7: Longitude (int32, 1e-7 deg).
function decode129025(v) {
  const readings = [];
  const latRaw = readI32(v, 0);
  if (latRaw !== null) {
    const lat = latRaw * 1e-7;
    if (inRange(lat, -90, 90)) {
      readings.push({ name: "position.latitude", value: lat, unit: "deg" });
    }
  }
  const lonRaw = readI32(v, 4);
  if (lonRaw !== null) {
    const lon = lonRaw * 1e-7;
    if (inRange(lon, -180, 180)) {
      readings.push({ name: "position.longitude", value: lon, unit: "deg" });
    }
  }
  return { readings };
}

// PGN 129026 — COG & SOG, Rapid Update (CANboat pgns.json).
// Byte 0: SID; 1 bits 0..1: COG Reference (0=True, 1=Mag); 2..3: COG (uint16, 0.0001 rad); 4..5: SOG (uint16, 0.01 m/s).
function decode129026(v) {
  const readings = [];
  if (v.byteLength >= 4) {
    const ref = v.getUint8(1) & 0x03;
    if (ref < 2) {
      const cog = radToDeg(readU16(v, 2));
      if (cog !== null) {
        readings.push({ name: "course", value: cog, unit: "deg", reference: ref === 0 ? "True" : "Magnetic" });
      }
    }
  }
  const sogRaw = readU16(v, 4);
  if (sogRaw !== null) {
    const kn = round2(sogRaw * 0.01 * MPS_TO_KN);
    if (inRange(kn, 0, 100)) {
      readings.push({ name: "speed", value: kn, unit: "kn" });
    }
  }
  return { readings };
}

// PGN 129029 — GNSS Position Data (CANboat pgns.json, fast packet 43+ bytes).
// Byte 0: SID; 1..2: Date (uint16, days since 1970-01-01); 3..6: Time (uint32, 0.0001 s since midnight);
// 7..14: Latitude (int64, 1e-16 deg); 15..22: Longitude (int64, 1e-16 deg).
function decode129029(v) {
  const readings = [];
  let frameTime = null;

  const days = readU16(v, 1);
  const secsRaw = readU32(v, 3);
  if (days !== null && secsRaw !== null) {
    const secs = secsRaw * 0.0001;
    if (secs >= 0 && secs < 86400) {
      frameTime = days * 86400 + secs;
    }
  }

  const latRaw = readI64(v, 7);
  if (latRaw !== null) {
    const lat = Number(latRaw / 1000000000n) * 1e-7 + Number(latRaw % 1000000000n) * 1e-16;
    if (inRange(lat, -90, 90)) {
      readings.push({ name: "position.latitude", value: lat, unit: "deg" });
    }
  }
  const lonRaw = readI64(v, 15);
  if (lonRaw !== null) {
    const lon = Number(lonRaw / 1000000000n) * 1e-7 + Number(lonRaw % 1000000000n) * 1e-16;
    if (inRange(lon, -180, 180)) {
      readings.push({ name: "position.longitude", value: lon, unit: "deg" });
    }
  }
  return { readings, frameTime };
}

// PGN 129038 (AIS Class A Position Report) & PGN 129039 (AIS Class B Position Report) (CANboat pgns.json).
// Byte 0: Msg ID (6b) + Repeat (2b); 1..4: MMSI (uint32); 5..8: Longitude (int32, 1e-7 deg);
// 9..12: Latitude (int32, 1e-7 deg); 14..15: COG (uint16, 0.0001 rad); 16..17: SOG (uint16, 0.01 m/s).
function decodeAisPosition(v) {
  const readings = [];
  const mmsi = readAisMmsi(v, 1);
  if (mmsi === null) return { readings };

  const lonRaw = readI32(v, 5);
  const latRaw = readI32(v, 9);
  const lon = lonRaw !== null ? lonRaw * 1e-7 : null;
  const lat = latRaw !== null ? latRaw * 1e-7 : null;

  const validLon = lon !== null && inRange(lon, -180, 180);
  const validLat = lat !== null && inRange(lat, -90, 90);
  if (!validLat || !validLon) return { readings };

  readings.push({ name: "ais.target.mmsi", value: mmsi, unit: "" });
  readings.push({ name: "ais.target.latitude", value: lat, unit: "deg" });
  readings.push({ name: "ais.target.longitude", value: lon, unit: "deg" });

  const cog = radToDeg(readU16(v, 14));
  if (cog !== null) {
    readings.push({ name: "ais.target.course", value: cog, unit: "deg" });
  }
  const sogRaw = readU16(v, 16);
  if (sogRaw !== null) {
    const kn = round2(sogRaw * 0.01 * MPS_TO_KN);
    if (inRange(kn, 0, 100)) {
      readings.push({ name: "ais.target.speed", value: kn, unit: "kn" });
    }
  }
  return { readings };
}

// PGN 129794 — AIS Class A Static and Voyage Related Data (CANboat pgns.json, fast packet 76 bytes).
// Byte 0: Msg ID (6b) + Repeat (2b); 1..4: MMSI (uint32); 5..8: IMO; 9..15: Callsign (7B); 16..35: Name (20B ASCII).
function decode129794(v) {
  const readings = [];
  const mmsi = readAisMmsi(v, 1);
  if (mmsi === null) return { readings };
  const name = readAisString(v, 16, 20);
  if (name === null) return { readings };
  readings.push({ name: "ais.target.mmsi", value: mmsi, unit: "" });
  readings.push({ name: "ais.target.name", value: name, unit: "text" });
  return { readings };
}

// PGN 129809 — AIS Class B "CS" Static Data Report, Part A (CANboat pgns.json, fast packet 26 bytes).
// Byte 0: Msg ID (6b) + Repeat (2b); 1..4: MMSI (uint32); 5..24: Name (20B ASCII).
function decode129809(v) {
  const readings = [];
  const mmsi = readAisMmsi(v, 1);
  if (mmsi === null) return { readings };
  const name = readAisString(v, 5, 20);
  if (name === null) return { readings };
  readings.push({ name: "ais.target.mmsi", value: mmsi, unit: "" });
  readings.push({ name: "ais.target.name", value: name, unit: "text" });
  return { readings };
}

// PGN 130306 — Wind Data (CANboat pgns.json).
// Byte 0: SID; 1..2: Wind Speed (uint16, 0.01 m/s); 3..4: Wind Angle (uint16, 0.0001 rad);
// Byte 5 bits 0..2: Reference (0=True ground, 1=Magnetic, 2=Apparent, 3=True boat, 4=True water).
// Apparent maps to wind.speed / wind.angle; reference 0 angle maps to wind.direction (compass) with
// wind.true.speed; references 3 and 4 stay under wind.true.*.
function decode130306(v) {
  const readings = [];
  if (v.byteLength < 6) return { readings };
  const ref = v.getUint8(5) & 0x07;
  let speedName;
  let angleName;
  if (ref === 2) {
    speedName = "wind.speed";
    angleName = "wind.angle";
  } else if (ref === 0) {
    speedName = "wind.true.speed";
    angleName = "wind.direction";
  } else if (ref === 3 || ref === 4) {
    speedName = "wind.true.speed";
    angleName = "wind.true.angle";
  } else if (ref === 1) {
    speedName = "wind.magnetic.speed";
    angleName = "wind.magnetic.angle";
  } else {
    return { readings };
  }

  const speedRaw = readU16(v, 1);
  if (speedRaw !== null) {
    const kn = round2(speedRaw * 0.01 * MPS_TO_KN);
    if (inRange(kn, 0, 150)) {
      readings.push({ name: speedName, value: kn, unit: "kn" });
    }
  }
  const angle = radToDeg(readU16(v, 3));
  if (angle !== null) {
    readings.push({ name: angleName, value: angle, unit: "deg" });
  }
  return { readings };
}

// PGN 130312 — Temperature (CANboat pgns.json).
// Byte 0: SID; 1: Instance; 2: Source; 3..4: Actual Temp (uint16, 0.01 K).
function decode130312(v) {
  const readings = [];
  if (v.byteLength < 5) return { readings };
  const inst = readInstance(v, 1);
  const src = TEMP_SOURCES[v.getUint8(2)];
  if (inst === null || !src) return { readings };

  const tempRaw = readU16(v, 3);
  if (tempRaw === null) return { readings };
  const c = round2(tempRaw * 0.01 - KELVIN_OFFSET);
  if (!inRange(c, src.min, src.max)) return { readings };

  const name = inst === 0 ? `${src.name}.temperature` : `${src.name}.${inst}.temperature`;
  readings.push({ name, value: c, unit: "C" });
  return { readings };
}

// PGN 130316 — Temperature, Extended Range (CANboat pgns.json).
// Byte 0: SID; 1: Instance; 2: Source; 3..5: Actual Temp (uint24 LE, 0.001 K).
function decode130316(v) {
  const readings = [];
  if (v.byteLength < 6) return { readings };
  const inst = readInstance(v, 1);
  const src = TEMP_SOURCES[v.getUint8(2)];
  if (inst === null || !src) return { readings };

  const tempRaw = readU24(v, 3);
  if (tempRaw === null) return { readings };
  const c = round2(tempRaw * 0.001 - KELVIN_OFFSET);
  if (!inRange(c, src.min, src.max)) return { readings };

  const name = inst === 0 ? `${src.name}.temperature` : `${src.name}.${inst}.temperature`;
  readings.push({ name, value: c, unit: "C" });
  return { readings };
}

const DECODERS = {
  127245: decode127245,
  127250: decode127250,
  127488: decode127488,
  127489: decode127489,
  127501: decode127501,
  127505: decode127505,
  127506: decode127506,
  127508: decode127508,
  128267: decode128267,
  129025: decode129025,
  129026: decode129026,
  129029: decode129029,
  129038: decodeAisPosition,
  129039: decodeAisPosition,
  129794: decode129794,
  129809: decode129809,
  130306: decode130306,
  130312: decode130312,
  130316: decode130316,
};

/**
 * Resolve a frame timestamp (seconds since 1970-01-01 UTC) from bytes 4..11 of the wrapper
 * only if it falls within `windowSec` of `arrivedAt`. Handles s, ms, us, and ns Unix epochs.
 */
export function headerTimeNear(headerView, arrivedAt, windowSec = 60) {
  if (!headerView || headerView.byteLength < 12 || !Number.isFinite(arrivedAt)) return null;
  const raw = headerView.getBigUint64(4, true);
  if (raw === 0n || raw >= 0x7fffffffffffffffn) return null;
  for (const div of [1n, 1000n, 1000000n, 1000000000n]) {
    const sec = Number(raw / div) + Number(raw % div) / Number(div);
    if (Math.abs(sec - arrivedAt) <= windowSec) return sec;
  }
  return null;
}

/**
 * Decode a single wrapped NjordLINK+ frame with full diagnostics for real_box.js.
 * Never throws.
 */
export function decodeFrame(key, base64) {
  const parsedKey = parseKey(key);
  if (!parsedKey) {
    return { ok: false, reason: "badKey", pgn: null, readings: [], frameTime: null, headerView: null };
  }
  const bytes = decodeBase64Strict(base64);
  if (!bytes) {
    return { ok: false, reason: "badBase64", pgn: parsedKey.pgn, readings: [], frameTime: null, headerView: null };
  }
  if (bytes.length < HEADER_LEN) {
    return { ok: false, reason: "tooShort", pgn: parsedKey.pgn, readings: [], frameTime: null, headerView: null };
  }
  const headerView = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const pgn = headerView.getUint32(0, true);
  if (pgn !== parsedKey.pgn) {
    return { ok: false, reason: "pgnMismatch", pgn, readings: [], frameTime: null, headerView: null };
  }
  const payloadLen = headerView.getUint16(24, true);
  if (HEADER_LEN + payloadLen > bytes.length) {
    return { ok: false, reason: "lengthMismatch", pgn, readings: [], frameTime: null, headerView: null };
  }
  const decoder = DECODERS[pgn];
  if (!decoder) {
    return { ok: false, reason: "unknownPgn", pgn, readings: [], frameTime: null, headerView: null };
  }
  const payloadView = new DataView(bytes.buffer, bytes.byteOffset + HEADER_LEN, payloadLen);
  const result = decoder(payloadView);
  return {
    ok: true,
    reason: null,
    pgn,
    readings: result.readings,
    frameTime: result.frameTime ?? null,
    headerView,
  };
}

/**
 * Pure decoder: decode(key, base64) -> list of { name, value, unit }, or [].
 * Never throws.
 */
export function decode(key, base64) {
  return decodeFrame(key, base64).readings;
}

/**
 * Great-circle distance in metres between two WGS84 points (haversine formula).
 */
export function distanceMetres(lat1, lon1, lat2, lon2) {
  const R = 6371000;
  const toRad = Math.PI / 180;
  const dLat = (lat2 - lat1) * toRad;
  const dLon = (lon2 - lon1) * toRad;
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(lat1 * toRad) * Math.cos(lat2 * toRad) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}
