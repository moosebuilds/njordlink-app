"""Three pretend plugs, answering as a Shelly and a Tasmota do. Every figure is invented.

    pretend.py --port 127.0.0.1:18080

A real plug has an address to itself, so each has a port to itself: the one given and the next two.

    Cabin heater    a Shelly. After a change it takes orders but does nothing with them for 3 seconds, as if it's slow
    Dehumidifier    a Shelly
    Galley lights   a Tasmota
"""
import argparse
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

SLOW = 3  # seconds


class Plug:
    def __init__(self, label, kind, watts, on, slow=0):
        self.label, self.kind, self.full, self.on, self.slow = label, kind, watts, on, slow
        self.changed, self.lock = -SLOW, threading.Lock()

    def order(self, on):
        """What it was before. Each order is printed, so it can be seen how many came."""
        with self.lock:
            was, now = self.on, time.monotonic()
            obeys = now - self.changed >= self.slow
            if obeys and was != on:
                self.on, self.changed = on, now
            print("%s: asked for %s%s" % (self.label, "on" if on else "off", "" if obeys else ", and ignored it"), flush=True)
            return was

    def watts(self):
        return round(self.full * (1 + 0.01 * (int(time.time()) % 5 - 2)), 1) if self.on else 0.0

    def shelly(self, path, given):
        """(HTTP status, answer)"""
        if path not in ("/rpc/Switch.GetStatus", "/rpc/Switch.Set"):
            return 404, {"code": 404, "message": "No handler for " + path}
        if given.get("id") != "0":
            return 500, {"code": -105, "message": "Argument 'id', value %s not found!" % given.get("id")}
        if path == "/rpc/Switch.GetStatus":
            watts = self.watts()
            return 200, {"id": 0, "source": "HTTP_in", "output": self.on, "apower": watts, "voltage": 230.4,
                         "current": round(watts / 230.4, 3), "temperature": {"tC": 31.2, "tF": 88.2}}
        if given.get("on") not in ("true", "false"):
            return 500, {"code": -103, "message": "Missing or bad argument 'on'!"}
        return 200, {"was_on": self.order(given["on"] == "true")}

    def tasmota(self, path, given):
        """(HTTP status, answer)"""
        word, _, rest = given.get("cmnd", "").partition(" ")
        if path != "/cm":
            return 404, {}
        if word.upper() == "STATUS" and rest == "0":
            power = "ON" if self.on else "OFF"
            return 200, {"Status": {"Module": 0, "DeviceName": self.label, "FriendlyName": [self.label]},
                         "StatusNET": {"Hostname": "pretend-lights"},
                         "StatusSNS": {"Time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                       "ENERGY": {"Power": round(self.watts()), "Voltage": 230}},
                         "StatusSTS": {"POWER": power, "Wifi": {"SSId": "Pretend boat", "RSSI": 100}}}
        if word.upper() == "POWER":
            if rest.upper() in ("ON", "OFF"):
                self.order(rest.upper() == "ON")
            return 200, {"POWER": "ON" if self.on else "OFF"}
        return 200, {"Command": "Unknown"}


def serve(host, port, plug):
    class Door(BaseHTTPRequestHandler):
        def do_GET(self):
            asked = urlsplit(self.path)
            status, answer = getattr(plug, plug.kind)(asked.path, {k: v[-1] for k, v in parse_qs(asked.query).items()})
            body = json.dumps(answer).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    class Server(ThreadingHTTPServer):
        allow_reuse_port = False  # a port that's in use has to be an error

    return Server((host, port), Door)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", required=True, help="host:port, such as 127.0.0.1:18080")
    host, _, port = ap.parse_args().port.rpartition(":")
    if not host or not port.isdigit():
        ap.error("--port has to be host:port, such as 127.0.0.1:18080")
    plugs = (Plug("Cabin heater", "shelly", 1500, False, SLOW), Plug("Dehumidifier", "shelly", 240, True),
             Plug("Galley lights", "tasmota", 18, True))
    try:
        servers = [serve(host, int(port) + n, plug) for n, plug in enumerate(plugs)]
    except (OSError, OverflowError) as why:
        print("The pretend plugs can't use %s:%s and the next two ports: %s" % (host, port, why), file=sys.stderr)
        return 2
    for server in servers:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    print("The pretend plugs are ready.", flush=True)
    threading.Event().wait()


if __name__ == "__main__":
    sys.exit(main())
