// Three pretend boats. Every figure is invented, and so is the mooring: no real boat is here.
//
// readings: name: [value now, how far it wanders]. A [text] or [true] never wanders.
// times:    name: seconds from now, for things that happened or will.
// shapes:   name: [hours ago, how far from the value now] points for the last 24 hours, repeated.

const MIDDLE = { latitude: 50.395, longitude: -3.605 };
const mooring = (north, east) => ({
  latitude: MIDDLE.latitude + north / 111195,
  longitude: MIDDLE.longitude + east / (111195 * Math.cos((MIDDLE.latitude * Math.PI) / 180)),
  radius: 40,
});
const clockIn = (hours) => {
  const d = new Date(Date.now() + hours * 3600000);
  return `${String(d.getHours()).padStart(2, "0")}:00`;
};

const flat = {
  id: "flat-battery", label: "Show me a flat battery",
  readings: { "battery.house.charge": [18, 0], "battery.house.voltage": [11.62, 0.02], "battery.house.current": [-6.4, 0.3], "solar.power": [0, 0] },
};
const dragging = { id: "dragging", label: "Show me her dragging", drags: true };

const kittiwake = {
  id: "kittiwake",
  name: "Kittiwake",
  about: "A 24 foot day boat: GPS, depth and an engine",
  anchor: mooring(-240, 90),
  swing: 5,
  readings: {
    "position.place": ["On her mooring, the Dart"],
    "speed": [0.1, 0.05],
    "depth": [3.1, 0.03],
    "engine.port.rpm": [820, 6],
    "engine.port.coolant": [71, 0.6],
    "engine.port.oil_pressure": [290, 3],
    "engine.port.hours": [212.4, 0],
  },
  events: [dragging, { id: "hot-engine", label: "Show me a hot engine", readings: { "engine.port.coolant": [104, 0.6] } }],
};

const tern = {
  id: "tern",
  name: "Tern",
  about: "A 34 foot yacht: wind, AIS, batteries, solar, tanks and one engine",
  anchor: mooring(180, -60),
  swing: 8,
  readings: {
    "position.place": ["On her mooring, the Dart"],
    "speed": [0.1, 0.05],
    "heading": [236, 4, "True"],
    "depth": [3.6, 0.03],
    "water.temperature": [14.2, 0.1],
    "wind.speed": [11, 1.4],
    "wind.gust": [16, 1],
    "wind.angle": [34, 5],
    "ais.nearest.name": ["OYSTERCATCHER"],
    "ais.nearest.distance": [240, 4],
    "battery.house.charge": [78, 0],
    "battery.house.voltage": [12.74, 0.02],
    "battery.house.current": [3.8, 0.3],
    "battery.start.voltage": [12.81, 0.01],
    "solar.power": [96, 5],
    "solar.today": [0.4, 0],
    "engine.port.rpm": [0, 0],
    "engine.port.coolant": [16, 0.2],
    "engine.port.voltage": [12.8, 0.01],
    "engine.port.hours": [1284.6, 0],
    "tank.fuel.level": [62, 0],
    "tank.water.level": [71, 0],
    "tank.waste.level": [24, 0],
  },
  shapes: {
    "battery.house.charge": [[0, 0], [3, -4], [7, -16], [16, -7], [20, 2], [24, 0]],
    "battery.house.current": [[0, 0], [3, 1], [6, -4], [7, -6], [16, -7], [20, 1], [24, 0]],
    "solar.power": [[0, 0], [3, -20], [7, -96], [16, -96], [20, -40], [24, 0]],
  },
  events: [flat, dragging],
};

// Sea Breeze carries the figures of the site's one pretend boat, at the same values.
const seaBreeze = {
  id: "sea-breeze",
  name: "Sea Breeze",
  about: "A twin-engined motor boat with everything aboard",
  anchor: mooring(0, 0),
  swing: 6,
  readings: {
    "position.place": ["On her mooring, the Dart"],
    "speed": [0.1, 0.05],
    "depth": [4.9, 0.03],
    "wind.speed": [8, 1],
    "wind.gust": [13, 0.8],
    "wind.direction": [270, 5],
    "ais.nearest.name": ["LADY ANNE"],
    "ais.nearest.distance": [180, 3],
    "battery.house.charge": [86, 0],
    "battery.house.voltage": [12.86, 0.01],
    "battery.house.current": [20, 0.4],
    "solar.power": [427, 8],
    "solar.today": [1.3, 0],
    "shore.connected": [false],
    "generator.running": [false],
    "generator.ready": [true],
    "generator.last_run.minutes": [70, 0],
    "engine.port.rpm": [750, 5],
    "engine.port.coolant": [52, 0.4],
    "engine.port.oil_pressure": [310, 3],
    "engine.port.load": [6, 0],
    "engine.port.throttle": [0, 0],
    "engine.port.fuel_rate": [1.6, 0.04],
    "engine.port.voltage": [14.2, 0.02],
    "engine.port.boost": [2, 0],
    "engine.port.intake": [24, 0.2],
    "engine.port.hours": [513, 0],
    "engine.port.faults": ["No active faults"],
    "engine.starboard.rpm": [745, 5],
    "engine.starboard.coolant": [51, 0.4],
    "engine.starboard.oil_pressure": [308, 3],
    "engine.starboard.load": [6, 0],
    "engine.starboard.throttle": [0, 0],
    "engine.starboard.fuel_rate": [1.6, 0.04],
    "engine.starboard.voltage": [14.1, 0.02],
    "engine.starboard.boost": [2, 0],
    "engine.starboard.intake": [24, 0.2],
    "engine.starboard.hours": [512.4, 0],
    "engine.starboard.faults": ["No active faults"],
    "tank.fuel.port.level": [75, 0],
    "tank.fuel.day.level": [55, 0],
    "tank.fuel.starboard.level": [73, 0],
    "tank.water.level": [80, 0],
    "tank.waste.level": [18, 0],
    "bilge.pump.running": [false],
    "bilge.high_water": [false],
    "switch.cockpit_light": [false],
    "switch.courtesy_lights": [false],
    "switch.fridges": [true],
    "switch.fresh_water_pump": [true],
    "switch.cabin_lights": [false],
    "internet.router": [true],
    "forecast.sky": [`Clear, cloud from ${clockIn(2.4)}`],
    "forecast.air": [19, 0],
    "forecast.rain": ["Dry"],
    "forecast.wind_low": [6, 0],
    "forecast.wind_high": [9, 0],
    "forecast.gust": [17, 0],
    "forecast.next_hours": ["7 to 9 kn"],
    "tide.state": ["Flood"],
    "tide.low_water.depth": [4.2, 0],
  },
  times: {
    "generator.last_run.ended": -4.6 * 3600,
    "bilge.pump.last_run": -50 * 3600,
    "tide.high_water": 292 * 60,
    "tide.low_water": 643 * 60,
  },
  issued: -379 * 60, // the forecast and tide arrived this long ago
  shapes: {
    "battery.house.charge": [[0, 0], [4.6, -5], [5.77, -45], [14, -36], [20, -24], [24, 0]],
    "battery.house.current": [[0, 0], [4.5, -6], [4.7, 70], [5.7, 80], [5.9, -26], [18, -28], [24, 0]],
    "solar.power": [[0, 0], [3, -180], [7, -427], [16, -427], [20, -200], [23, 0], [24, 0]],
  },
  events: [flat, dragging, {
    id: "high-water", label: "Show me high water in the bilge",
    readings: { "bilge.high_water": [true], "bilge.pump.running": [true] },
  }],
};

export const BOATS = [kittiwake, tern, seaBreeze];
