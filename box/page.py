"""Puts the app and the half that joins it to Viam in one folder, ready to serve here or to hand to Viam."""
import json
import re
import shutil
from pathlib import Path

APP, JOIN = Path("/app"), Path("/viam-app")
START = '<script type="module" src="app.js"></script>'
STYLE = '<link rel="stylesheet" href="app.css">'


def build(to, app=APP, join=JOIN, version=""):
    """Copy both into `to`. `version` goes on every script's name, because Viam tells browsers to keep scripts for a day."""
    to = Path(to)
    if not (app / "index.html").is_file():
        raise SystemExit("The app isn't at ../app/web. Run this from the box folder of the whole package.")
    shutil.copytree(app, to, dirs_exist_ok=True)
    shutil.copytree(join, to / "viam", dirs_exist_ok=True)
    page = (to / "index.html").read_text(encoding="utf-8")
    if page.count(START) != 1 or page.count(STYLE) != 1:
        raise SystemExit("app/web/index.html no longer starts app.js or app.css the way box/page.py expects.")
    mark = "?v=" + re.sub(r"[^0-9.]", "", version) if version else ""
    joined = ('<script defer src="viam/vendor/viam-sdk.js%s"></script>\n'
              '<script defer src="viam/connect.js%s"></script>\n' % (mark, mark))
    start = START
    if mark:  # the map renames the scripts that scripts ask for, so a phone never runs new ones with old ones
        names = sorted("./" + script.relative_to(app).as_posix() for script in app.rglob("*.js"))
        renamed = json.dumps({"imports": {name: name + mark for name in names}}, indent=0)
        start = '<script type="importmap">\n%s\n</script>\n' % renamed + START.replace("app.js", "app.js" + mark)
        frame = to / "own/frame.html"  # an owner's panel runs in a page of its own, where the map doesn't reach
        frame.write_text(frame.read_text(encoding="utf-8").replace('src="frame.js"', 'src="frame.js%s"' % mark), encoding="utf-8")
        page = page.replace(STYLE, STYLE.replace("app.css", "app.css" + mark))
    (to / "index.html").write_text(page.replace(START, joined + start), encoding="utf-8")
    return to
