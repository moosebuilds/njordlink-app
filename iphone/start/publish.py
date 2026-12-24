"""Hands the page the iPhone app signs in at to Viam, with the standard page beside it. The app's publisher runs this; owners never do.

    docker compose run --rm -T -v <apps>:/apps:ro --entrypoint python tools /apps/iphone/start/publish.py \\
        --namespace NAME [--anyone] --owner-said-yes

<apps> is the folder that holds iphone. Run it from the package's box folder. Without --anyone only people in the publisher's own organisation can open it.
"""
import argparse
import asyncio
import datetime
import json
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
APPS = HERE.parents[1]
NAME = "njordlink-start"
ABOUT = "Where the NjordLINK iPhone app signs in."


def build(to, page, app, join, version=""):
    """One folder: this page is index.html and the standard page is boat.html. Viam's hosting wants no folders of pages."""
    to = Path(to)
    page.build(to, app=app, join=join, version=version)
    boat = (to / "index.html").read_text(encoding="utf-8")
    first = '<script defer src="viam/vendor/viam-sdk.js'
    if boat.count(first) != 1:
        raise SystemExit("page.py no longer writes the page the way this expects.")
    (to / "boat.html").write_text(boat.replace(first, '<script defer src="standard.js"></script>\n' + first), encoding="utf-8")
    for name in ("index.html", "start.js", "account.js", "standard.js"):
        shutil.copy(HERE / name, to / name)
    if version:  # page.py marks the app's own scripts; these are ours
        for name, script in (("index.html", "start.js"), ("boat.html", "standard.js")):
            words = (to / name).read_text(encoding="utf-8")
            (to / name).write_text(words.replace('src="%s"' % script, 'src="%s?v=%s"' % (script, version)), encoding="utf-8")
        starts = (to / "start.js").read_text(encoding="utf-8")
        (to / "start.js").write_text(starts.replace('"./account.js"', '"./account.js?v=%s"' % version), encoding="utf-8")
    return to


async def publish(args, tools):
    door, viam = await tools.account()
    try:
        org = next((o for o in await viam.list_organizations() if o.public_namespace == args.namespace), None)
        if not org:
            raise tools.Stop("That account has no organisation called %s." % args.namespace)
        await tools.not_somebody_elses(viam, org, NAME, ABOUT)
    finally:
        door.close()
    page = {"name": NAME, "type": "multi_machine", "entrypoint": "dist/index.html"}
    if not args.anyone:
        page["allowedOrgIds"] = [org.id]
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        build(work / "dist", tools.page, APPS / "app/web", APPS / "box/viam-app", args.version)
        (work / "meta.json").write_text(json.dumps({"module_id": "%s:%s" % (args.namespace, NAME), "visibility": "public",
                                                    "description": ABOUT, "applications": [page]}, indent=2), encoding="utf-8")
        with tarfile.open(work / "app.tar.gz", "w:gz") as pack:
            pack.add(work / "meta.json", "meta.json")
            pack.add(work / "dist", "dist")
        tools.upload(work, args.namespace, NAME, args.version, "app.tar.gz")
    print("Viam has it: https://%s_%s.viamapplications.com" % (NAME, args.namespace))


def main():
    sys.path.insert(0, "/tools")
    import tools
    now = datetime.datetime.now(datetime.timezone.utc)
    asks = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    asks.add_argument("--namespace", required=True)
    asks.add_argument("--anyone", action="store_true", help="let any Viam account open it, not only the publisher's organisation")
    asks.add_argument("--owner-said-yes", action="store_true")
    asks.add_argument("--version", default="0.%s.%d" % (now.strftime("%Y%m%d"), now.hour * 3600 + now.minute * 60 + now.second))
    args = asks.parse_args()
    try:
        if not args.owner_said_yes:
            raise tools.Stop("This puts a page in Viam's public list under that name. Ask first, then add --owner-said-yes")
        asyncio.run(publish(args, tools))
    except tools.Stop as why:
        sys.exit(str(why))


main() if __name__ == "__main__" else None
