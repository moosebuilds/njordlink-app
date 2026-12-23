#!/usr/bin/env python3
"""A pretend boat: invented readings as JSON on this computer only. Standard library only.

    python3 pretend-boat/pretend_boat.py
    python3 pretend-boat/pretend_boat.py --event low-battery --event dragging-anchor

It answers GET /readings and GET /history and nothing else. MESSAGE_SHAPE.md is the shape.
Every number is made up. The boat sits in mid-Atlantic so nobody takes it for a real mooring.
"""

import argparse
import json
import math
import os
import random
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

EVENTS = ("low-battery", "bilge-pump", "dragging-anchor")
ANCHOR = (10.0, -40.0)
METRES_PER_DEGREE = 111195.0
METRES_PER_MILE = 1852.0
# The invented day. Each trip: hours before the program started, then legs of
# (minutes, knots, direction: 1 out, -1 back). The first has a three minute stop in it.
DAY = (
    (20, ((45, 6.0, 1), (3, 0.0, 1), (45, 6.0, -1))),
    (5, ((20, 7.5, 1), (20, 7.5, -1))),
)


def wobble(seed, name, elapsed, size):
    """A smooth, repeatable wander of at most `size` either way."""
    rng = random.Random("%s:%s" % (seed, name))
    a, b = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    return size * (0.6 * math.sin(elapsed / 17.0 + a) + 0.4 * math.sin(elapsed / 5.0 + b))


def offset(north_m, east_m):
    lat = ANCHOR[0] + north_m / METRES_PER_DEGREE
    lon = ANCHOR[1] + east_m / (METRES_PER_DEGREE * math.cos(math.radians(ANCHOR[0])))
    return round(lat, 6), round(lon, 6)


def readings(seed, events, elapsed, at):
    """The /readings reply. The same seed, events and elapsed seconds give the same numbers."""
    def near(name, middle, size, places=1):
        return round(middle + wobble(seed, name, elapsed, size), places)

    low = "low-battery" in events
    dragging = "dragging-anchor" in events
    # Dragging starts 60 m from the anchor and carries on at 0.3 m a second.
    north = near("north", 0, 6) + (min(60 + 0.3 * elapsed, 2000) if dragging else 0)
    lat, lon = offset(north, near("east", 0, 6))
    rows = {
        "position.latitude": (lat, "deg"),
        "position.longitude": (lon, "deg"),
        "speed": (near("speed", 0.6 if dragging else 0.1, 0.1), "kn"),
        "depth": (near("depth", 6.2, 0.3), "m"),
        "wind.speed": (near("wind", 12.0, 3.0), "kn"),
        "wind.angle": (near("angle", 25.0, 15.0, 0), "deg"),
        "engine.port.rpm": (near("rpm", 850, 10, 0), "rpm"),
        "engine.port.coolant": (near("coolant", 78, 2, 0), "C"),
        "engine.starboard.rpm": (0, "rpm"),
        "engine.starboard.coolant": (near("cold", 24, 1, 0), "C"),
        "battery.house.voltage": (near("house", 11.6 if low else 12.8, 0.05, 2), "V"),
        "battery.house.charge": (18 if low else 82, "%"),
        "battery.start.voltage": (near("start", 13.2, 0.05, 2), "V"),
        "tank.fuel.level": (64, "%"),
        "tank.water.level": (41, "%"),
        "tank.waste.level": (23, "%"),
        "bilge.pump.running": ("bilge-pump" in events, "on/off"),
    }
    return {
        "boat": "Sea Breeze",
        "pretend": {"events": [e for e in EVENTS if e in events]},
        "readings": {name: {"value": value, "unit": unit, "at": at}
                     for name, (value, unit) in rows.items()},
    }


def history(seed, started, now):
    """The /history reply: a point a minute from 24 hours before the start until now."""
    first = started - 24 * 3600
    plan, trips = {}, []
    for hours, legs in DAY:
        minute = begin = (24 - hours) * 60
        for minutes, knots, way in legs:
            for _ in range(minutes):
                plan[minute] = (knots, way)
                minute += 1
        trips.append({"started": first + begin * 60, "ended": first + minute * 60,
                      "miles": sum(m * k / 60.0 for m, k, _ in legs)})
    points, out_m = [], 0.0
    for minute in range((now - first) // 60 + 1):
        knots, way = plan.get(minute, (0.0, 1))
        swing = 0 if knots else 3
        lat, lon = offset(out_m + wobble(seed, "north", minute * 60, swing),
                          wobble(seed, "east", minute * 60, swing))
        speed = max(0.0, knots + wobble(seed, "speed", minute * 60, 0.2))
        points.append({"at": first + minute * 60, "latitude": lat, "longitude": lon,
                       "speed": round(speed, 1)})
        out_m += way * knots * METRES_PER_MILE / 60.0
    return {"boat": "Sea Breeze", "pretend": {"trips": trips}, "points": points}


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows this option would let two programs share one port.
    allow_reuse_address = os.name != "nt"


def make_handler(seed, events, started):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            now = int(time.time())
            if self.path == "/readings":
                reply = readings(seed, events, max(0, now - started), now)
            elif self.path == "/history":
                reply = history(seed, started, now)
            else:
                self.send_error(404, "Only /readings and /history are here")
                return
            body = json.dumps(reply).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            # Lets a page from another address read these invented figures.
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    return Handler


def main():
    parser = argparse.ArgumentParser(description="A pretend boat on 127.0.0.1.")
    parser.add_argument("--port", type=int, default=8765, choices=range(0, 65536), metavar="PORT")
    parser.add_argument("--seed", type=int, default=1, help="the same seed gives the same boat")
    parser.add_argument("--event", action="append", default=[], choices=EVENTS,
                        help="switch an event on; use it again for a second one")
    args = parser.parse_args()
    handler = make_handler(args.seed, frozenset(args.event), int(time.time()))
    try:
        server = Server(("127.0.0.1", args.port), handler)
    except OSError as exc:
        print("Cannot use port %d: %s. Stop what is using it, or pick another with --port."
              % (args.port, exc.strerror), file=sys.stderr)
        return 2
    print("Pretend boat Sea Breeze: http://127.0.0.1:%d/readings  events: %s"
          % (server.server_address[1], ", ".join(args.event) or "none"), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
