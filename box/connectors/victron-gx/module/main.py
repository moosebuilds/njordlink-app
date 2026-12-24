"""Reads a Victron GX, such as a Cerbo GX, over the boat's own network, and switches the relays its owner names, for Viam.

It speaks Modbus TCP, which the owner turns on once at the GX. That same door can change a charger or an inverter, so
a relay named below is the only thing here that can be written. Settings, in Viam:

    address   where the GX is on the boat's network, such as "10.0.0.50" or "venus.local". It's on port 502 unless you
              add another, as in "10.0.0.50:1502"
    relays    which of the GX's two relays may be switched from the app, and what each one does, such as
              [{"relay": 1, "label": "Cabin lights"}]. A relay can start a generator, so ask the owner what each does.
              Name only one that is set to Manual at the GX and is safe to press. Leave it out, and none is shown or switched
"""
import asyncio
import ipaddress
import json
import re
import socket
import struct
import threading
import time
from pathlib import Path

from viam.components.sensor import Sensor
from viam.module.module import Module
from viam.resource.easy_resource import EasyResource
from viam.utils import struct_to_dict

EVERY = 2     # seconds between readings
RETRY = 3     # seconds between tries at a GX that isn't there
PATIENCE = 3  # seconds to wait for one answer
UNIT = 100    # the GX itself, not one of the devices joined to it
RELAYS = {1: 806, 2: 807}
SWITCHES = {"relay_%d" % relay: relay for relay in RELAYS}
# The first register, how many to ask for from there, and what figures() makes of them. The numbers are in Victron's
# published list. A GX refuses the whole question if one register in it doesn't exist. Each named relay is asked for too.
ASKS = {826: (1, {"shore.connected": "on/off"}),
        840: (6, {"battery.house.voltage": "V", "battery.house.current": "A", "battery.house.power": "W",
                  "battery.house.charge": "%"}),
        850: (1, {"solar.power": "W"})}


def model_name():
    """The owner's part of the name is in meta.json, which is put beside this file when it's sent to a box."""
    meta = Path(__file__).with_name("meta.json")
    return (json.loads(meta.read_text())["module_id"] if meta.is_file() else "njordlink:victron") + ":gx"


def figures(first, got):
    """The value of each figure that starts at `first`, in the order it's asked for. None is one the GX doesn't know.

    A GX has no special number for "not available": its own program sends 0. So a 0 that can't be told from that is
    left out. The highest number each kind of register holds is never a real figure either.
    """
    if first in RELAYS.values():
        return [{0: False, 1: True}.get(got[0])]
    if first == 826:  # On a generator it can't be told whether the shore lead is in. A boat's "grid" is its shore lead.
        return [{1: True, 3: True, 240: False}.get(got[0])]
    if first == 850:  # 0 is right at night, and right with no panels
        return [got[0] if got[0] != 65535 else None]
    volts, amps, watts, charge, _, used = got
    if volts in (0, 65535):  # no battery that the GX knows of
        return [None] * 4
    if charge > 100 or (charge == 0 and used in (0, 65535)):  # a flat battery has amp hours gone from it
        charge = None
    amps, watts = (n - 65536 if n > 32767 else n for n in (amps, watts))
    if amps == watts == 0 and charge is None:  # nothing aboard measures them
        amps = watts = None
    return [volts / 10, None if amps in (None, 32767) else amps / 10, None if watts == 32767 else watts, charge]


class Gx(threading.Thread):
    """Asks one GX for its figures, and keeps the last of each with the time it came."""

    def __init__(self, host, port, relays, log):
        super().__init__(daemon=True)
        self.host, self.port, self.relays, self.log = host, port, relays, log
        self.asks = {**{RELAYS[relay]: (1, {"switch.relay_%d" % relay: "on/off"}) for relay in relays}, **ASKS}
        self.trouble, self.tried = "still looking for the Victron GX", time.time()
        self.latest, self.working, self.link, self.count = {}, None, None, 0
        self.turn, self.stopping, self.wake = threading.Lock(), threading.Event(), threading.Event()

    def _bytes(self, wanted):
        got = b""
        while len(got) < wanted:
            more = self.link.recv(wanted - len(got))
            if not more:
                raise ConnectionError("it closed the link")
            got += more
        return got

    def _ask(self, function, register, value):
        """Everything sent to the GX goes through here. Function 3 reads, 6 writes. Gives back the body of the answer."""
        if function != 3 and not (function == 6 and register in [RELAYS[relay] for relay in self.relays] and value in (0, 1)):
            raise ValueError("This only reads, and switches the relays its settings name.")
        with self.turn:
            if self.link is None:
                raise ConnectionError("there's no link to it")
            try:
                self.count = self.count % 65535 + 1
                self.link.sendall(struct.pack(">HHHBBHH", self.count, 0, 6, UNIT, function, register, value))
                number, protocol, length, unit = struct.unpack(">HHHB", self._bytes(7))
                if (number, protocol, unit) != (self.count, 0, UNIT) or not 2 <= length <= 254:
                    raise ConnectionError("its answer made no sense")
                return self._bytes(length - 1)
            except OSError:  # a late answer would be taken for the next one, so start again with a new link
                self.link.close()
                self.link = None
                raise

    def read(self, first, count):
        """`count` registers from `first`, or None if the GX gave an error or a short answer."""
        body = self._ask(3, first, count)
        whole = body[:2] == bytes([3, 2 * count]) and len(body) == 2 + 2 * count
        return struct.unpack(">%dH" % count, body[2:]) if whole else None

    def press(self, relay, on):
        """Asks for relay 1 or 2 to go on or off, once. Only the next reading says whether it did."""
        if type(relay) is not int or relay not in RELAYS or type(on) is not bool:
            raise ValueError("A GX has relay 1 and relay 2, and each can be on or off.")
        if relay not in self.relays:
            raise ValueError("Relay %d isn't named in this program's settings, so it can't be switched from here." % relay)
        try:
            body = self._ask(6, RELAYS[relay], int(on))
        except OSError as why:
            raise ConnectionError("The Victron GX isn't answering, so relay %d may not have switched. It won't be asked "
                                  "again by itself. (%s)" % (relay, why)) from why
        if body != struct.pack(">BHH", 6, RELAYS[relay], on):
            raise RuntimeError("The Victron GX refused to switch relay %d. At the GX, check it has that relay, that the "
                               "relay is set to Manual, and that Modbus TCP is allowed to write." % relay)
        self.wake.set()

    def take(self, first, got):
        latest, now, names = dict(self.latest), time.time(), self.asks[first][1]
        self.tried = now
        # None is an error in place of an answer, or a short one.
        for (name, unit), value in zip(names.items(), [None] * len(names) if got is None else figures(first, got)):
            latest.pop(name, None)
            if value is not None:
                latest[name] = {"value": value, "unit": unit, "at": now}
        for relay, label in self.relays.items():
            if "switch.relay_%d" % relay in latest:
                latest["switch.relay_%d" % relay]["label"] = label
        self.latest, self.trouble = latest, "the Victron GX didn't say whether this relay is on. Check it has one"

    def readings(self):
        """The last of each figure. A named relay the GX has said nothing about has no value, and says why."""
        latest = self.latest
        unread = {"switch.relay_%d" % relay: {"value": None, "unit": "on/off", "at": self.tried, "label": label, "trouble": self.trouble}
                  for relay, label in self.relays.items() if "switch.relay_%d" % relay not in latest}
        return {**unread, **latest}

    def run(self):
        while not self.stopping.is_set():
            try:
                self.link = socket.create_connection((on_board(self.host), self.port), PATIENCE)
                while not self.stopping.is_set():
                    for first, (count, _) in self.asks.items():
                        self.take(first, self.read(first, count))
                    if not self.working:
                        self.working = True
                        self.log.info("The Victron GX is answering, with %d figures." % len(self.latest))
                    self.wake.wait(EVERY)
                    self.wake.clear()
            except (OSError, ValueError) as why:
                self.tried = time.time()
                self.trouble = "the Victron GX can't be reached. Check it's on, and that Modbus TCP is turned on in its settings"
                if self.working is not False:  # say it once, not every 3 seconds
                    self.working = False
                    self.log.warning("The Victron GX isn't answering. Still trying. Check it's on, and that Modbus TCP "
                                     "is turned on in its settings. (%s)" % why)
                self.stopping.wait(RETRY)
        with self.turn:
            if self.link:
                self.link.close()
                self.link = None


def on_board(host):
    """The number `host` stands for, if that's on the boat's own network. A name is looked up each time it's used."""
    number = socket.gethostbyname(host) if host.endswith(".local") else host
    try:
        a, b = ipaddress.IPv4Address(number).packed[:2]
    except ValueError:
        a = b = 0
    if not (a in (10, 127) or (a == 172 and 16 <= b <= 31) or (a, b) == (192, 168)):
        raise ValueError('"address" has to be on the boat\'s own network: a number that starts with 10, 172.16 to 172.31, '
                         'or 192.168, or a name ending in .local.')
    return number


def settings(config):
    """(host, port, {relay: label}) from the settings in Viam, or words that say what to change."""
    given = struct_to_dict(config.attributes)
    address, named, relays = given.get("address"), given.get("relays", []), {}
    parts = re.fullmatch(r"([0-9.]+|[a-z0-9.-]+\.local)(?::([0-9]{1,5}))?", address.lower() if isinstance(address, str) else "")
    if not parts or not 0 < int(parts[2] or 502) < 65536:
        raise ValueError('Set "address" to where the Victron GX is on the boat\'s network, such as "10.0.0.50".')
    try:
        on_board(parts[1])
    except OSError:  # a name nobody answers to yet. The GX may be off, and it's looked up again at each try
        pass
    for one in named if isinstance(named, list) else [None]:
        relay, label = (one.get("relay"), one.get("label")) if isinstance(one, dict) and set(one) == {"relay", "label"} else (0, "")
        good = type(relay) in (int, float) and relay in RELAYS and int(relay) not in relays and isinstance(label, str) and label.strip()
        if not good:
            raise ValueError('"relays" has to be a list with an entry for each relay that may be switched, relay 1 or 2, and what '
                             'the owner calls it, such as [{"relay": 1, "label": "Cabin lights"}]. Leave it out for none.')
        relays[int(relay)] = label.strip()
    return parts[1], int(parts[2] or 502), relays


class VictronGx(Sensor, EasyResource):
    MODEL = model_name()

    @classmethod
    def validate_config(cls, config):
        settings(config)
        return [], []

    @classmethod
    def new(cls, config, dependencies):
        self = super().new(config, dependencies)
        self.gx = Gx(*settings(config), self.logger)
        self.gx.start()
        return self

    async def get_readings(self, **_):
        return self.gx.readings()

    async def do_command(self, command, **_):
        name, on = command.get("switch"), command.get("on")
        if set(command) != {"switch", "on"} or not isinstance(name, str) or name not in SWITCHES or type(on) is not bool:
            raise ValueError('This takes {"switch": "relay_1", "on": true}, for relay_1 or relay_2, and nothing else.')
        await asyncio.to_thread(self.gx.press, SWITCHES[name], on)
        return {"asked": True}

    async def close(self):
        self.gx.stopping.set()
        self.gx.wake.set()
        await asyncio.to_thread(self.gx.join, 5)


if __name__ == "__main__":
    asyncio.run(Module.run_from_registry())
