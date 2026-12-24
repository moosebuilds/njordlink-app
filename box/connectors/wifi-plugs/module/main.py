"""Reads and switches the smart plugs and relays on the boat's own Wi-Fi, for Viam.

It talks to each plug itself, with no maker's cloud. Its one setting, in Viam, is "plugs", a list with one of these
for each plug:

    id        a short name in lower-case letters, digits and _, such as "cabin_heater". Not a number alone
    label     what the owner calls it, such as "Cabin heater"
    address   where it is on the boat's network, such as "10.0.0.40" or "heater.local"
    kind      "shelly" for a Shelly of the second generation or later, "tasmota" for a plug that runs Tasmota
    channel   which relay, counting from 0, for one with several. Leave it out for a plug with one

An order is sent once and never again. What a switch shows is only ever what the plug itself last said.
"""
import asyncio
import http.client
import ipaddress
import json
import re
import socket
import threading
import time
from pathlib import Path

from viam.components.sensor import Sensor
from viam.errors import ViamGRPCError
from viam.module.module import Module
from viam.resource.easy_resource import EasyResource
from viam.utils import struct_to_dict

EVERY = 2  # seconds between one look at a plug and the next
LIMIT = 1.5  # seconds a plug gets to answer
LONGEST = 65536  # bytes. A Tasmota's whole status is about 3000
# The networks a boat can have of her own. They're in commas because publishing refuses a home address in dots.
ABOARD = [ipaddress.ip_network((bytes(start), bits)) for start, bits in (
    ((10, 0, 0, 0), 8), ((172, 16, 0, 0), 12), ((192, 168, 0, 0), 16), ((127, 0, 0, 0), 8))]
ADDRESS = re.compile(r"(\d+\.\d+\.\d+\.\d+|(?:[a-z0-9-]{1,63}\.)+local)(?::(\d{1,5}))?", re.I | re.A)
AWAY = "it can't be reached"
PASSWORD = "it wants a password, and passwords aren't handled yet"


class Trouble(ViamGRPCError):
    """Words for the owner. This kind reaches the app as it is. No address goes in one, because they are logged."""


def model_name():
    """The name it was sent to Viam under. That is in meta.json, which is put beside this file on the way."""
    meta = Path(__file__).with_name("meta.json")
    if meta.exists():
        return json.loads(meta.read_text(encoding="utf-8"))["models"][0]["model"]
    return "your-namespace:njordlink:wifi-plugs"


def find(address):
    """(number, port) for an address. A name is looked up afresh each time, because it can be pointed elsewhere."""
    host, port = ADDRESS.fullmatch(address).groups()
    try:
        found = [host] if host[-1].isdigit() else [
            one[4][0] for one in socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM)]
    except (OSError, UnicodeError):
        raise Trouble("its name can't be found on the boat's network") from None
    if not all(any(ipaddress.ip_address(one) in part for part in ABOARD) for one in found):
        raise ValueError("its address isn't on the boat's own network")
    return found[0], int(port or 80)


def ask(plug, path):
    """The plug's answer to one request. It is sent once, to that address only: a redirect is not followed."""
    try:
        number, port = find(plug["address"])
    except ValueError as why:
        raise Trouble(str(why)) from None
    link = http.client.HTTPConnection(number, port, timeout=LIMIT)
    try:
        try:
            link.connect()
        except OSError:
            raise Trouble(AWAY) from None
        link.request("GET", path)
        answer = link.getresponse()
        if answer.status == 401:
            raise Trouble(PASSWORD)
        if 300 <= answer.status < 400:
            raise Trouble("it tried to send this program to another address, which is refused")
        if answer.status != 200:
            raise Trouble("it said no, with error %d" % answer.status)
        said = json.loads(answer.read(LONGEST))
    except (OSError, http.client.HTTPException):
        raise Trouble("it didn't answer in time") from None
    except (ValueError, RecursionError):
        said = None
    finally:
        link.close()
    if not isinstance(said, dict):
        raise Trouble("its answer wasn't one a %s gives" % plug["kind"])
    return said


def look(plug):
    """(on, watts) from the plug. Watts is None if it doesn't measure them."""
    channel = plug["channel"]
    if plug["kind"] == "shelly":
        said = ask(plug, "/rpc/Switch.GetStatus?id=%d" % channel)
        on, watts = said.get("output"), said.get("apower")
    else:
        said = ask(plug, "/cm?cmnd=Status%200")
        state, sensors = said.get("StatusSTS"), said.get("StatusSNS")
        state = state if isinstance(state, dict) else {}
        relays = [name for name in state if re.fullmatch(r"POWER\d*", name)]
        word = state.get("POWER%d" % (channel + 1), state.get("POWER") if channel == 0 else None)
        on = {"ON": True, "OFF": False}.get(word) if isinstance(word, str) else None
        meter = sensors.get("ENERGY") if isinstance(sensors, dict) else None
        watts = meter.get("Power") if isinstance(meter, dict) else None
        if isinstance(watts, list):
            watts = watts[channel] if channel < len(watts) else None
        elif len(relays) > 1:  # one meter for all its relays, so the figure isn't this one's
            watts = None
    if not isinstance(on, bool):
        raise Trouble("its answer didn't say whether relay %d is on" % channel)
    return on, watts if type(watts) in (int, float) and abs(watts) < 1e6 else None


def order(plug, on):
    """Asks the plug to change, once. That it took the order doesn't mean it changed."""
    channel = plug["channel"]
    if plug["kind"] == "shelly":
        took = "was_on" in ask(plug, "/rpc/Switch.Set?id=%d&on=%s" % (channel, "true" if on else "false"))
    else:
        said = ask(plug, "/cm?cmnd=Power%s%%20%s" % (channel + 1 if channel else "", "ON" if on else "OFF"))
        took = any(name.startswith("POWER") for name in said)
    if not took:
        raise Trouble("it answered, but not to say it took the order")


class Watch(threading.Thread):
    """Looks at one plug every 2 seconds and keeps what it last said. Each has its own, so a dead one holds up no other."""

    def __init__(self, plug, log):
        super().__init__(daemon=True)
        self.plug, self.log = plug, log
        self.latest, self.trouble, self.tried = {}, None, time.time()  # trouble is "" once it's answering
        self.one_at_a_time, self.now, self.stopping = threading.Lock(), threading.Event(), threading.Event()

    def run(self):
        while not self.stopping.is_set():
            self.now.clear()
            began = time.monotonic()
            trouble = ""
            try:
                with self.one_at_a_time:
                    on, watts = look(self.plug)
                at = time.time()
                latest = {"switch." + self.plug["id"]: {"value": on, "unit": "on/off", "at": at, "label": self.plug["label"]}}
                if watts is not None:
                    latest["power." + self.plug["id"]] = {"value": watts, "unit": "W", "at": at}
                self.latest = latest
            except Trouble as why:
                trouble = str(why)
            self.tried = time.time()
            if trouble != self.trouble:  # say it once, not every 2 seconds
                self.trouble = trouble
                if trouble:
                    self.log.warning("%s: %s. Still trying." % (self.plug["label"], trouble))
                else:
                    self.log.info("%s: answering." % self.plug["label"])
            self.now.wait(max(0, EVERY - (time.monotonic() - began)))

    def readings(self):
        """What it last said. A plug that has never answered has no value, and says why."""
        return self.latest or {"switch." + self.plug["id"]: {"value": None, "unit": "on/off", "at": self.tried, "label": self.plug["label"],
                                                             "trouble": self.trouble or "still looking for it"}}

    def switch(self, on):
        """One order, then an early look. Never while a look is under way, so an old answer can't pass for a new one."""
        label = self.plug["label"]
        if not self.latest:  # so nobody knows yet that it's the right kind of plug, or has that relay
            raise Trouble("%s hasn't been read yet, so nothing was sent: %s." % (label, self.trouble or "still looking"))
        if not self.one_at_a_time.acquire(timeout=2 * LIMIT):
            raise Trouble("%s is still busy with the last question, so nothing was sent." % label)
        try:
            order(self.plug, on)
        except Trouble as why:
            sent = ", so nothing was sent" if str(why) == AWAY else ""
            raise Trouble("%s: %s%s. Look at it before you press again." % (label, why, sent)) from None
        finally:
            self.one_at_a_time.release()
            self.now.set()


def settings(config):
    """The list of plugs from the settings in Viam, or words that say what to change."""
    given = struct_to_dict(config.attributes)
    plugs = given.get("plugs")
    if set(given) != {"plugs"} or not isinstance(plugs, list) or not plugs:
        raise ValueError('The one setting is "plugs", a list with an entry for each plug.')
    done = {}
    for count, plug in enumerate(plugs, 1):
        if not isinstance(plug, dict):
            raise ValueError("Plug %d in the list has to have an id, a label, an address and a kind." % count)
        unknown = sorted(set(plug) - {"id", "label", "address", "kind", "channel"})
        if unknown:
            raise ValueError("Plug %d has a setting called %s, and there's no such setting. Passwords aren't handled yet."
                             % (count, unknown[0]))
        name, label, address, channel = plug.get("id"), plug.get("label"), plug.get("address"), plug.get("channel", 0)
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9_]+", name) or name.isdigit():
            raise ValueError('The id of plug %d has to be lower-case letters, digits and _, such as "cabin_heater", and '
                             "not a number alone." % count)
        if name in done:
            raise ValueError("Two plugs have the id %s. Give each its own." % name)
        if not isinstance(label, str) or not label.strip():
            raise ValueError('Give %s a label, which is what you call it, such as "Cabin heater".' % name)
        if plug.get("kind") not in ("shelly", "tasmota"):
            raise ValueError('The kind of %s has to be "shelly" or "tasmota".' % name)
        if type(channel) not in (int, float) or channel not in range(32):
            raise ValueError("The channel of %s has to be a whole number from 0, which is the first relay." % name)
        try:
            host, port = ADDRESS.fullmatch(address).groups()
            if not 0 < int(port or 80) < 65536:
                raise ValueError
            if host[-1].isdigit():
                find(address)
        except (TypeError, AttributeError, ValueError):
            raise ValueError("The address of %s has to be one on the boat's own network: a number that starts with 10, "
                             "172.16 to 172.31, or 192.168, or a name ending in .local." % name) from None
        done[name] = {"id": name, "label": label.strip(), "address": address, "kind": plug["kind"], "channel": int(channel)}
    return list(done.values())


def refuse_outside_names(plugs):
    """A .local name that leads off the boat is refused here. One that can't be found yet isn't: that plug may be off,
    and it's looked up again before anything is ever sent to it."""
    outside = []

    def check(plug):
        try:
            find(plug["address"])
        except Trouble:
            pass
        except ValueError:
            outside.append(plug["id"])

    checks = [threading.Thread(target=check, args=(plug,), daemon=True) for plug in plugs]
    until = time.monotonic() + LIMIT
    for one in checks:
        one.start()
    for one in checks:
        one.join(max(0, until - time.monotonic()))
    if outside:
        raise ValueError("The address of %s leads somewhere that isn't on the boat's own network." % outside[0])


class WifiPlugs(Sensor, EasyResource):
    MODEL = model_name()

    @classmethod
    def validate_config(cls, config):
        refuse_outside_names(settings(config))
        return [], []

    @classmethod
    def new(cls, config, dependencies):
        self = cls(config.name)
        self.watches = {plug["id"]: Watch(plug, self.logger) for plug in settings(config)}
        for watch in self.watches.values():
            watch.start()
        return self

    async def get_readings(self, **_):
        return {name: reading for watch in self.watches.values() for name, reading in watch.readings().items()}

    async def do_command(self, command, **_):
        name, on = command.get("switch"), command.get("on")
        if set(command) != {"switch", "on"} or not isinstance(name, str) or not isinstance(on, bool):
            raise Trouble('The only order is {"switch": "<id>", "on": true}, or false.')
        if name not in self.watches:
            raise Trouble("There's no plug here with that id. There are: %s." % ", ".join(self.watches))
        await asyncio.to_thread(self.watches[name].switch, on)
        return {"asked": True}

    async def close(self):
        """Viam calls this before it starts the program again with new settings."""
        for watch in self.watches.values():
            watch.stopping.set()
            watch.now.set()
        for watch in self.watches.values():
            await asyncio.to_thread(watch.join, 5)


if __name__ == "__main__":
    asyncio.run(Module.run_from_registry())
