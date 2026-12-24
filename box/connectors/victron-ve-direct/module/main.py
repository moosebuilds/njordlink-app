"""Reads a Victron battery monitor or solar charger through its VE.Direct to USB cable, for Viam.

It only listens. Something sent down this cable can change a charger's settings, so nothing here sends.
The device says which kind it is by what it sends. Settings, in Viam:

    channel   the port the cable is on, such as "/dev/ttyUSB0"
    battery   "house" if this is a solar charger and nothing else measures the house battery's volts. Leave it out
              otherwise, because two readings of one battery disagree
"""
import asyncio
import json
import re
import termios
import threading
import time
from pathlib import Path

import serial
from viam.components.sensor import Sensor
from viam.module.module import Module
from viam.resource.easy_resource import EasyResource
from viam.utils import struct_to_dict

RETRY = 3  # seconds between tries at a port that isn't there
QUIET = 10  # seconds an open port may give nothing readable before the log says so
END = b"\r\nChecksum\t"
LONGEST = 2000  # bytes. The longest real block is about half this
HOUSE_VOLTS = ("V", "battery.house.voltage", "V", 1000)
# Victron's label, the app's name, the app's unit, and what to divide by
BATTERY_MONITOR = (HOUSE_VOLTS, ("I", "battery.house.current", "A", 1000), ("SOC", "battery.house.charge", "%", 10),
                   ("VS", "battery.start.voltage", "V", 1000))
SOLAR_CHARGER = (("PPV", "solar.power", "W", 1), ("H20", "solar.today", "kWh", 100))


def model_name():
    """The owner's part of the name is in meta.json, which is put beside this file when it's sent to a box."""
    meta = Path(__file__).with_name("meta.json")
    return (json.loads(meta.read_text())["module_id"] if meta.is_file() else "njordlink:victron") + ":ve-direct"


def short(channel):
    """The port as a log may show it: the last part of its path, cut before any serial number."""
    name = channel.rsplit("/", 1)[-1]
    return name.rsplit("_", 1)[0] if name.startswith("usb-") else name


class Blocks:
    """Turns bytes from the cable into whole blocks, {label: value}. A broken block comes out as None."""

    def __init__(self):
        self.held, self.in_hex, self.from_the_start = bytearray(), False, False

    def feed(self, data):
        for byte in data:
            if self.in_hex:  # Victron's other language, which can turn up anywhere and isn't in the sum
                self.in_hex = byte != 10
            elif self.held.endswith(END):  # so this is the check byte, which can be any byte at all
                self.held.append(byte)
                # Listening began part way through the first block, and what's left of one can add up by chance.
                good = self.from_the_start and sum(self.held) % 256 == 0
                lines = self.held[:-1 - len(END)].decode("ascii", "replace").split("\r\n")
                self.held, self.from_the_start = bytearray(), True
                yield dict(line.split("\t", 1) for line in lines if "\t" in line) if good else None
            elif byte == 58:  # a colon
                self.in_hex = True
            else:
                self.held.append(byte)
                if len(self.held) > LONGEST:
                    self.held, self.from_the_start = bytearray(), False
                    yield None


def figures(block, battery=None):
    """{app's name: (value, unit)} from one block. None in place of the pair means the device says it doesn't know."""
    if "SOC" in block:
        if block.get("MON", "0") != "0":  # set to watch one machine, so its amps aren't the battery's
            return {}
        wanted = BATTERY_MONITOR
    elif "PPV" in block:
        wanted = SOLAR_CHARGER + ((HOUSE_VOLTS,) if battery == "house" else ())
    else:
        return {}
    return {name: (int(block[label]) / parts, unit) if re.fullmatch(r"-?[0-9]+", block[label]) else None
            for label, name, unit, parts in wanted if label in block}


class Cable(threading.Thread):
    """Listens to one cable, and keeps the last of each figure with the time it came."""

    def __init__(self, channel, battery, log):
        super().__init__(daemon=True)
        self.channel, self.battery, self.log = channel, battery, log
        self.latest, self.broken, self.working, self.stopping = {}, 0, None, threading.Event()
        self.quiet = False  # said once, until a good block comes

    def take(self, block):
        if block is None:
            self.broken += 1
            return
        if not self.working:
            self.working, self.quiet = True, False
            self.log.info("The Victron cable at %s is working." % short(self.channel))
        latest, now = dict(self.latest), time.time()
        for name, figure in figures(block, self.battery).items():
            if figure:
                latest[name] = {"value": figure[0], "unit": figure[1], "at": now}
            else:
                latest.pop(name, None)
        self.latest = latest

    def run(self):
        while not self.stopping.is_set():
            try:
                with serial.Serial(self.channel, 19200, timeout=1) as port:
                    blocks, heard = Blocks(), time.monotonic()
                    while not self.stopping.is_set():
                        for block in blocks.feed(port.read(port.in_waiting or 1)):
                            self.take(block)
                            heard = time.monotonic() if block else heard
                        if time.monotonic() - heard > QUIET and not self.quiet:
                            self.working, self.quiet = None, True
                            self.log.warning("The Victron cable at %s is open, but nothing readable has come for %d seconds. "
                                             "Check that the cable is in the Victron's VE.Direct plug and the Victron is on."
                                             % (short(self.channel), QUIET))
            except (OSError, termios.error) as why:
                if self.working is not False:  # say it once, not every 3 seconds
                    self.working = False
                    self.log.warning("The Victron cable at %s isn't there, or has come out. Still trying. (%s)"
                                     % (short(self.channel), str(why).replace(self.channel, short(self.channel))))
                self.stopping.wait(RETRY)


def settings(config):
    """(channel, battery) from the settings in Viam, or words that say what to change."""
    given = struct_to_dict(config.attributes)
    channel, battery = given.get("channel"), given.get("battery")
    if not isinstance(channel, str) or not channel.startswith("/"):
        raise ValueError('Set "channel" to the port the Victron cable is on, such as "/dev/ttyUSB0".')
    if channel == "/dev/ttyAMA0":
        raise ValueError('"/dev/ttyAMA0" is the box\'s own NMEA 2000 plug. Set "channel" to the port the Victron cable '
                         'is on, such as "/dev/ttyUSB0".')
    if battery not in (None, "house"):
        raise ValueError('"battery" can only be "house". Leave it out unless this is a solar charger and nothing else '
                         "measures the house battery's volts.")
    return channel, battery


class VeDirect(Sensor, EasyResource):
    MODEL = model_name()

    @classmethod
    def validate_config(cls, config):
        settings(config)
        return [], []

    @classmethod
    def new(cls, config, dependencies):
        self = super().new(config, dependencies)
        self.cable = Cable(*settings(config), self.logger)
        self.cable.start()
        return self

    async def get_readings(self, **_):
        return self.cable.latest

    async def close(self):
        self.cable.stopping.set()
        await asyncio.to_thread(self.cable.join, 5)


if __name__ == "__main__":
    asyncio.run(Module.run_from_registry())
