"""Carries one page request to an app beside the boat and brings the reply back.

Viam delivers the request to `carry` and takes the reply away, so the app needs no open port
and no VPN. It makes GET requests, to the listed paths of one app, and nothing else.
"""

import sys
from pathlib import Path

# In this repository boat_reader.py is in starter-screen/. In a module folder it sits beside this file.
for folder in Path(__file__).resolve().parents:
    sys.path.append(str(folder / "starter-screen"))
import boat_reader as br  # noqa: E402

# Replace both with the owner's own app: where it answers, and every path its pages read.
APP = "http://127.0.0.1:8766"
PATHS = ("/", "/tiles.json")


def carry(request, app=APP):
    """request is {"path": "/tiles.json"}. Returns {"status", "type", "body"}, body as text.

    Text, because a missing value inside a Viam reading can arrive as 0 in a Python program.
    """
    def refuse(status, words):
        return {"status": status, "type": "text/plain", "body": words}

    if not isinstance(request, dict) or set(request) != {"path"}:
        return refuse(400, 'send {"path": "/..."} and nothing else')
    if request["path"] not in PATHS:
        return refuse(403, "that path is not on the list")
    try:
        status, kind, body = br.get(app + request["path"])
    except br.Unreachable:
        return refuse(502, "the app is not answering")
    if status != 200:
        return refuse(502, "the app answered with an error")
    if len(body) > br.LARGEST_REPLY:
        return refuse(502, "the app's reply is too large")
    try:
        return {"status": 200, "type": kind, "body": body.decode("utf-8")}
    except UnicodeDecodeError:
        return refuse(502, "the app's reply is not text")
