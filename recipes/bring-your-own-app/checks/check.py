#!/usr/bin/env python3
"""Does an app's page come through the carrier whole, and is everything else refused?

    python3 recipes/bring-your-own-app/checks/check.py

It carries requests to two apps of its own: one that answers every path, to see what gets out,
and the starter screen, to see that a page comes through whole. The owner's app is never asked.
"""

import json
import re
import threading
import time
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "starter-screen"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "answer"))
import boat_reader as br  # noqa: E402
import carrier  # noqa: E402
import screen  # noqa: E402

OFF_LIST = "/not-on-the-list"
REFUSED = [None, [], {}, {"path": None}, {"path": OFF_LIST}, {"path": "/../boat_reader.py"},
           {"path": "http://127.0.0.1:8765/readings"}, {"path": "/tiles.json", "method": "POST"}]
METHODS = ("POST", "PUT", "DELETE", "PATCH", "HEAD")
# The starter screen's tiles, and the readings each one shows.
STARTER = {"Position": ["position.latitude", "position.longitude"], "Speed": ["speed"]}
STAND_IN_PORT = 0  # 0 takes any spare port


class NoPort(Exception):
    """An app of the check's own could not start."""


def start(port, handler):
    try:
        return screen.Server(("127.0.0.1", port), handler)
    except OSError as exc:
        raise NoPort("the stand-in app cannot use %s (%s). Free it, then run this again" % (
            "port %d" % port if port else "any spare port", exc.strerror)) from None


def carried(app, requests):
    """The replies to these requests, sent through the carrier to this app."""
    threading.Thread(target=app.serve_forever, args=(0.05,), daemon=True).start()
    try:
        return [carrier.carry(r, "http://127.0.0.1:%d" % app.server_address[1]) for r in requests]
    finally:
        app.shutdown()
        app.server_close()


def stand_in(reached, send_on):
    """An app that answers every path and method, or sends each one on to a path off the list."""
    class Handler(BaseHTTPRequestHandler):
        def __getattr__(self, name):
            if not name.startswith("do_"):
                raise AttributeError(name)
            return self.answer

        def answer(self):
            reached.append((self.command, self.path))
            onward = send_on and self.path != OFF_LIST
            self.send_response(302 if onward else 200)
            if onward:
                self.send_header("Location", OFF_LIST)
            self.end_headers()
            self.wfile.write(b"reached")

        def log_message(self, *args):
            pass

    return start(STAND_IN_PORT, Handler)


def list_fault():
    """What gets past the carrier's own list, in words, or None."""
    paths = getattr(carrier, "PATHS", None)
    if (not isinstance(paths, (tuple, list, set, frozenset)) or not paths
            or not all(isinstance(p, str) and p.startswith("/") for p in paths)):
        return "PATHS in carrier.py is missing, or is not a list of paths that each start with /"
    paths = sorted(paths)
    refused = [r for r in REFUSED if not isinstance(r, dict) or r.get("path") not in paths or len(r) > 1]
    # Near misses: each listed path with something added.
    refused += [{"path": p + more} for p in paths for more in ("?a=1", "/more", OFF_LIST) if p + more not in paths]
    refused += [{"path": p, "method": m} for p in paths for m in METHODS]
    for send_on in (False, True):
        reached = []
        replies = carried(stand_in(reached, send_on), refused + [{"path": p} for p in paths])
        let_through = [r for r, reply in zip(refused, replies) if reply["status"] == 200]
        off = sorted({"%s %s" % (method, path) for method, path in reached if method != "GET" or path not in paths})
        if off or let_through:
            return "the carrier let these through: %s" % (off or let_through)
        if not send_on and [r["body"] for r in replies[len(refused):]] != ["reached"] * len(paths):
            return "a path on the list did not come through"
    return None


def check(boat):
    reply, problem = br.read("/readings", boat)
    try:
        fault = list_fault()
        app = None if fault else start(0, screen.make_handler(boat, [("Starter", screen.first_tiles)]))
    except NoPort as exc:
        return "UNCONFIRMED", str(exc)
    if fault:
        return "FAIL", fault
    # The starter screen has its own two paths, whatever the owner's list now says.
    mine, carrier.PATHS = carrier.PATHS, ("/", "/tiles.json")
    try:
        page, data = carried(app, [{"path": "/"}, {"path": "/tiles.json"}])
    finally:
        carrier.PATHS = mine
    if page["status"] != 200 or page["body"].encode("utf-8") != (screen.HERE / "index.html").read_bytes():
        return "FAIL", "the page did not arrive whole (%s)" % page["status"]
    if data["status"] != 200:
        return "FAIL", "the tiles did not arrive (%s)" % data["status"]
    tiles = {t["title"]: t for t in json.loads(data["body"])["tiles"]}
    faults = {title: br.tile_fault(reply, time.time(), names, tiles.get(title)) for title, names in STARTER.items()}
    bad = ["%s: %s" % (title, words) for title, words in faults.items() if words]
    if bad:
        return "FAIL", "; ".join(([problem] if problem else []) + bad)
    shown = float(re.match(r"-?[\d.]+", tiles["Speed"]["value"]).group())
    sent = reply["readings"]["speed"]["value"]
    if abs(shown - sent) > 0.3:  # the boat may move a little between the two looks
        # What was carried stays out of this: tiles that got mixed up could hold the position.
        return "FAIL", "Speed: what was carried is not what the boat sent, %s" % sent
    return "PASS", "the page and its live tiles came through whole, and nothing off the list reached the app"


if __name__ == "__main__":
    sys.exit(br.run_check(check))
