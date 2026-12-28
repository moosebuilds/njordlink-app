"""Sets up the pretend box, joins the app to a box through Viam, and checks both. Runs inside Docker.

    signin                     give the address the owner says yes at, or say they're signed in. Never waits for them.
                               Start `docker compose up -d signin` first: that does the waiting
    login                      the same for a person at a terminal: it prints the address and waits
    connectors [--json]        list what a pretend box can be given, such as an engine
    setup [--with ID,ID] [--switches NAME,NAME] [--shows NAME,NAME]
                               make the pretend box in the owner's Viam account, with those connectors. Safe to run again.
                               It stops if a real box follows one of their programs, until --also names that box
    trouble [ID,ID | none]     list the troubles a pretend box can be given, turn those on, or turn them all off
    send FOLDER                put a program on the box the app reads, pretend or real. Send it again to update it.
                               To the pretend box, it stops if a real box follows the same program, until --also names that box
    plugs                      list the USB serial adapters on the box the app reads, to choose a port for `send` or `move`.
                               It puts a small look-only program on the box and takes it off again
    move NAME [--port ID=PORT] put every program on the pretend box onto a real one, and point the app at it.
                               Without --owner-said-yes it only says what it would do
    undo-move NAME             take off what `move` put on, and nothing else
    machines                   list the machines the owner's account can see
    use NAME                   use a machine that's already there, such as a real box. Changes no setting on it
    forget                     cancel the app's key and take it off this computer
    check                      read the box through Viam and say PASS, FAIL or UNCONFIRMED
    scan [--wait SECONDS] [--json]
                               read the box through Viam and say what's aboard, what it can't tell, and what to ask
    serve                      serve the app on this computer (compose.yaml does this)
    publish --namespace NAME   hand the app to Viam to host, so a phone can open it. This makes the app public
"""
import argparse
import asyncio
import base64
import datetime
import http.server
import json
import logging
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.parse
from pathlib import Path

import page
import wires

VIAM = "app.viam.com"
APP_KEY, BOX_KEY = Path("/app-key/app.json"), Path("/box-keys/viam.json")
PICKS, CONNECTORS = Path("/box-keys/picks.json"), Path("/connectors")
MOVED = Path("/box-keys/moved.json")  # what `move` put on each real box, so `undo-move` takes off that and no more
PLUGS = "mine/usb-plugs"  # the program that lists a box's USB plugs. It's only on a box while `plugs` asks it
LOOKED = Path("/box-keys/looked.json")  # each box `plugs` has put that on and not yet taken it off, in the shape of MOVED
SIGNIN = Path("/owner-keys/signin.json")  # the address that's waiting for the owner's yes
PRETEND = "pretend-njordlink"
OURS = "A program for the NjordLINK app, put on this box by its owner."  # what Viam's list says of each program from here
APP = "The NjordLINK app."
SENSOR = "all-pgn"
READER = "ikonvert:/dev/ttyAMA0"  # the port a NjordLINK+ reads its gateway chip on
SENDER = {"name": "sender", "api": "rdk:component:generic", "model": "viam-labs:viamboat:sender",
          "attributes": {"reader": READER}}  # puts a message on the boat's network. The app sends it a switch, and nothing else
SETTINGS = {  # the reader, the sender and the names in Digital Yacht's own shared settings of 2025
    "modules": [{"type": "registry", "name": "viam-labs_viamboat", "module_id": "viam-labs:viamboat", "version": "latest"}],
    "components": [
        {"name": SENSOR, "api": "rdk:component:sensor", "model": "viam-labs:viamboat:boat-all-pgn",
         "attributes": {"reader": READER}},
        {"name": "location", "api": "rdk:component:movement_sensor", "model": "viam-labs:viamboat:movement",
         "attributes": {"reader": READER}},
        SENDER,
    ],
}


class Stop(Exception):
    """Something the owner or their agent has to settle. The words say what."""


# ---------------------------------------------------------------- what can be picked


NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")


def connector(path):
    """What one connector.json says. A ValueError says what's wrong with it."""
    it = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(it, dict):
        raise ValueError("it isn't a list of named things")

    def need(right, field):
        if not right:
            raise ValueError("%s is missing or wrong" % field)
    need(it.get("id") == path.parent.name and NAME.fullmatch(it["id"]), "id")
    for field in ("label", "ask", "buy", "stage"):
        need(isinstance(it.get(field), str) and it[field].strip(), field)
    need(it.get("plug") in ("usb-can", "usb-serial", "nmea2000", "network"), "plug")
    need(isinstance(it.get("sources"), list) and all(isinstance(s, str) for s in it["sources"]), "sources")
    need("port" in it, "port")
    need("component" in it, "component")
    port, part = it["port"], it["component"]
    if it["plug"] == "nmea2000":
        need(port is None, "port")
        need(part is None, "component")
        return it
    network = it["plug"] == "network"  # its pretend part answers at an address on the box itself
    need(isinstance(port, str) and re.fullmatch(r"(127\.0\.0\.1|localhost):\d{1,5}" if network else r"/dev/\w+", port), "port")
    need(isinstance(part, dict), "component")
    need(isinstance(part.get("name"), str) and NAME.fullmatch(part["name"]), "component.name")
    need(isinstance(part.get("model"), str) and re.fullmatch(r"[\w-]+", part["model"]), "component.model")
    about = part.get("attributes")
    need(isinstance(about, dict) and ('"address": "%s' % port in json.dumps(about) if network
                                      else about.get("channel") == port), "component.attributes")
    return it


def every_connector():
    """{id: what it says}. One that can't be read is left out, with a line that names the file."""
    found = {}
    for path in sorted(CONNECTORS.glob("*/connector.json")):
        try:
            found[path.parent.name] = connector(path)
        except (OSError, ValueError) as problem:
            print("Left out %s: %s" % (path, problem), file=sys.stderr)
    return found


def listed(found):
    return "\n".join("  %-22s %s. %s" % (i, it["label"], it["stage"]) for i, it in found.items()) or "  (none)"


def connectors(args):
    found = every_connector()
    print(json.dumps(list(found.values()), indent=2, ensure_ascii=False) if args.json else listed(found))


def troubles_on():
    return json.loads(PICKS.read_text(encoding="utf-8")).get("troubles", []) if PICKS.is_file() else []


def trouble(args):
    """Give the pretend box the troubles real ones have had. The box takes them up within a second or two, as it runs."""
    if args.ids:
        ids = [] if args.ids == "none" else list(dict.fromkeys(i.strip() for i in args.ids.split(",") if i.strip()))
        wrong = [i for i in ids if i not in wires.TROUBLES]
        if wrong:
            raise Stop("There's no trouble called %s. There are: %s." % (", ".join(wrong), ", ".join(wires.TROUBLES)))
        if not BOX_KEY.is_file():
            raise Stop("There's no pretend box here yet. Run setup first.")
        picks = json.loads(PICKS.read_text(encoding="utf-8")) if PICKS.is_file() else {"connectors": wires.NO_PICKS}
        if "engine-alarm" in ids and ENGINE not in picks["connectors"]:
            raise Stop("engine-alarm needs the pick %s. Run setup again with it." % ENGINE)
        keep(PICKS, {**picks, "troubles": ids})
    on = troubles_on()
    print("\n".join("%-4s %s: %s." % ("ON" if one in on else "", one, words) for one, words in wires.TROUBLES.items()))


def picked(wanted):
    """The connectors asked for by id, or a Stop with the list."""
    found = every_connector()
    ids = list(dict.fromkeys(i.strip() for i in wanted.split(",") if i.strip()))
    wrong = [i for i in ids if i not in found]
    if wrong or not ids:
        raise Stop("%s. These can be picked:\n%s"
                   % ("There's no connector called " + ", ".join(wrong) if wrong else "Nothing was picked", listed(found)))
    picks = [found[i] for i in ids]
    for what, used in (("port", [it["port"] for it in picks if it["port"]]),
                       ("name", [it["component"]["name"] for it in picks if it["component"]])):
        if len(set(used)) < len(used):
            raise Stop("Two of those use the same %s, so they can't be on one pretend box together." % what)
    return picks


# ---------------------------------------------------------------- Viam


def keys_given():
    """(id, key) from the environment, or None. It's another way to sign in, for an agent that was given one."""
    both = os.environ.get("VIAM_API_KEY_ID"), os.environ.get("VIAM_API_KEY")
    return both if all(both) else None


def waiting():
    """The address that `signin --hold` is keeping open for the owner's yes, or None."""
    try:
        return json.loads(SIGNIN.read_text())["address"] if time.time() - SIGNIN.stat().st_mtime < 5 else None
    except (OSError, ValueError):
        return None


def kept_token(wait=60):
    """What Viam's tool kept when the owner signed in, or "" if nobody has."""
    address = waiting()
    if address:  # that tool writes its file each time it's asked, and could write over a yes
        raise Stop("A sign-in to Viam is waiting for the owner's yes, so nothing was done. The address is:\n  %s\n"
                   "Run this again once they've said yes. If they were signed in already: docker compose stop signin" % address)
    done = subprocess.run(["viam", "login", "print-access-token"], capture_output=True, text=True, timeout=wait)
    return "" if done.returncode else done.stdout.strip().split("\n")[-1].strip()


def hold_signin():
    """What compose.yaml's `signin` does: keep one address open, and a new one when that runs out, until there's a yes."""
    SIGNIN.unlink(missing_ok=True)
    while True:
        viam_tool = subprocess.Popen(["viam", "login", "--no-browser"], text=True,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for line in viam_tool.stdout:
            address = re.search(r"https://\S+", line)
            if address:
                keep(SIGNIN, {"address": address[0]})
                break
            print(line, end="")
        while viam_tool.poll() is None:
            if SIGNIN.is_file():
                os.utime(SIGNIN)  # so `signin` can tell that this is still waiting
            time.sleep(1)
        SIGNIN.unlink(missing_ok=True)
        if not viam_tool.returncode:
            print("The owner is signed in to Viam.")
            return 0
        print("That ended without a yes. Starting again.")
        time.sleep(3)


def signin(args):
    if args.hold:
        return hold_signin()
    if keys_given():
        asyncio.run(try_the_key())
        print("Signed in to Viam with the key in VIAM_API_KEY. There's nothing for the owner to do.")
        return 0
    until = time.monotonic() + 10
    while True:
        address = waiting()
        if address:
            print("Give the owner this address. They open it, check that the code matches, and say yes:\n  %s\n"
                  "Then run this again. It says when they're signed in, or gives a new address if that one has run out." % address)
            return 0
        try:
            if kept_token(5):
                print("The owner is signed in to Viam.")
                return 0
        except subprocess.TimeoutExpired:
            pass
        if time.monotonic() > until:
            raise Stop("Nobody is signed in, and there's no address waiting. Run: docker compose up -d signin\n"
                       "Then run this again. If you've done that, look at: docker compose logs signin")
        time.sleep(1)


async def try_the_key():
    try:
        door, _ = await account()
    except Exception as problem:
        raise refused(getattr(problem, "message", None) or problem)
    door.close()


async def account():
    """Viam's account door, opened with the sign-in that `login` kept, or with a key from the environment."""
    from viam.app.app_client import AppClient
    from viam.rpc import dial
    door = await dial._dial_app(VIAM)
    if keys_given():
        key_id, key = keys_given()
        token = await dial._get_access_token(door, key_id, dial.DialOptions.with_api_key(api_key=key, api_key_id=key_id))
    else:
        try:
            token = kept_token()
        except Stop:
            door.close()
            raise
        if not token:
            door.close()
            raise Stop("Nobody is signed in to Viam. Run: docker compose up -d signin\n"
                       "Then: docker compose run --rm tools signin")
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


def parse_switches(raw, picks):
    """The owner's switch names from --switches, checked against the picks and rules, or a Stop."""
    ids = [it["id"] for it in picks or ()]
    if wires.SWITCHING not in ids:
        raise Stop("--switches needs %s in --with." % wires.SWITCHING)
    if not raw.strip():
        raise Stop("Give 1 to 28 switch names, separated by commas.")
    names = [part.strip() for part in raw.split(",")]
    try:
        return wires.check_switches(names, ids)
    except ValueError as problem:
        words = str(problem)
        raise Stop(words[0].upper() + words[1:] + ".")


def parse_shows(raw, picks):
    """Which readings the owner's own displays show, from --shows, or a Stop."""
    if picks is None:
        raise Stop("--shows needs --with. If there's nothing else aboard, that's --with nmea2000.")
    try:
        return wires.check_shows([part.strip().lower() for part in raw.split(",") if part.strip()])
    except ValueError as problem:
        words = str(problem)
        raise Stop(words[0].upper() + words[1:] + ".")


async def setup(args):
    picks = picked(args.with_) if args.with_ is not None else None
    switch_list = parse_switches(args.switches, picks) if args.switches is not None else None
    shows = parse_shows(args.shows, picks) if args.shows is not None else None
    programs = [{**program(CONNECTORS / it["id"]), "as_new": True} for it in picks or () if it["component"]]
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
        if programs:
            namespace = namespace_of(org)  # before anything is made
            # Every machine the account sees, so --org can't hide a real box.
            await nobody_else_gets_it(viam, await every_machine(viam), ["%s:%s" % (namespace, one["id"]) for one in programs], args.also)
        if not have:
            robot = await viam.get_robot(await viam.new_robot(PRETEND, place.id))
        part = await main_part(viam, robot.id)
        if not (part.robot_config or {}).get("components"):
            await viam.update_robot_part(part.id, part.name, SETTINGS)
        elif not any(one.get("name") == SENDER["name"] for one in part.robot_config["components"]):
            # A pretend box from before the app could switch. Everything else on it stays as it is.
            await viam.update_robot_part(part.id, part.name, {**part.robot_config, "components": [
                *part.robot_config["components"], SENDER]}, last_known_update=part.last_updated)
        keep(BOX_KEY, {"cloud": {"app_address": "https://%s:443" % VIAM, "id": part.id, "secret": part.secret}})
        await point_the_app_at(viam, org, robot, part)
        if programs or picks is not None and org.public_namespace:  # with no namespace, none was ever put on
            await put_on(viam, org, robot, programs, args.version, only=True)
        changed_picks = picks is not None
        if picks is not None:  # last, so a box never has a pretend plug that nothing reads
            saved = {"connectors": [it["id"] for it in picks]}
            if switch_list:
                saved["switches"] = switch_list
            if shows:
                saved["shows"] = shows
            keep(PICKS, saved)
        elif PICKS.is_file():
            try:
                existing = json.loads(PICKS.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                existing = None
            if isinstance(existing, dict) and "switches" in existing:
                existing.pop("switches")
                keep(PICKS, existing)
                changed_picks = True
        print("%s the pretend box: %s, in %s." % ("Found" if have else "Made", PRETEND, place.name))
        print("See it at https://%s/machine/%s" % (VIAM, robot.id))
        # A box that's already running reads its picks only when it starts.
        print("Now run: docker compose up -d --build %sbox app" % ("--force-recreate " if changed_picks else ""))
    finally:
        door.close()


async def called(viam, args):
    """The one machine with that name or id."""
    fits = [f for f in await every_machine(viam, args.org) if args.name in (f[2].name, f[2].id)]
    if len(fits) != 1:
        raise Stop("%s machines are called %s. Run `machines` and give the id." % (len(fits) or "No", args.name))
    return fits[0]


async def use(args):
    door, viam = await account()
    try:
        org, _, robot = await called(viam, args)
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


# ---------------------------------------------------------------- programs on a box


# The model's name in a program: MODEL = "your-namespace:your-program:reader". Only its last part is the writer's to choose.
MODEL = re.compile(r"""(\bMODEL\b[^=\n]*=[^"'\n]*["'])[\w-]+:[\w-]+:([\w-]+)(["'])""")


def program(folder, name=None, attributes=None):
    """What `put_on` needs to know about a folder: a connector's, or one the owner's agent wrote in the same shape."""
    folder = Path("/", folder).resolve()
    if folder.name == "module" and (folder.parent / "connector.json").is_file():
        folder = folder.parent
    part, files = {}, folder
    if (folder / "connector.json").is_file():
        try:
            part, files = connector(folder / "connector.json")["component"], folder / "module"
        except (OSError, ValueError) as problem:
            raise Stop("%s: %s" % (folder / "connector.json", problem))
        if not part:
            raise Stop("%s comes in on the NMEA 2000 plug, which the box reads already. There's nothing to send." % folder.name)
    for file in ("main.py", "run.sh", "requirements.txt"):
        if not (files / file).is_file():
            raise Stop("There's no %s in %s. A program is a folder with main.py, run.sh and requirements.txt." % (file, files))
    if folder.name == "njordlink-app" or not all(NAME.fullmatch(n) for n in (folder.name, name or folder.name)):
        raise Stop("The folder's name goes on the program, so use small letters, numbers and dashes, and not njordlink-app.")
    said = {m[2] for m in MODEL.finditer((files / "main.py").read_text(encoding="utf-8", errors="replace"))}
    if part:
        said = {part["model"]}
    if len(said) != 1:
        raise Stop('main.py needs one line like MODEL = "your-namespace:your-program:reader". The first two parts are filled in.')
    return {"id": folder.name, "files": files, "model": said.pop(), "name": name or part.get("name") or folder.name,
            "starts_with": part.get("attributes", {}), "attributes": attributes or {}}


def namespace_of(org):
    if not org.public_namespace:
        raise Stop("A program needs a namespace, which is a short name for the owner's organisation on Viam. %s has none.\n"
                   "The owner sets it once, on Viam's site, under their organisation's settings." % org.name)
    return org.public_namespace


def secrets():
    """The keys this computer holds, so none is ever printed or sent."""
    held = [os.environ.get("VIAM_API_KEY")]
    for path, group, field in ((APP_KEY, "credentials", "payload"), (BOX_KEY, "cloud", "secret")):
        if path.is_file():
            held.append(json.loads(path.read_text())[group][field])
    return [key for key in held if key]


def refused(words):
    words = str(words).strip()
    for key in secrets():
        words = words.replace(key, "<key>")
    return Stop("Viam said no: " + words[-400:])


async def not_somebody_elses(viam, org, name, made_here):
    """Stop if the owner's list on Viam has a module of this name that wasn't made here. Sending would write over it."""
    there = next((m for m in await viam.list_modules(org.id) if m.module_id == "%s:%s" % (org.public_namespace, name)), None)
    if there and not there.description.startswith(made_here):
        raise Stop("The owner already has a module called %s on Viam, and this didn't make it. Nothing was sent, so it's as it\n"
                   "was. Give the folder another name and send it again." % name)


def upload(work, namespace, name, version, archive):
    """Hand a folder with a meta.json and an archive to Viam, making the module there if it's new."""
    signed_in = {}

    def viam_tool(where, *what, group="module"):
        return subprocess.run(["viam", group, *what], cwd=where, timeout=300, capture_output=True, text=True, **signed_in)

    try:
        with tempfile.TemporaryDirectory() as aside, tempfile.TemporaryDirectory() as home:
            if keys_given():  # in a home of its own, so the owner's own sign-in stays as it is
                signed_in["env"] = {**os.environ, "HOME": home}
                done = viam_tool(aside, "api-key", "--key-id=%s" % keys_given()[0], "--key=%s" % keys_given()[1], group="login")
                if done.returncode:
                    raise refused(done.stderr or done.stdout)
            done = first = viam_tool(work, "update")
            if done.returncode:  # the first time there's nothing to update
                made = viam_tool(aside, "create", "--name", name, "--public-namespace", namespace)
                done = first if made.returncode else viam_tool(work, "update")
            if not done.returncode:
                done = viam_tool(work, "upload", "--version", version, "--platform", "any", "--upload", archive)
    except subprocess.TimeoutExpired:
        raise Stop("Viam didn't answer in five minutes. Try again.")
    if done.returncode:
        raise refused(done.stderr or done.stdout)


def pack(work, one, namespace):
    """A copy of a program with the owner's namespace in it, and the archive Viam wants. Private, always."""
    work, model = Path(work), "%s:%s:%s" % (namespace, one["id"], one["model"])
    shutil.copytree(one["files"], work / "program", symlinks=True,
                    ignore=shutil.ignore_patterns(".*", "__pycache__", "venv"))
    (work / "meta.json").write_text(json.dumps({
        "module_id": "%s:%s" % (namespace, one["id"]),
        "visibility": "private",
        "description": OURS,
        "models": [{"api": "rdk:component:sensor", "model": model}],
        "entrypoint": "run.sh",
    }, indent=2), encoding="utf-8")
    for file in (work / "program").rglob("*"):
        if file.is_symlink():
            raise Stop("%s is a link to somewhere else. Put the file itself in the folder." % file.name)
        if not file.is_file():
            continue
        body = file.read_bytes()
        if any(key.encode() in body for key in secrets()):
            raise Stop("%s has a key in it. Take it out: a program never needs one." % file.name)
        if file.suffix == ".sh":  # Git on Windows may have turned the line endings round
            file.write_bytes(body.replace(b"\r\n", b"\n"))
        if file == work / "program/main.py":
            file.write_bytes(re.sub(MODEL.pattern.encode(), lambda m: m[1] + model.encode() + m[3], body))
    shutil.copy(work / "meta.json", work / "program")  # a program can read its model's full name there too

    def may_run(entry):
        entry.mode = 0o755 if entry.isdir() or entry.name.endswith(".sh") else 0o644
        return entry
    with tarfile.open(work / "program.tar.gz", "w:gz") as archive:
        for file in sorted((work / "program").iterdir()):
            archive.add(file, file.name, filter=may_run)


def joined(settings, programs, namespace):
    """The machine's settings with these programs added or updated, and everything else as it was."""
    settings = json.loads(json.dumps(settings or {}))
    modules, parts = settings.setdefault("modules", []), settings.setdefault("components", [])
    for one in programs:
        module_id = "%s:%s" % (namespace, one["id"])
        module = next((m for m in modules if m.get("module_id") == module_id), None)
        if module is None:
            if any(m.get("name") == one["id"] for m in modules):
                raise Stop("The box already has another program called %s. Rename the folder and send it again." % one["id"])
            modules.append(module := {"type": "registry", "name": one["id"], "module_id": module_id})
        module["version"] = "latest"
        part = next((c for c in parts + settings.get("services", []) if c.get("name") == one["name"]), None)
        if part is None:
            parts.append(part := {"name": one["name"], "api": "rdk:component:sensor", "attributes": one["starts_with"]})
        elif not str(part.get("model")).startswith(module_id + ":"):
            raise Stop("The box already has something else called %s. Send this with --name and another name." % one["name"])
        part["model"] = "%s:%s" % (module_id, one["model"])
        part["attributes"] = {**(one["starts_with"] if one.get("as_new") else part.get("attributes") or {}), **one["attributes"]}
    return settings


def without_the_rest(settings, programs, namespace):
    """A pretend box's settings without the connectors that aren't in `programs`. Nothing else on it comes off."""
    picked_now = {one["id"] for one in programs}
    models = {"%s:%s:%s" % (namespace, i, it["component"]["model"]) for i, it in every_connector().items()
              if it["component"] and i not in picked_now}
    settings = json.loads(json.dumps(settings or {}))
    gone = [c for c in settings.get("components", []) if c.get("model") in models]
    if gone:
        settings["components"] = parts = [c for c in settings["components"] if c not in gone]
        ids = {c["model"].rpartition(":")[0] for c in gone}
        settings["modules"] = [m for m in settings.get("modules", []) if m.get("module_id") not in ids
                               or any(str(c.get("model")).startswith(m["module_id"] + ":") for c in parts)]
    return settings


async def put_on(viam, org, robot, programs, version, only=False):
    """Upload the programs, then add them all to the machine's settings in one go, or none of them.
    With `only`, the connectors on it that aren't among them come off."""
    namespace = namespace_of(org)

    def to(now):
        return joined(without_the_rest(now, programs, namespace) if only else now, programs, namespace)
    to((await main_part(viam, robot.id)).robot_config)  # anything in the way stops it here
    for one in programs:
        await not_somebody_elses(viam, org, one["id"], OURS)
    for one in programs:
        with tempfile.TemporaryDirectory() as work:
            pack(work, one, namespace)
            upload(work, namespace, one["id"], version, "program.tar.gz")
    await change(viam, robot, to)


async def change(viam, robot, to):
    """Read the machine's settings, and write what `to` makes of them unless somebody else got there first."""
    part = await main_part(viam, robot.id)  # read here, because whatever came before may have taken a while
    settings = to(part.robot_config)
    if settings == part.robot_config:
        return
    if not part.last_updated:
        raise Stop("Viam didn't say when the box's settings last changed, so they were left alone.")
    try:
        await viam.update_robot_part(part.id, part.name, settings, last_known_update=part.last_updated)
    except Exception as problem:
        raise Stop("%s\nThe box's settings are as they were. If somebody was changing them just now, run this again."
                   % refused(getattr(problem, "message", None) or problem))


def shown(settings):
    """Some settings as they can be printed, with any password left out."""
    if isinstance(settings, dict):
        return {k: "<not shown>" if re.search("password|secret|token|key", k, re.I) else shown(v) for k, v in settings.items()}
    return [shown(one) for one in settings] if isinstance(settings, list) else settings


def for_a_real_box(settings):
    """A connector's settings without the relays. One on a real boat can start a generator, so only its owner names one."""
    return {k: v for k, v in settings.items() if k != "relays"}


async def nobody_else_gets_it(viam, machines, module_ids, also):
    """Stop if a real box that isn't named in `also` would fetch a new version of any of these too, or can't be read to see."""
    followers, follows = {}, {}
    for robot in {r.id: r for _, _, r in machines if r.name != PRETEND}.values():
        try:
            modules = [m for part in await viam.get_robot_parts(robot_id=robot.id)
                       for m in (part.robot_config or {}).get("modules") or []]
            # Only an exact version stays put. Any other form counts as following, because it might.
            theirs = [i for i in module_ids if any(
                m.get("module_id") == i and not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", str(m.get("version"))) for m in modules)]
            if theirs:
                followers[robot.id], follows[robot.id] = robot.name, theirs
        except Exception as problem:
            raise Stop("%s\n%s (%s) couldn't be read, so it may follow this program too. Nothing was sent. Try again."
                       % (refused(getattr(problem, "message", None) or problem), robot.name, robot.id))
    names = list(followers.values())
    # What names each one: its name, or its id if another has the same name.
    named = {i: name if names.count(name) == 1 else i for i, name in followers.items()}
    unnamed = [i for i in followers if i not in also and named[i] not in also]
    if unnamed:
        sent = [m for m in module_ids if any(m in follows[i] for i in unnamed)]
        raise Stop("Sending %s would update %s on these real boxes too, because they follow %s: %s\n"
                   "Nothing was sent. Ask the owner. If they say yes, run it again with %s"
                   % (" and ".join(sent), *(("it", "its latest version") if len(sent) == 1 else ("them", "their latest versions")),
                      ", ".join("%s (%s)" % (followers[i], i) for i in unnamed),
                      " ".join('--also "%s"' % one for one in named.values())))


async def send(args):
    try:
        attributes = json.loads(args.attributes)
    except ValueError:
        attributes = None
    if not isinstance(attributes, dict):
        raise Stop('--attributes is the program\'s settings, such as \'{"channel": "/dev/ttyUSB0"}\'')
    one, key = program(args.folder, args.name, attributes), the_key()
    door, viam = await account()
    try:
        machines = await every_machine(viam)
        found = next((f for f in machines if f[2].id == key["machineId"]), None)
        if not found:
            raise Stop("The signed-in account can't see the box the app reads.")
        org, _, robot = found
        namespace = namespace_of(org)
        if robot.name != PRETEND:
            one["starts_with"] = for_a_real_box(one["starts_with"])
        if robot.name != PRETEND and not args.owner_said_yes:
            after = joined((await main_part(viam, robot.id)).robot_config, [one], namespace)
            writes = next(c for c in after["components"] + after.get("services", []) if c.get("name") == one["name"])
            raise Stop("%s isn't the pretend box. This puts the program %s on it, as a sensor called %s,\n"
                       "with these settings: %s\n"
                       "If they're already there, it updates them. Nothing else on the box changes.\n"
                       "Ask the owner. If they say yes, run it again with --owner-said-yes"
                       % (robot.name, one["id"], one["name"], json.dumps(shown(writes["attributes"]), ensure_ascii=False)))
        if robot.name == PRETEND:
            await nobody_else_gets_it(viam, machines, ["%s:%s" % (namespace, one["id"])], args.also)
        await put_on(viam, org, robot, [one], args.version)
    finally:
        door.close()
    print("Viam has %s, and %s fetches it by itself. The first time takes a few minutes." % (one["id"], robot.name))
    print("Now run: docker compose run --rm tools check")


# ---------------------------------------------------------------- what's plugged into a box


async def ask_plugs(robot, pretend, must):
    """What `look` wants, from the one sensor in `must`. Its words are the list of plugs, or None until it answers."""
    from viam.components.sensor import Sensor
    (name,) = must
    try:
        if any((n.type, n.subtype, n.name) == ("component", "sensor", name) for n in robot.resource_names):
            found = (await Sensor.from_robot(robot, name).get_readings(timeout=15))["plugs"]
            if all(isinstance(one["port"], str) for one in found):
                return "PASS", found, set()
    except Exception:
        pass  # it's still starting, or the box has gone
    await robot.refresh()  # tells which: a box that has gone fails here too, and `look` takes that as no answer
    return "FAIL", None, {name}


def plug_list(found):
    """The plugs as they're printed, and a warning if a port's name can't say which plug it is."""
    if not found:
        return "Nothing is plugged into the box's USB sockets that it knows as a serial adapter."

    def words(one):
        said = " ".join(str(one[k]) for k in ("maker", "product") if one.get(k))
        return "".join(c for c in said if c.isprintable()) or "it doesn't say what it is"
    lines = ["%s: %s\n    by-id name: %s" % (one["port"], words(one), one.get("by_id") or "none") for one in found]
    # Linux gives two alike with no serial number one name between them, and it goes to whichever came last.
    nameless = [one for one in found if not one.get("by_id")]
    unsure = [one["port"] for one in found if one in nameless or words(one) in map(words, nameless)
              or sum(one["by_id"] == other.get("by_id") for other in found) > 1]
    if len(unsure) > 1:
        lines.append("The names can't tell these apart: %s. Unplug one and run this again to see which is which." % ", ".join(unsure))
    return "\n".join(lines)


async def plugs(args):
    one, key = program(PLUGS), the_key()
    door, viam = await account()
    try:
        found = next((f for f in await every_machine(viam) if f[2].id == key["machineId"]), None)
        if not found:
            raise Stop("The signed-in account can't see the box the app reads.")
        org, _, robot = found
        module_id = "%s:%s" % (namespace_of(org), one["id"])
        if robot.name != PRETEND and not args.owner_said_yes:
            raise Stop("%s isn't the pretend box. This puts one small look-only program on it, called %s, reads the list of\n"
                       "USB plugs, and takes the program off again. It opens no port, and nothing else on the box changes.\n"
                       "Ask the owner. If they say yes, run it again with --owner-said-yes" % (robot.name, one["id"]))
        again = "docker compose run --rm tools plugs" + " --owner-said-yes" * (robot.name != PRETEND)
        now = (await main_part(viam, robot.id)).robot_config or {}
        parts = now.get("components", []) + now.get("services", [])
        there = next((c["name"] for c in parts if c.get("model") == "%s:%s" % (module_id, one["model"])), None)
        record = json.loads(LOOKED.read_text()) if LOOKED.is_file() else {}
        if not there:
            if (any(c.get("name") == one["name"] for c in parts)
                    or any(m.get("module_id") == module_id or m.get("name") == one["id"] for m in now.get("modules", []))):
                raise Stop("The box already has something else called %s, so nothing was changed. The owner can see it on Viam's site."
                           % one["id"])
            record[robot.id] = {"new": [k for k in ("modules", "components") if k not in now], "programs": {one["name"]: module_id}}
            keep(LOOKED, record)  # first, so the next run knows to take it off if this one is cut short

        took = False  # whether there was anything to take off

        def off(now):
            nonlocal took
            took = any(c.get("name") == one["name"] for c in (now or {}).get("components", []))
            return without(now, record[robot.id]) if took else now

        def why(problem):
            words = str(problem if isinstance(problem, Stop) else refused(getattr(problem, "message", None) or problem))
            return Stop(re.sub(r"\d+(\.\d+){3}(:\d+)?", "<address>", words))
        result = "FAIL"
        try:
            if not there:
                print("Putting %s on %s. The first time takes a few minutes." % (one["id"], robot.name), flush=True)
                await put_on(viam, org, robot, [one], args.version)
            result, listing, quiet = await look(args.wait, {there or one["name"]}, ask_plugs)
            if result == "PASS":
                print(plug_list(listing))
            elif quiet:
                print("%s answers, but the program that lists its plugs hasn't yet. Give it longer: %s --wait 600" % (robot.name, again))
            else:
                print("%s isn't answering through Viam, so there's no list. Is it switched on, and online?" % robot.name)
        except Exception as problem:
            raise why(problem)
        finally:
            if robot.id in record:
                try:
                    await change(viam, robot, off)
                    del record[robot.id]
                    keep(LOOKED, record)
                    if took:  # said each time, because a box can go to sleep after its last answer and nothing here would know
                        print("%s is out of %s's settings on Viam again. If it has gone to sleep, the program may still be on the box\n"
                              "until it's next online. This same command takes it off too: %s" % (one["id"], robot.name, again))
                except Exception as problem:
                    result = "FAIL"
                    print("%s\nSo %s may still be on %s. This same command takes it off: %s"
                          % (why(problem), one["id"], robot.name, again), file=sys.stderr)
    finally:
        door.close()
    return 0 if result == "PASS" else 1


# ---------------------------------------------------------------- moving to a real box


PRETEND_PLACE = re.compile(r"/dev/|(?:[a-z][a-z0-9+.-]*://(?:[^/?#]*@)?)?(?:127\.|localhost(?![\w.-])|\[?::1(?![\w:.]))", re.I)


def pretend_places(what):
    """Every port and address in some settings that belongs to the pretend box: /dev/ something, or the box itself."""
    if isinstance(what, str):
        return [what] if PRETEND_PLACE.match(what) else []
    inside = what.values() if isinstance(what, dict) else what if isinstance(what, list) else ()
    return [place for one in inside for place in pretend_places(one)]


def on_the_pretend_box(settings, namespace):
    """{id: program} for each sensor of the owner's own on it. A program with two sensors gives id/sensor for each."""
    found = {}
    for module in settings.get("modules", []):
        space, _, one = str(module.get("module_id")).partition(":")
        if space != namespace:
            continue
        parts = [c for c in settings.get("components", []) if str(c.get("model")).startswith("%s:%s:" % (space, one))]
        for part in parts:
            found[one if len(parts) == 1 else "%s/%s" % (one, part["name"])] = {
                "id": one, "name": part["name"], "model": part["model"].split(":")[2], "attributes": part.get("attributes") or {}}
    return found


def settled(one, wanted, port):
    """A program's settings with a real port in them, or a Stop."""
    was, unclear = one["attributes"], False
    if port == "none":
        given = {}
    elif port.startswith("{"):
        try:
            given = json.loads(port)
        except ValueError:
            raise Stop("The settings for %s aren't proper JSON." % wanted)
    else:
        keys = [k for k, v in was.items() if isinstance(v, str) and (k in ("channel", "address") or pretend_places(v))]
        unclear = bool(was) and len(keys) != 1
        key = keys[0] if len(keys) == 1 else "channel" if port.startswith("/") else "address"
        old = was.get(key, port)
        if not re.fullmatch(r"/dev/\S+" if old.startswith("/") else r"[a-z][a-z0-9+.-]*://\S+" if "://" in old
                            else r"[\w.-]+(:\d{1,5})?", port, re.I):
            raise Stop("%s is on %s on the pretend box, and %s isn't that kind of place."
                       % (wanted, place(was.get(key, "nothing")), place(port)))
        given = {} if unclear else {key: port}
    # A real USB port may have the pretend one's name, if it's given. An address on the box itself is never the real thing.
    left = pretend_places([v for k, v in was.items() if k not in given])
    left += [p for p in pretend_places(given) if not p.startswith("/dev/") and p in pretend_places(was)]
    if left or unclear:
        raise Stop("%s has more to it than one port%s.\nGive its settings as JSON in place of the port: --port '%s={...}'\n"
                   "Its settings are called: %s. Any you leave out stay as they are."
                   % (wanted, ", and would still have the pretend box's " + ", ".join(map(place, left)) if left else "",
                      wanted, ", ".join(was)))
    return {**was, **given}


def in_the_way(settings, programs, namespace, ours):
    """Stop if the box already has one of these from somebody else, or something else that reads the same port."""
    parts = settings.get("components", []) + settings.get("services", [])
    others = [c for c in parts if c.get("name") not in [one["name"] for one in programs.values()]]
    taken = {}
    for wanted, one in programs.items():
        module_id = "%s:%s" % (namespace, one["id"])
        if (one["name"] not in ours and any(c.get("name") == one["name"] for c in parts)
                or module_id not in ours.values() and any(module_id == m.get("module_id") or one["id"] == m.get("name")
                                                          for m in settings.get("modules", []))):
            raise Stop("The box already has %s, and `move` didn't put it there. To leave it as it is, add --skip %s" % (wanted, wanted))
        for port in (p for p in pretend_places(one["attributes"]) if p.startswith("/dev/")):
            reader = taken.get(port) or next((c.get("name") for c in others if re.search(
                re.escape(port) + r"(?![\w./:-])", json.dumps(c, ensure_ascii=False))), None)
            if reader:
                raise Stop("%s can't use %s, because %s on that box reads it." % (wanted, port, reader))
            taken[port] = wanted


def place(port):
    """How to say a --port. Settings aren't shown, because one could be a password."""
    if port == "none":
        return "no port"
    return "the settings you gave" if port.startswith("{") else re.sub(r"//[^/?#]*@", "//", port)


def by_id(given):
    """{ID: PORT} from each --port ID=PORT."""
    ports = {}
    for one in given:
        wanted, _, port = one.partition("=")
        known = re.fullmatch(r"[\w.-]+(/[\w.-]+)?", wanted) and "=" in one  # or it could be a stray piece of a password
        if not known or not port or wanted in ports:
            raise Stop("--port takes ID=PORT, once for each program. Look again at the one for %s."
                       % (wanted if known else "a program it doesn't name"))
        ports[wanted] = port
    return ports


def moved():
    return json.loads(MOVED.read_text()) if MOVED.is_file() else {}


async def move(args):
    ports, shelf = by_id(args.port), every_connector()
    door, viam = await account()
    try:
        org, _, robot = await called(viam, args)
        pretend = [f for f in await every_machine(viam) if f[2].name == PRETEND]
        if robot.name == PRETEND or len(pretend) != 1:
            raise Stop("This moves things from one machine called %s to a real box, and there are %d called that.\n"
                       "With no pretend box, `use` points the app at a real one." % (PRETEND, len(pretend)))
        namespace = namespace_of(pretend[0][0])
        programs = on_the_pretend_box((await main_part(viam, pretend[0][2].id)).robot_config or {}, namespace)
        wrong = sorted({*ports, *args.skip} - set(programs)) or sorted(set(ports) & set(args.skip))
        if wrong:
            raise Stop("%s: not a program on the pretend box, or both given a port and skipped. It has: %s"
                       % (", ".join(wrong), ", ".join(programs) or "none"))
        relays = [i for i, one in programs.items() if "relays" in one["attributes"] and "relays" not in ports.get(i, "")]
        programs = {i: {**one, "attributes": for_a_real_box(one["attributes"])} for i, one in programs.items() if i not in args.skip}
        if programs and org.id != pretend[0][0].id:
            raise Stop("%s is in %s, and the programs are private to %s. Point the app at it with `use`, then put each program\n"
                       "on it with `send`." % (robot.name, org.name, pretend[0][0].name))

        print("Moving to %s. It keeps every setting it has, and gains:" % robot.name)
        for wanted, one in programs.items():
            print("  %s, as a sensor called %s, on %s\n    Needs: %s" % (
                wanted, one["name"], place(ports.get(wanted, "a port you haven't given")),
                shelf[one["id"]]["buy"] if one["id"] in shelf else "whatever this program of the owner's reads."))
            if wanted in relays:
                print("    Its relays aren't carried over, because one can start a generator. Ask the owner what each relay does.")
        for one in json.loads(PICKS.read_text())["connectors"] if PICKS.is_file() else ():
            if one in shelf and not shelf[one]["component"]:
                print("  Nothing for %s, which comes in on the NMEA 2000 plug.\n    Needs: %s" % (one, shelf[one]["buy"]))
        print("Then the app reads %s." % robot.name)

        lost = [wanted for wanted in programs if wanted not in ports]
        if lost:
            raise Stop("Nothing has changed. Each of these needs its place on the real box, or --skip ID to leave it behind:\n%s\n"
                       "A USB one is best by its name in /dev/serial/by-id/ on that box. One that reads no port takes =none."
                       % "\n".join("  --port %s=PORT" % wanted for wanted in lost))
        for wanted, one in programs.items():
            one["attributes"] = one["starts_with"] = settled(one, wanted, ports[wanted])
        part = await main_part(viam, robot.id)
        record, now = moved(), part.robot_config or {}
        ours = record.setdefault(robot.id, {"new": [k for k in ("modules", "components") if k not in now], "programs": {}})
        in_the_way(now, programs, namespace, ours["programs"])
        joined(now, programs.values(), namespace)
        if not args.owner_said_yes:
            raise Stop("Nothing has changed. Ask the owner. If they say yes, run it again with --owner-said-yes")

        for wanted, one in programs.items():
            ours["programs"][one["name"]] = "%s:%s" % (namespace, one["id"])
            keep(MOVED, record)  # first, so nothing is ever on the box without being in here
            try:
                await change(viam, robot, lambda now: joined(now, [one], namespace))
            except Exception as problem:
                raise Stop("%s didn't go on. %s\nAnything before it did. The app still reads what it read before.\n"
                           "Run the same command again and it carries on."
                           % (wanted, problem if isinstance(problem, Stop) else refused(problem)))
        await point_the_app_at(viam, org, robot, part)
    finally:
        door.close()

    result, words, quiet = await look(args.wait, {one["name"] for one in programs.values()})
    print("%s: %s" % (result, words))
    if quiet is None:
        print("%s isn't answering. Viam holds the new settings, and the box takes them when it wakes." % robot.name)
    for wanted, one in programs.items():
        if one["name"] in (quiet or ()):
            print("Nothing yet from %s, on %s. Is it plugged in and switched on?" % (wanted, place(ports[wanted])))
    if result == "FAIL" or quiet:
        print("So this isn't done yet. A box can take a few minutes to fetch a program. Then run: docker compose run --rm tools check")
        return 1
    print("Every program is answering. Compare the app with the boat's own displays. Then: docker compose stop box")
    return 0


def without(settings, ours):
    """A machine's settings without the programs in `ours`, which is one box's record in MOVED or LOOKED."""
    settings = json.loads(json.dumps(settings or {}))
    parts = settings["components"] = [c for c in settings.get("components", []) if not str(c.get("model")).startswith(
        ours["programs"].get(c.get("name"), "?") + ":")]
    # One of ours that something else has come to use since stays.
    settings["modules"] = [m for m in settings.get("modules", []) if m.get("module_id") not in ours["programs"].values()
                           or any(str(c.get("model")).startswith(m["module_id"] + ":") for c in parts)]
    for group in ours["new"]:
        if not settings[group]:
            del settings[group]
    return settings or {"components": []}  # Viam takes empty settings to mean no change


async def undo_move(args):
    door, viam = await account()
    try:
        _, _, robot = await called(viam, args)
        record = moved()
        if robot.id not in record:
            raise Stop("`move` has put nothing on %s." % robot.name)
        ours = record[robot.id]
        if not args.owner_said_yes:
            now = (await main_part(viam, robot.id)).robot_config or {}
            stays = without(now, ours).get("components", [])
            raise Stop("This takes these off %s, and changes nothing else on it: %s\n"
                       "Ask the owner. If they say yes, run it again with --owner-said-yes"
                       % (robot.name, ", ".join(c["name"] for c in now.get("components", []) if c not in stays) or "nothing"))
        reading = APP_KEY.is_file() and the_key()["machineId"]
        reads = next((f[2].name for f in await every_machine(viam) if f[2].id == reading), "no box")
        await change(viam, robot, lambda now: without(now, ours))
        del record[robot.id]
        keep(MOVED, record)
    finally:
        door.close()
    print("Everything `move` put on %s is off it again. The app reads %s now.%s"
          % (robot.name, reads, "" if reads == PRETEND else
             "\nTo go back to the pretend one: docker compose run --rm tools use %s\n"
             "Then: docker compose up -d box app" % PRETEND))


# ---------------------------------------------------------------- the check


def the_key():
    if not APP_KEY.is_file():
        raise Stop("The app has no box yet. Run `setup` for a pretend one, or `use NAME` for your own.")
    return json.loads(APP_KEY.read_text())


EXPECTED = (  # what wires.py says, and how far out is still right
    ("128267", "Depth", 4.2, 0.15), ("127488", "Speed", 1800, 25), ("127250", "Heading", 90, 4),
    ("127508", "Voltage", 12.84, 0.02), ("127508", "Voltage", 12.71, 0.02),
)


SHOWN_AS = {"128267": "depth", "127250": "heading", "127508": "battery"}  # what `setup --shows` calls them

MESSAGE = re.compile(r"\d{5,6}-\d+|[0-9A-Fa-f]{4,5}-[0-9A-Fa-f]{2}$")  # how an NMEA 2000 message is named in a reply


ENGINE = "engine-nmea2000"  # the pick that puts an engine's revs on the NMEA 2000 wires


def has_wired_engine():
    """Whether this box's wires carry an engine. A box made with no picks has one, as wires.py says."""
    return not PICKS.is_file() or ENGINE in json.loads(PICKS.read_text(encoding="utf-8"))["connectors"]


def shown_here():
    """Which readings this box's instruments send: all of them, unless the owner said otherwise."""
    said = json.loads(PICKS.read_text(encoding="utf-8")).get("shows") if PICKS.is_file() else None
    return said or list(wires.SHOWS)


def judge(reply, pretend, wired_engine=True, shows=None):
    """(result, words) for one reply. Never says where she is."""
    kinds = {key.split("-")[0] for key in reply if MESSAGE.match(key)}
    if not kinds:
        return "FAIL", "The box is on Viam, but no NMEA 2000 messages came back. It may still be fetching its reader."
    if not pretend:
        return "UNCONFIRMED", "%d kinds of message came back. Compare the app with the boat's own displays." % len(kinds)
    wrong = []
    for number, field, right, room in EXPECTED:
        if number == "127488" and not wired_engine or shows is not None and SHOWN_AS.get(number, number) not in (number, *shows):
            continue
        got = [m.get(field) for key, m in reply.items() if key.startswith(number + "-") and isinstance(m, dict)]
        if not any(isinstance(v, (int, float)) and abs(v - right) <= room for v in got):
            wrong.append("%s should be about %s and was %s" % (field, right, got[0] if got else "missing"))
    tanks = sum(key.startswith("127505-") for key in reply)
    right = 3 if shows is None else len({"fuel", "water", "waste"} & set(shows))
    if tanks != right:
        wrong.append("there should be %d tanks and there were %d" % (right, tanks))
    if wrong:
        return "FAIL", "; ".join(wrong) + "."
    return "PASS", "%d messages came back through Viam, and the ones checked match the pretend wires." % len(reply)


async def ask_all(robot, pretend, must=()):
    """(result, words, quiet) for a box: what its NMEA 2000 messages say, and the name of every sensor that isn't answering.
    On a real box a sensor with nothing to say is only quiet if it's in `must`."""
    from viam.components.sensor import Sensor
    names = sorted((n.name for n in robot.resource_names if n.type == "component" and n.subtype == "sensor"),
                   key=lambda n: n != SENSOR)
    replies = await asyncio.gather(*(Sensor.from_robot(robot, name).get_readings(timeout=15) for name in names),
                                   return_exceptions=True)
    quiet, messages, others, reasons = set(), {}, [], []
    for name, reply in zip(names, replies):
        wanted = pretend or name in must
        if isinstance(reply, BaseException) or (wanted and not reply):
            quiet.add(name)
            continue
        dumb = [one for one in reply.values() if isinstance(one, dict) and one.get("trouble") and one.get("value") is None]
        if wanted and dumb:  # the program runs, and a thing it reads has never answered
            quiet.add(name)
            reasons += ["%s: %s." % (one.get("label") or "A switch", one["trouble"]) for one in dumb]
        sent = {key: value for key, value in reply.items() if MESSAGE.match(key)}
        messages = {**sent, **messages}
        if not sent:
            others.append("%s (%d)" % (name, len(reply)))
    try:  # a program that won't start leaves its sensor off the list above
        for one in (await robot.get_machine_status()).resources:
            if one.name.type == "component" and one.name.subtype == "sensor" and one.name.name not in names:
                quiet.add(one.name.name)
    except Exception:
        pass  # an older box can't say
    quiet |= {name for name in must if name not in names}
    result, words = judge(messages, pretend, not pretend or has_wired_engine(), shown_here() if pretend else None)
    if others:
        words += " Other sensors, and how many readings each sent: %s." % ", ".join(others)
    if quiet:
        words += " ".join([" Not answering: %s." % ", ".join(sorted(quiet)), *reasons])
        result = "FAIL" if pretend else result
    return result, words, quiet


async def look(wait, must=(), ask=ask_all):
    """Ask the box the app reads until it's right or the time is up: (result, words, quiet).
    Quiet starts afresh on each go, and is None if the last one got no answer."""
    # Viam's kit only makes a way in for the kinds of part it has met before it dials, so sensors come first.
    from viam.components.sensor import Sensor  # noqa: F401
    from viam.robot.client import RobotClient
    logging.disable(logging.CRITICAL)  # Viam's kit talks while it dials, and a check should print one line
    key = the_key()
    pretend = key["hostname"].startswith(PRETEND)
    clock = asyncio.get_running_loop().time
    until = clock() + wait
    while True:
        robot, quiet = None, None
        try:
            options = RobotClient.Options.with_api_key(api_key=key["credentials"]["payload"],
                                                       api_key_id=key["credentials"]["authEntity"])
            robot = await asyncio.wait_for(RobotClient.at_address(key["hostname"], options), 30)
            result, words, quiet = await asyncio.wait_for(ask(robot, pretend, must), 40)
        except Exception as problem:  # a box that is starting refuses in several ways
            said = str(problem).replace(key["credentials"]["payload"], "<key>") or type(problem).__name__
            result, words = "FAIL", "The box did not answer through Viam: " + said[:200]
        finally:
            if robot:
                try:
                    await asyncio.wait_for(robot.close(), 10)
                except Exception:
                    pass  # the answer is already in hand, or there will be another go
        if (result != "FAIL" and not quiet) or clock() > until:
            break
        await asyncio.sleep(5)
    return result, words, quiet


async def check(args):
    result, words, _ = await look(args.wait)
    if troubles_on() and the_key()["hostname"].startswith(PRETEND):
        words += " The box has trouble switched on (%s), so a FAIL may only mean that." % ", ".join(troubles_on())
    print("%s: %s" % (result, words))
    return 0 if result == "PASS" else 1


# ---------------------------------------------------------------- scanning a box


SCAN_GAP = 3  # seconds between the two reads of a scan, so a slow talker has a second chance
NAMED_KEY = re.compile(r"^(\d{5,6})-\d{1,3}(?:-(\d{1,3}))?$")
FRAME_KEY = re.compile(r"^([0-9A-Fa-f]{1,6})-([0-9A-Fa-f]{1,2})$")
FLUIDS = {0: "fuel", 1: "fresh water", 2: "grey water", 3: "livewell", 4: "oil", 5: "black water", 6: "gasoline"}
FLUID_BY_NAME = {"fuel": 0, "water": 1, "graywater": 2, "greywater": 2, "livewell": 3, "oil": 4,
                 "blackwater": 5, "fuelgasoline": 6, "gasoline": 6}
ENGINE_BY_NAME = {"singleengineordualengineport": 0, "dualenginestarboard": 1}
SWITCH_ASK = ("What does each switch work? The network only gives numbers. "
              "Leave out steering, engines, generators, windlasses, thrusters and gas.")
MISSING_PLUGS = (("engine", "engine-j1939"), ("battery", "victron-ve-direct"), ("switching", "wifi-plugs"))


def _squash(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def _scan_connectors():
    if CONNECTORS.is_dir():
        return every_connector()
    here = Path(__file__).resolve().parent / "connectors"
    return {p.parent.name: connector(p) for p in sorted(here.glob("*/connector.json"))} if here.is_dir() else {}


def findings(replies, quiet=(), connectors=None):
    """Turn one or more sensor-reply maps into [{"what", "says", "ask"}]. Never includes positions or boat names."""
    passes = [replies] if isinstance(replies, dict) else list(replies)
    gps = heading = depth = wind = temperature = False
    ais, batteries, tanks, engines, banks = set(), set(), set(), set(), {}
    unread, others = {}, {}  # unread: {(sensor, key): message number}, so two reads count one message once

    def record_pgn(pgn, sensor_name, key, payload=None, fields=None, key_inst=None):
        nonlocal gps, heading, depth, wind, temperature
        if pgn in (129025, 129026, 129029):
            gps = True
        elif pgn == 127250:
            heading = True
        elif pgn == 128267:
            depth = True
        elif pgn == 130306:
            wind = True
        elif pgn in (130312, 130316):
            temperature = True
        elif pgn in (129038, 129039, 129794, 129809):
            if payload is not None:
                mmsi = struct.unpack_from("<I", payload, 1)[0] if len(payload) >= 5 else 0
            else:
                mmsi = fields.get("userid")
            ais.add(mmsi if type(mmsi) is int and 1 <= mmsi <= 999999999 else key)
        elif pgn == 127508:
            if payload is not None:
                n = payload[0] if len(payload) >= 1 and payload[0] < 0xFD else None
            else:
                n = _inst(fields.get("instance"), key_inst)
            if n is not None:
                batteries.add(n)
        elif pgn == 127506:
            if payload is not None:
                n = payload[1] if len(payload) >= 3 and payload[1] < 0xFD and payload[2] == 0 else None
            else:
                n = _inst(fields.get("instance"), key_inst) if fields.get("dctype") in (None, "Battery", 0) else None
            if n is not None:
                batteries.add(n)
        elif pgn == 127505:
            if payload is not None:
                n = payload[0] & 0x0F if len(payload) >= 1 else 0x0F
                kind = FLUIDS.get((payload[0] >> 4) & 0x0F) if len(payload) >= 1 else None
                n = n if n < 0x0F else None
            else:
                n = _inst(fields.get("instance"), key_inst)
                raw_kind = fields.get("type")
                kind = FLUIDS.get(raw_kind) if type(raw_kind) is int else FLUIDS.get(FLUID_BY_NAME.get(_squash(raw_kind or "")))
            if n is not None and n <= 14 and kind:
                tanks.add((kind, n))
        elif pgn in (127488, 127489):
            if payload is not None:
                n = payload[0] if len(payload) >= 1 and payload[0] < 0xFD else None
            else:
                n = _inst(fields.get("instance"), key_inst, ENGINE_BY_NAME)
            if n is not None:
                engines.add(n)
        elif pgn == 127501:
            if payload is not None:
                if len(payload) >= 2 and payload[0] < 0xFD:
                    sw = banks.setdefault(payload[0], {})
                    for i in range(1, min(len(payload), 8)):
                        for slot in range(4):
                            state = (payload[i] >> (slot * 2)) & 3
                            if state in (0, 1):
                                sw[(i - 1) * 4 + slot + 1] = state == 1
            else:
                bank = _inst(fields.get("instance"), key_inst)
                if bank is not None:
                    sw = banks.setdefault(bank, {})
                    for n in range(1, 29):
                        state = fields.get("indicator%d" % n)
                        if state in ("On", "Off"):
                            sw[n] = state == "On"
        else:
            unread[sensor_name, key] = pgn

    def _inst(raw, fallback, names=None):
        if type(raw) is int and 0 <= raw <= 252:
            return raw
        if isinstance(raw, str) and names:
            found_n = names.get(_squash(raw))
            if found_n is not None:
                return found_n
        return fallback if fallback is not None and 0 <= fallback <= 252 else None

    for one_pass in passes:
        if not isinstance(one_pass, dict):
            continue
        for sensor_name, reply in one_pass.items():
            if not isinstance(reply, dict):
                continue
            for key, val in reply.items():
                named = NAMED_KEY.fullmatch(key)
                if isinstance(val, dict) and named:
                    pgn = int(named.group(1))
                    key_inst = int(named.group(2)) if named.group(2) is not None else None
                    if "pgn" in val and val["pgn"] != pgn:
                        unread[sensor_name, key] = pgn
                        continue
                    record_pgn(pgn, sensor_name, key, fields={_squash(k): v for k, v in val.items()}, key_inst=key_inst)
                    continue
                frame = FRAME_KEY.fullmatch(key)
                if isinstance(val, str) and frame:
                    key_pgn = int(frame.group(1), 16)
                    try:
                        raw = base64.b64decode(val, validate=True)
                        if len(raw) < 32:
                            raise ValueError("short")
                        pgn = struct.unpack_from("<I", raw, 0)[0]
                        plen = struct.unpack_from("<H", raw, 24)[0]
                        if pgn != key_pgn or 32 + plen > len(raw):
                            raise ValueError("mismatch")
                    except Exception:
                        unread[sensor_name, key] = key_pgn
                        continue
                    record_pgn(pgn, sensor_name, key, payload=raw[32:32 + plen])
                    continue
                if named or frame:
                    unread[sensor_name, key] = int(named.group(1)) if named else int(frame.group(1), 16)
                    continue
                if key == "coordinate" and isinstance(val, dict):
                    gps = True
                elif key == "compass_heading" and isinstance(val, (int, float)) and not isinstance(val, bool):
                    heading = True
                elif isinstance(val, dict) and ("value" in val or "unit" in val):
                    reading = re.sub(r"^(engine\.\w+\.boost)_pressure$", r"\1", key)
                    others.setdefault(sensor_name, set()).add(reading)

    found = []
    if gps:
        found.append({"what": "gps", "says": "GPS: yes", "ask": ""})
    if heading:
        found.append({"what": "heading", "says": "Heading: yes", "ask": ""})
    if depth:
        found.append({"what": "depth", "says": "Depth: yes", "ask": ""})
    if wind:
        found.append({"what": "wind", "says": "Wind: yes", "ask": ""})
    if temperature:
        found.append({"what": "temperature", "says": "Temperature: yes", "ask": ""})
    if ais:
        found.append({"what": "ais", "says": "AIS: %d %s" % (len(ais), "boat" if len(ais) == 1 else "boats"), "ask": ""})
    if batteries:
        nums = ", ".join(str(n) for n in sorted(batteries))
        ask = "" if 0 in batteries else "Which battery is the house battery? Found battery numbers: %s." % nums
        found.append({"what": "batteries", "says": "Batteries: %d (%s %s)" % (len(batteries), "number" if len(batteries) == 1 else "numbers", nums), "ask": ask})
    if tanks:
        # A tank's number only matters when there's another like it. "Fuel 0" would sound empty.
        alike = {kind: [n for k, n in sorted(tanks) if k == kind] for kind, _ in sorted(tanks)}
        each = [kind if len(ns) == 1 else "%s (%d, numbers %s)" % (kind, len(ns), ", ".join(map(str, ns))) for kind, ns in alike.items()]
        found.append({"what": "tanks", "says": "Tanks: %s" % ", ".join(each), "ask": ""})
    if engines:
        found.append({"what": "engines", "says": "Engine: 1" if len(engines) == 1 else "Engines: %d" % len(engines), "ask": ""})
    for bank in sorted(banks):
        sw = banks[bank]
        if not sw:
            continue
        on = sorted(n for n, is_on in sw.items() if is_on)
        on_words = ("none are on" if not on else "1 is on (%d)" % on[0] if len(on) == 1
                    else "%d are on (%s)" % (len(on), ", ".join(map(str, on))))
        says = "Switch bank %d: %d %s, %s." % (bank, len(sw), "switch" if len(sw) == 1 else "switches", on_words)
        ask = ("Bank %d: " % bank if len(banks) > 1 else "") + SWITCH_ASK
        found.append({"what": "switch-bank-%d" % bank, "says": says, "ask": ask})
    for name in sorted(others):
        found.append({"what": "sensor:%s" % name, "says": "%s: %s" % (name, ", ".join(sorted(others[name]))), "ask": ""})
    if unread:
        nums = ", ".join(str(p) for p in sorted(set(unread.values())))
        found.append({"what": "unread", "says": "Messages the app doesn't read: %d (%s)" % (len(unread), nums), "ask": ""})
    if not found:
        return []
    for name in sorted(set(quiet)):
        found.append({"what": "quiet-sensor", "says": "%s: not answering" % name, "ask": ""})

    other_readings = {r for rs in others.values() for r in rs}
    has = {
        "engine": bool(engines) or any(r.startswith("engine.") for r in other_readings),
        "battery": bool(batteries) or any(r.startswith("battery.") for r in other_readings),
        "switching": any(banks.values()) or any(r.startswith("switch.") for r in other_readings),
    }
    shelf = _scan_connectors() if connectors is None else connectors
    for kind, cid in MISSING_PLUGS:
        if not has[kind] and cid in shelf:
            found.append({"what": "missing-" + kind, "says": "", "ask": shelf[cid]["ask"]})
    return found


def format_scan(found):
    lines = ["Found aboard:"] + ["  " + one["says"] for one in found if one.get("says")]
    asks = [one["ask"] for one in found if one.get("ask")]
    if asks:
        lines += ["", "Ask the owner:"] + ["  " + one for one in asks]
    lines += ["", "Switch on what you'd normally have on, then run this again."]
    return "\n".join(lines)


async def ask_scan(robot, pretend, must=()):
    """Read every sensor twice, a few seconds apart, and return both passes plus any sensors that did not answer."""
    from viam.components.sensor import Sensor

    async def once():
        names = sorted((n.name for n in robot.resource_names if n.type == "component" and n.subtype == "sensor"),
                       key=lambda n: n != SENSOR)
        replies = await asyncio.gather(*(Sensor.from_robot(robot, name).get_readings(timeout=15) for name in names),
                                       return_exceptions=True)
        got, bad = {}, set()
        for name, reply in zip(names, replies):
            if isinstance(reply, BaseException) or not isinstance(reply, dict):
                bad.add(name)
            else:
                got[name] = reply
        try:
            for one in (await robot.get_machine_status()).resources:
                if one.name.type == "component" and one.name.subtype == "sensor" and one.name.name not in names:
                    bad.add(one.name.name)
        except Exception:
            pass
        return got, bad

    first, bad1 = await once()
    if SCAN_GAP > 0:
        await asyncio.sleep(SCAN_GAP)
    second, bad2 = await once()
    quiet = (bad1 | bad2) - {name for p in (first, second) for name, r in p.items() if r}
    heard = any(r for p in (first, second) for r in p.values())
    return ("OK" if heard else "FAIL"), ([first, second], quiet), quiet


async def scan(args):
    try:
        key = the_key()
    except Stop as why:
        print(why, file=sys.stderr)
        return 1
    _, data, quiet = await look(args.wait, ask=ask_scan)
    if quiet is None:
        words = str(data)
        for secret in secrets():
            words = words.replace(secret, "<key>")
        words = words.replace(key["hostname"], "<box>")
        words = re.sub(r"\d+(\.\d+){3}(:\d+)?", "<address>", words)
        print(words, file=sys.stderr)
        return 1
    passes, missing = data
    found = findings(passes, quiet=missing)
    if not found:
        print("The box answers, but nothing on the boat's network has said anything yet. Is the network switched on?")
        if missing:
            print("Not answering: %s." % ", ".join(sorted(missing)))
        return 1
    print(json.dumps(found, indent=2, ensure_ascii=False) if args.json else format_scan(found))
    return 0


# ---------------------------------------------------------------- the app


def own_switch_names(read_key=the_key):
    """{"switch.1.1": name, ...} from the picks file, or {} when there are none or the box isn't the pretend one."""
    try:
        if not str(read_key().get("hostname", "")).startswith("pretend-"):
            return {}
        data = json.loads(PICKS.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not data.get("switches"):
            return {}
        if "connectors" in data and wires.SWITCHING not in data["connectors"]:
            return {}
        return {"switch.1.%d" % n: name for n, name in enumerate(wires.check_switches(data["switches"]), 1)}
    except Exception:
        return {}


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
            if self.path.split("?")[0] == "/switch-names.json":
                body = json.dumps(own_switch_names(read_key), ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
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
        "description": APP + " It shows a boat's readings, and switches things aboard only if her owner turns that on.",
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
        if org:
            await not_somebody_elses(viam, org, "njordlink-app", APP)
    finally:
        door.close()
    if not org:
        raise Stop("None of the owner's organisations has the namespace %s. The owner sets it once, on Viam's site,\n"
                   "under their organisation's settings." % args.namespace)

    with tempfile.TemporaryDirectory() as work:
        bundle(work, args.namespace, org.id, args.version)
        upload(work, args.namespace, "njordlink-app", args.version, "app.tar.gz")
    print("Viam has it. In a few minutes open https://njordlink_%s.viamapplications.com on any phone." % args.namespace)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    todo = ap.add_subparsers(dest="what", required=True)
    now = datetime.datetime.now(datetime.timezone.utc)  # each upload needs a higher number, with no leading noughts
    version = "0.%s.%d" % (now.strftime("%Y%m%d"), now.hour * 3600 + now.minute * 60 + now.second)
    ap.set_defaults(version=version)
    todo.add_parser("login")
    todo.add_parser("signin").add_argument("--hold", action="store_true", help="wait for the owner's yes (compose.yaml does this)")
    todo.add_parser("connectors").add_argument("--json", action="store_true", help="everything, for an agent to read")
    todo.add_parser("trouble").add_argument("ids", nargs="?", metavar="ID,ID", help="which to turn on, or none")
    for name in ("setup", "machines", "use", "forget", "move", "undo-move"):
        one = todo.add_parser(name)
        one.add_argument("--org", help="organisation, by name or id")
        if name == "setup":
            one.add_argument("--location", help="location, by name or id")
            one.add_argument("--with", dest="with_", metavar="ID,ID", help="the connectors to pretend. `connectors` lists them")
            one.add_argument("--shows", metavar="NAME,NAME",
                             help="which readings the boat has: %s. Without it, all of them" % ", ".join(wires.SHOWS))
            one.add_argument("--switches", metavar="NAME,NAME", help="what the pretend boat's switches work, when n2k-switching is picked")
            one.add_argument("--also", action="append", default=[], metavar="NAME",
                             help="a real box, by name or id, that the owner says may get the connectors' programs too")
        if name in ("use", "move", "undo-move"):
            one.add_argument("name", help="the machine's name or id")
        if name in ("move", "undo-move"):
            one.add_argument("--owner-said-yes", action="store_true")
        if name == "move":
            one.add_argument("--port", action="append", default=[], metavar="ID=PORT",
                             help="a program's port or address on the real box, or its settings as JSON")
            one.add_argument("--skip", action="append", default=[], metavar="ID", help="leave this program behind")
            one.add_argument("--wait", type=int, default=120, help="seconds to keep trying for an answer at the end")
    todo.add_parser("check").add_argument("--wait", type=int, default=120, help="seconds to keep trying while a box starts")
    sc = todo.add_parser("scan")
    sc.add_argument("--wait", type=int, default=120, help="seconds to keep trying while a box starts")
    sc.add_argument("--json", action="store_true", help="everything, for an agent to read")
    usb = todo.add_parser("plugs")
    usb.add_argument("--owner-said-yes", action="store_true")
    usb.add_argument("--wait", type=int, default=300, help="seconds to keep trying while the box fetches the program")
    todo.add_parser("serve").add_argument("--port", type=int, default=8012)
    out = todo.add_parser("send")
    out.add_argument("folder", help="mine/NAME or connectors/NAME")
    out.add_argument("--name", help="what its sensor is called on the box. Two names give two sensors from one program")
    out.add_argument("--attributes", default="{}", help="the program's settings, as JSON")
    out.add_argument("--owner-said-yes", action="store_true")
    out.add_argument("--also", action="append", default=[], metavar="NAME",
                     help="a real box, by name or id, that the owner says may get it too when it's sent to the pretend box")
    pub = todo.add_parser("publish")
    pub.add_argument("--namespace", required=True)
    pub.add_argument("--version", default=version)
    pub.add_argument("--owner-said-yes", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.what == "login":
            return subprocess.run(["viam", "login", "--no-browser"]).returncode
        if args.what in ("serve", "signin"):
            return globals()[args.what](args)
        if args.what in ("connectors", "trouble"):
            return globals()[args.what](args) or 0
        return asyncio.run(globals()[args.what.replace("-", "_")](args)) or 0
    except Stop as why:
        print(why, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
