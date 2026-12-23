#!/usr/bin/env python3
"""The starter screen: one page of tiles at http://127.0.0.1:8766. It only reads.

    python3 starter-screen/screen.py
    python3 starter-screen/screen.py --add recipes/boat-on-any-screen/answer/tiles.py

A tile file has one function, tiles(reply, now, boat), returning a list of tiles.
"""

import argparse
import importlib.util
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import boat_reader as br  # noqa: E402


def place(latitude, longitude):
    return "%.4f %s, %.4f %s" % (abs(latitude), "N" if latitude >= 0 else "S",
                                 abs(longitude), "E" if longitude >= 0 else "W")


def first_tiles(reply, now, boat):
    return [
        br.tile(reply, now, "Position", ["position.latitude", "position.longitude"], place),
        br.tile(reply, now, "Speed", ["speed"], "{:.1f} kn".format),
    ]


# The owner's order, by tile title, top first. A tile not named here goes after these.
ORDER = []


def load(path):
    spec = importlib.util.spec_from_file_location("tiles_%d" % abs(hash(str(path))), str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.tiles


def page_data(boat, sources):
    """What the page draws. One broken tile file costs its own tiles and no others."""
    try:
        reply, problem = br.read("/readings", boat)
    except br.Unreachable:
        reply, problem = {}, "the boat is not answering"
    now, drawn = time.time(), []
    for name, tiles in sources:
        try:
            drawn += tiles(reply, now, boat)
        except Exception as exc:  # an owner's tile file may fail in any way
            print("%s failed: %s" % (name, br.fault_words(exc)), file=sys.stderr, flush=True)
            drawn.append({"title": name, "state": "no data", "value": "no data", "note": ""})
    drawn.sort(key=lambda t: ORDER.index(t["title"]) if t["title"] in ORDER else len(ORDER))
    return {"problem": problem, "tiles": drawn}


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows this option would let two programs share one port.
    allow_reuse_address = os.name != "nt"


def make_handler(boat, sources):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                kind, body = "text/html; charset=utf-8", (HERE / "index.html").read_bytes()
            elif self.path == "/tiles.json":
                kind, body = "application/json", json.dumps(page_data(boat, sources)).encode("utf-8")
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    return Handler


def main():
    parser = argparse.ArgumentParser(description="The starter screen on 127.0.0.1.")
    parser.add_argument("--port", type=int, default=8766, choices=range(0, 65536), metavar="PORT")
    parser.add_argument("--boat", type=br.boat_address, default=br.BOAT)
    parser.add_argument("--add", action="append", default=[], metavar="FILE",
                        help="a recipe's tile file; use it again for a second one")
    args = parser.parse_args()
    sources = [("Starter", first_tiles)] + [(path, load(path)) for path in args.add]
    try:
        server = Server(("127.0.0.1", args.port), make_handler(args.boat, sources))
    except OSError as exc:
        print("Cannot use port %d: %s. Stop what is using it, or pick another with --port."
              % (args.port, exc.strerror), file=sys.stderr)
        return 2
    print("Your screen: http://127.0.0.1:%d/" % server.server_address[1], flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
