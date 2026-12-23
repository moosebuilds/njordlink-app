"""Sets up the pretend box, joins the app to a box through Viam, and checks both. Runs inside Docker.

    login                      sign in to Viam: open the address it prints, and say yes
    setup                      make the pretend box in the owner's Viam account. Safe to run again
    machines                   list the machines the owner's account can see
    use NAME                   use a machine that's already there, such as a real box. Changes no setting on it
    forget                     cancel the app's key and take it off this computer
    check                      read the box through Viam and say PASS, FAIL or UNCONFIRMED
    serve                      serve the app on this computer (compose.yaml does this)
    publish --namespace NAME   hand the app to Viam to host, so a phone can open it. This makes the app public
"""
import argparse
import asyncio
import datetime
import http.server
import json
import logging
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.parse
from pathlib import Path

import page

VIAM = "app.viam.com"
APP_KEY, BOX_KEY = Path("/app-key/app.json"), Path("/box-keys/viam.json")
PRETEND = "pretend-njordlink"
SENSOR = "all-pgn"
READER = "ikonvert:/dev/ttyAMA0"  # the port a NjordLINK+ reads its gateway chip on
SETTINGS = {  # the reader and the names in Digital Yacht's own shared settings of 2025, without the part that sends
    "modules": [{"type": "registry", "name": "viam-labs_viamboat", "module_id": "viam-labs:viamboat", "version": "latest"}],
    "components": [
        {"name": SENSOR, "api": "rdk:component:sensor", "model": "viam-labs:viamboat:boat-all-pgn",
         "attributes": {"reader": READER}},
        {"name": "location", "api": "rdk:component:movement_sensor", "model": "viam-labs:viamboat:movement",
         "attributes": {"reader": READER}},
    ],
}


class Stop(Exception):
    """Something the owner or their agent has to settle. The words say what."""


# ---------------------------------------------------------------- Viam


async def account():
    """Viam's account door, opened with the sign-in that `login` kept, or with a key from the environment."""
    from viam.app.app_client import AppClient
    from viam.rpc import dial
    door = await dial._dial_app(VIAM)
    key_id, key = os.environ.get("VIAM_API_KEY_ID"), os.environ.get("VIAM_API_KEY")
    if key_id and key:
        token = await dial._get_access_token(door, key_id, dial.DialOptions.with_api_key(api_key=key, api_key_id=key_id))
    else:
        done = subprocess.run(["viam", "login", "print-access-token"], capture_output=True, text=True, timeout=60)
        token = done.stdout.strip().split("\n")[-1].strip()
        if done.returncode or not token:
            door.close()
            raise Stop("Nobody is signed in to Viam. Run: docker compose run --rm tools login")
    return door, AppClient(door, {"authorization": "Bearer " + token})


def pick(kind, things, wanted, flag):
    """The one thing, or the one asked for by name or id. More than one is the owner's choice."""
    if wanted:
        things = [t for t in things if wanted in (t.id, t.name)]
    if len(things) == 1:
        return things[0]
    if not things:
        raise Stop("No %s %s. The owner can add one at https://%s"
                   % (kind, "called " + wanted if wanted else "in this account yet", VIAM))
    raise Stop("There is more than one %s. Ask the owner which, then add %s ID.\n%s"
               % (kind, flag, "\n".join("  %s  %s" % (t.id, t.name) for t in things)))


async def every_machine(viam, wanted_org=None):
    found = []
    for org in await viam.list_organizations():
        if wanted_org and wanted_org not in (org.id, org.name):
            continue
        for place in await viam.list_locations(org.id):
            found += [(org, place, robot) for robot in await viam.list_robots(place.id)]
    return found


async def main_part(viam, robot_id):
    parts = await viam.get_robot_parts(robot_id=robot_id)
    return next((p for p in parts if p.main_part), parts[0])


def keep(path, what):
    """Write a key file that only its owner can read."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    with os.fdopen(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), "w") as out:
        json.dump(what, out)


async def point_the_app_at(viam, org, robot, part):
    """Give the app a key to this machine and no other, in the shape Viam's hosting gives one."""
    had = json.loads(APP_KEY.read_text()) if APP_KEY.is_file() else {}
    if had.get("machineId") == robot.id and had.get("hostname") == part.fqdn:
        return
    from viam.app.app_client import APIKeyAuthorization
    key, key_id = await viam.create_key(org.id, [APIKeyAuthorization("operator", "robot", robot.id)],
                                        "njordlink-app " + datetime.date.today().isoformat())
    old = had.get("credentials", {}).get("authEntity")
    keep(APP_KEY, {"hostname": part.fqdn, "machineId": robot.id,
                   "credentials": {"type": "api-key", "authEntity": key_id, "payload": key}})
    if old:  # one this program made earlier, for the machine the app has just stopped reading
        try:
            await viam.delete_key(old)
        except Exception as problem:
            print("The app's old key %s is still there. The owner can delete it on Viam's site. (%s)"
                  % (old, type(problem).__name__))


async def setup(args):
    door, viam = await account()
    try:
        have = [found for found in await every_machine(viam, args.org) if found[2].name == PRETEND]
        if len(have) > 1:
            raise Stop("There is more than one machine called %s. Ask the owner which to delete." % PRETEND)
        if have:
            org, place, robot = have[0]
        else:
            org = pick("organisation", list(await viam.list_organizations()), args.org, "--org")
            place = pick("location", list(await viam.list_locations(org.id)), args.location, "--location")
            robot = await viam.get_robot(await viam.new_robot(PRETEND, place.id))
        part = await main_part(viam, robot.id)
        if not (part.robot_config or {}).get("components"):
            await viam.update_robot_part(part.id, part.name, SETTINGS)
        keep(BOX_KEY, {"cloud": {"app_address": "https://%s:443" % VIAM, "id": part.id, "secret": part.secret}})
        await point_the_app_at(viam, org, robot, part)
        print("%s the pretend box: %s, in %s." % ("Found" if have else "Made", PRETEND, place.name))
        print("See it at https://%s/machine/%s" % (VIAM, robot.id))
        print("Now run: docker compose up -d --build box app")
    finally:
        door.close()


async def use(args):
    door, viam = await account()
    try:
        fits = [f for f in await every_machine(viam, args.org) if args.name in (f[2].name, f[2].id)]
        if len(fits) != 1:
            raise Stop("%s machines are called %s. Run `machines` and give the id." % (len(fits) or "No", args.name))
        org, _, robot = fits[0]
        await point_the_app_at(viam, org, robot, await main_part(viam, robot.id))
        print("The app now reads %s. No setting on it was changed." % robot.name)
        print("Now run: docker compose up -d --build app")
    finally:
        door.close()


async def forget(args):
    key = the_key()
    door, viam = await account()
    try:
        await viam.delete_key(key["credentials"]["authEntity"])
    finally:
        door.close()
    APP_KEY.unlink()
    print("The app's key is cancelled and gone. Nothing on the box was changed.")


async def machines(args):
    door, viam = await account()
    try:
        for org, place, robot in await every_machine(viam, args.org):
            print("%s  %s  (%s, %s)" % (robot.id, robot.name, org.name, place.name))
    finally:
        door.close()


# ---------------------------------------------------------------- the check


def the_key():
    if not APP_KEY.is_file():
        raise Stop("The app has no box yet. Run `setup` for a pretend one, or `use NAME` for your own.")
    return json.loads(APP_KEY.read_text())


EXPECTED = (  # what wires.py says, and how far out is still right
    ("128267", "Depth", 4.2, 0.15), ("127488", "Speed", 1800, 25), ("127250", "Heading", 90, 4),
    ("127508", "Voltage", 12.84, 0.02), ("127508", "Voltage", 12.71, 0.02),
)


def judge(reply, pretend):
    """(result, words) for one reply. Never says where she is."""
    kinds = {key.split("-")[0] for key in reply if re.match(r"\d{5,6}-\d+|[0-9A-Fa-f]{4,5}-[0-9A-Fa-f]{2}$", key)}
    if not kinds:
        return "FAIL", "The box answered, but with no NMEA 2000 messages."
    if not pretend:
        return "UNCONFIRMED", "%d kinds of message came back. Compare the app with the boat's own displays." % len(kinds)
    wrong = []
    for number, field, right, room in EXPECTED:
        got = [m.get(field) for key, m in reply.items() if key.startswith(number + "-") and isinstance(m, dict)]
        if not any(isinstance(v, (int, float)) and abs(v - right) <= room for v in got):
            wrong.append("%s should be about %s and was %s" % (field, right, got[0] if got else "missing"))
    tanks = sum(key.startswith("127505-") for key in reply)
    if tanks != 3:
        wrong.append("there should be 3 tanks and there were %d" % tanks)
    if wrong:
        return "FAIL", "; ".join(wrong) + "."
    return "PASS", "%d messages came back through Viam, and the ones checked match the pretend wires." % len(reply)


async def check(args):
    from viam.components.sensor import Sensor
    from viam.robot.client import RobotClient
    logging.disable(logging.CRITICAL)  # Viam's kit talks while it dials, and a check should print one line
    key = the_key()
    pretend = key["hostname"].startswith(PRETEND)
    clock = asyncio.get_running_loop().time
    until = clock() + args.wait
    while True:
        robot, result, words = None, "FAIL", "The box is on Viam but has no sensor yet. It may still be fetching its reader."
        try:
            options = RobotClient.Options.with_api_key(api_key=key["credentials"]["payload"],
                                                       api_key_id=key["credentials"]["authEntity"])
            robot = await asyncio.wait_for(RobotClient.at_address(key["hostname"], options), 30)
            sensors = [n.name for n in robot.resource_names if n.type == "component" and n.subtype == "sensor"]
            for name in sorted(sensors, key=lambda n: n != SENSOR):
                result, words = judge(dict(await Sensor.from_robot(robot, name).get_readings(timeout=15)), pretend)
                if result != "FAIL":
                    break
        except Exception as problem:  # a box that is starting refuses in several ways
            said = str(problem).replace(key["credentials"]["payload"], "<key>") or type(problem).__name__
            result, words = "FAIL", "The box did not answer through Viam: " + said[:200]
        finally:
            if robot:
                await robot.close()
        if result != "FAIL" or clock() > until:
            break
        await asyncio.sleep(5)
    print("%s: %s" % (result, words))
    return 0 if result == "PASS" else 1


# ---------------------------------------------------------------- the app


def handler(folder, read_key=the_key):
    """Serves the app as Viam's hosting does: under /machine/<id>/, with the key in a cookie named by the machine."""
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args):
            super().__init__(*args, directory=str(folder))

        def do_GET(self):
            # The first page hands out a key, so answer only a browser that asked for this computer by name.
            if (self.headers.get("Host") or "").split(":")[0] not in ("127.0.0.1", "localhost"):
                return self.send_error(403, "This page is for the computer it runs on")
            self.cookie, wanted = None, self.path.split("?")[0]
            if wanted == "/" or re.fullmatch(r"/machine/[^/]+/", wanted):
                # Read each time, so `setup` and `use` take effect on the next look without starting anything again.
                key = read_key()
                home = "/machine/%s/" % key["machineId"]
                # Only for this page, and only until the browser closes: a cookie on 127.0.0.1 is shared by every port.
                self.cookie = "%s=%s; Path=%s; SameSite=Strict" % (
                    key["machineId"], urllib.parse.quote(json.dumps(key)), home)
                if wanted != home:
                    self.send_response(302)
                    self.send_header("Location", home)
                    self.send_header("Content-Length", "0")
                    return self.end_headers()
            self.path = re.sub(r"^/machine/[^/]+/", "/", self.path)
            super().do_GET()

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            if getattr(self, "cookie", None):
                self.send_header("Set-Cookie", self.cookie)
            super().end_headers()

        def log_message(self, *args):
            pass
    return Handler


def serve(args):
    the_key()  # say so now if there isn't one
    with tempfile.TemporaryDirectory() as work:
        server = http.server.ThreadingHTTPServer(("0.0.0.0", args.port), handler(page.build(Path(work) / "site")))
        print("The app is ready. Open http://127.0.0.1:%s/ on this computer." % (os.environ.get("APP_PORT") or args.port))
        server.serve_forever()


# ---------------------------------------------------------------- Viam's hosting


def bundle(work, namespace, org_id, version, **places):
    """The folder and the archive Viam wants. The app is in dist/ because Viam serves only a page's own folder."""
    work = Path(work)
    page.build(work / "dist", version=version, **places)
    (work / "meta.json").write_text(json.dumps({
        "module_id": "%s:njordlink-app" % namespace,
        "visibility": "public",  # Viam hosts nothing else
        "description": "The NjordLINK app. It shows a boat's NMEA 2000 readings and changes nothing aboard.",
        "applications": [{
            "name": "njordlink", "type": "single_machine", "entrypoint": "dist/index.html", "allowedOrgIds": [org_id],
            "customizations": {"machinePicker": {"heading": "Your boat", "subheading": "Pick the box to look at."}},
        }],
    }, indent=2), encoding="utf-8")
    with tarfile.open(work / "app.tar.gz", "w:gz") as pack:
        pack.add(work / "meta.json", "meta.json")
        pack.add(work / "dist", "dist")
    return work


async def publish(args):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", args.namespace):
        raise Stop("A namespace is small letters, numbers and dashes.")
    if not args.owner_said_yes:
        raise Stop("This puts a copy of the app in Viam's public list, under the owner's name there. Only people in the\n"
                   "owner's own organisation can open it, but anyone can download the files. Keys are never in it.\n"
                   "Ask the owner. If they say yes, run it again with --owner-said-yes")
    door, viam = await account()
    try:
        org = next((o for o in await viam.list_organizations() if o.public_namespace == args.namespace), None)
    finally:
        door.close()
    if not org:
        raise Stop("None of the owner's organisations has the namespace %s. The owner sets it once, on Viam's site,\n"
                   "under their organisation's settings." % args.namespace)

    def viam_tool(where, *what):
        return subprocess.run(["viam", "module", *what], cwd=where, timeout=300, capture_output=True, text=True)

    with tempfile.TemporaryDirectory() as work, tempfile.TemporaryDirectory() as aside:
        bundle(work, args.namespace, org.id, args.version)
        done = first = viam_tool(work, "update")
        if done.returncode:  # the first time there's nothing to update
            made = viam_tool(aside, "create", "--name", "njordlink-app", "--public-namespace", args.namespace)
            done = first if made.returncode else viam_tool(work, "update")
        if not done.returncode:
            done = viam_tool(work, "upload", "--version", args.version, "--platform", "any", "--upload", "app.tar.gz")
        if done.returncode:
            raise Stop("Viam said no: " + (done.stderr or done.stdout).strip()[-400:])
    print("Viam has it. In a few minutes open https://njordlink_%s.viamapplications.com on any phone." % args.namespace)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    todo = ap.add_subparsers(dest="what", required=True)
    todo.add_parser("login")
    for name in ("setup", "machines", "use", "forget"):
        one = todo.add_parser(name)
        one.add_argument("--org", help="organisation, by name or id")
        if name == "setup":
            one.add_argument("--location", help="location, by name or id")
        if name == "use":
            one.add_argument("name", help="the machine's name or id")
    todo.add_parser("check").add_argument("--wait", type=int, default=120, help="seconds to keep trying while a box starts")
    todo.add_parser("serve").add_argument("--port", type=int, default=8012)
    pub = todo.add_parser("publish")
    pub.add_argument("--namespace", required=True)
    now = datetime.datetime.now(datetime.timezone.utc)  # each upload needs a higher number, with no leading noughts
    pub.add_argument("--version", default="0.%s.%d" % (now.strftime("%Y%m%d"), now.hour * 3600 + now.minute * 60 + now.second))
    pub.add_argument("--owner-said-yes", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.what == "login":
            return subprocess.run(["viam", "login", "--no-browser"]).returncode
        if args.what == "serve":
            return serve(args)
        return asyncio.run(globals()[args.what](args)) or 0
    except Stop as why:
        print(why, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
