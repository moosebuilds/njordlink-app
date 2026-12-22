#!/usr/bin/env python3
"""Does an app's page come through the carrier whole, and is everything else refused?

    python3 recipes/bring-your-own-app/checks/check.py

It starts the starter screen on a spare port to stand in for the owner's app.
"""

import json
import re
import threading
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "starter-screen"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "answer"))
import boat_reader as br  # noqa: E402
import carrier  # noqa: E402
import screen  # noqa: E402

REFUSED = [None, [], {}, {"path": None}, {"path": "/other"}, {"path": "/../boat_reader.py"},
           {"path": "http://127.0.0.1:8765/readings"}, {"path": "/tiles.json", "method": "POST"}]


def check(boat):
    reply, problem = br.read("/readings", boat)
    app = screen.Server(("127.0.0.1", 0), screen.make_handler(boat, [("Starter", screen.first_tiles)]))
    threading.Thread(target=app.serve_forever, daemon=True).start()
    try:
        address = "http://127.0.0.1:%d" % app.server_address[1]
        page = carrier.carry({"path": "/"}, address)
        data = carrier.carry({"path": "/tiles.json"}, address)
        let_through = [r for r in REFUSED if carrier.carry(r, address)["status"] == 200]
    finally:
        app.shutdown()
        app.server_close()
    if let_through:
        return "FAIL", "the carrier let these through: %s" % let_through
    if page["status"] != 200 or page["body"].encode("utf-8") != (screen.HERE / "index.html").read_bytes():
        return "FAIL", "the page did not arrive whole (%s)" % page["status"]
    if data["status"] != 200:
        return "FAIL", "tiles: %s" % data["body"]
    tiles = {t["title"]: t for t in json.loads(data["body"])["tiles"]}
    bad = ["%s: %s" % (name, t["note"] or t["state"]) for name, t in tiles.items() if t["state"] != "fresh"]
    if bad:
        return "FAIL", "; ".join(([problem] if problem else []) + bad)
    shown = float(re.match(r"-?[\d.]+", tiles["Speed"]["value"]).group())
    sent = reply["readings"]["speed"]["value"]
    if abs(shown - sent) > 0.3:  # the boat may move a little between the two looks
        return "FAIL", "Speed: carried %s, the boat sent %s" % (shown, sent)
    return "PASS", "the page and its live tiles came through whole, and %d other requests were refused" % len(REFUSED)


if __name__ == "__main__":
    sys.exit(br.run_check(check))
