"""Tiles for batteries, tanks, depth, wind and engines. Take out what your boat has not got."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "starter-screen"))
from boat_reader import tile  # noqa: E402

PERCENT = "{:.0f} %".format


def wind(knots, angle):
    side = "starboard" if angle % 360 <= 180 else "port"
    return "%.0f kn, %.0f° %s" % (knots, min(angle % 360, 360 - angle % 360), side)


def tiles(reply, now, boat):
    return [
        tile(reply, now, "House battery", ["battery.house.voltage", "battery.house.charge"],
             "{:.1f} V, {:.0f} %".format),
        tile(reply, now, "Start battery", ["battery.start.voltage"], "{:.1f} V".format),
        tile(reply, now, "Fuel", ["tank.fuel.level"], PERCENT),
        tile(reply, now, "Water", ["tank.water.level"], PERCENT),
        tile(reply, now, "Waste", ["tank.waste.level"], PERCENT),
        tile(reply, now, "Depth", ["depth"], "{:.1f} m".format),
        tile(reply, now, "Wind", ["wind.speed", "wind.angle"], wind),
        tile(reply, now, "Port engine", ["engine.port.rpm", "engine.port.coolant"],
             "{:.0f} rpm, {:.0f} °C".format),
        tile(reply, now, "Starboard engine", ["engine.starboard.rpm", "engine.starboard.coolant"],
             "{:.0f} rpm, {:.0f} °C".format),
    ]
