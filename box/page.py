"""Puts the app and the half that joins it to Viam in one folder, ready to serve here or to hand to Viam."""
import re
import shutil
from pathlib import Path

APP, JOIN = Path("/app"), Path("/viam-app")
START = '<script type="module" src="app.js"></script>'


def build(to, app=APP, join=JOIN, version=""):
    """Copy both into `to`. `version` goes on the join's name, because Viam tells browsers to keep scripts for a day."""
    to = Path(to)
    if not (app / "index.html").is_file():
        raise SystemExit("The app isn't at ../app/web. Run this from the box folder of the whole package.")
    shutil.copytree(app, to, dirs_exist_ok=True)
    shutil.copytree(join, to / "viam", dirs_exist_ok=True)
    page = (to / "index.html").read_text(encoding="utf-8")
    if page.count(START) != 1:
        raise SystemExit("app/web/index.html no longer starts app.js the way box/page.py expects.")
    mark = "?v=" + re.sub(r"[^0-9.]", "", version) if version else ""
    joined = ('<script defer src="viam/vendor/viam-sdk.js"></script>\n'
              '<script defer src="viam/connect.js%s"></script>\n' % mark)
    (to / "index.html").write_text(page.replace(START, joined + START), encoding="utf-8")
    return to
