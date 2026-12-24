"""An engine that talks standard J1939, as a Viam sensor. It reads through a USB CAN adapter and only ever listens.

Its settings:

    interface   "slcan" for an adapter that shows up as a serial port, which is what you get if you leave this out.
                "socketcan" for one that Linux shows as a network. Whoever sets that network up must set it to
                250 kbit/s and listen-only, because this program can't
    channel     where the adapter is, such as "/dev/ttyACM0", or "can0" for socketcan
    sides       which engine is which, by the number each one sends as: {"0": "port", "1": "starboard"} if left out.
                A boat with one engine calls it port, and the app shows it as Engine

It is the same program on the pretend box and on a real one. Only the channel differs.
"""
import asyncio
import json
import re
import threading
import time
from pathlib import Path

import can
from viam.components.sensor import Sensor
from viam.module.module import Module
from viam.resource.easy_resource import EasyResource
from viam.utils import struct_to_dict

from j1939 import Engines

AGAIN = 3  # seconds before trying a missing adapter again
QUIET = 10  # seconds an open adapter may give nothing readable before the log says so
SETTINGS = ("interface", "channel", "sides")


def model_name():
    """The name it was sent to Viam under. That is in meta.json, which is put beside this file on the way."""
    meta = Path(__file__).with_name("meta.json")
    if meta.exists():
        return json.loads(meta.read_text(encoding="utf-8"))["models"][0]["model"]
    return "your-namespace:njordlink:engine-j1939"


def settings(config):
    """(interface, channel, {number: side}), or a ValueError the owner can act on."""
    given = struct_to_dict(config.attributes)
    unknown = sorted(set(given) - set(SETTINGS))
    if unknown:
        raise ValueError("There is no setting called %s. The settings are %s." % (unknown[0], ", ".join(SETTINGS)))
    interface, channel = given.get("interface", "slcan"), given.get("channel")
    if interface not in ("slcan", "socketcan"):
        raise ValueError('interface has to be "slcan" or "socketcan", and it is %s.' % json.dumps(interface))
    if interface == "slcan" and not (isinstance(channel, str) and re.fullmatch(r"/\S+", channel)):
        raise ValueError('channel has to be the port the USB CAN adapter is on, such as "/dev/ttyACM0", and it is %s.'
                         % json.dumps(channel))
    if interface == "socketcan" and not (isinstance(channel, str) and re.fullmatch(r"[\w.-]{1,15}", channel)):
        raise ValueError('channel has to be the name Linux gives the adapter, such as "can0", and it is %s.'
                         % json.dumps(channel))
    sides = given.get("sides", {"0": "port", "1": "starboard"})
    if not isinstance(sides, dict) or not sides:
        raise ValueError('sides has to say which engine is which, such as {"0": "port", "1": "starboard"}.')
    for number, side in sides.items():
        if not re.fullmatch(r"\d{1,3}", number) or int(number) > 253:
            raise ValueError("sides has an engine numbered %s. An engine sends as a number from 0 to 253." % number)
        if side not in ("port", "starboard"):
            raise ValueError('sides has engine %s as %s. It has to be "port" or "starboard".'
                             % (number, json.dumps(side)))
    if len(set(sides.values())) < len(sides) or len({int(n) for n in sides}) < len(sides):
        raise ValueError("sides has two engines in one place. Give each its own number and its own side.")
    return interface, channel, {int(number): side for number, side in sides.items()}


def short(channel):
    """The port as a log may show it: the last part of its path, cut before any serial number."""
    name = channel.rsplit("/", 1)[-1]
    return name.rsplit("_", 1)[0] if name.startswith("usb-") else name


class EngineJ1939(Sensor, EasyResource):
    MODEL = model_name()

    @classmethod
    def validate_config(cls, config):
        settings(config)
        return [], []

    @classmethod
    def new(cls, config, dependencies):
        self = cls(config.name)
        self.interface, self.channel, sides = settings(config)
        self.engines = Engines(sides)
        self.lock, self.stopping = threading.Lock(), threading.Event()
        self.thread = threading.Thread(target=self.listen, daemon=True)
        self.thread.start()
        return self

    async def get_readings(self, *, extra=None, timeout=None, **kwargs):
        with self.lock:
            return dict(self.engines.readings)

    async def close(self):
        """Viam calls this before it starts the sensor again with new settings, and two can't share an adapter."""
        self.stopping.set()
        await asyncio.get_running_loop().run_in_executor(None, self.thread.join, 5)

    def listen(self):
        """Listens until told to stop. While the adapter is away the figures stay as they were, times and all."""
        told = quiet = False  # each is said once
        while not self.stopping.is_set():
            bus, name = None, short(self.channel)
            try:
                bus = can.Bus(interface=self.interface, channel=self.channel, bitrate=250000, listen_only=True,
                              ignore_config=True)
                heard = time.monotonic()
                while not self.stopping.is_set():
                    if self.hear_one(bus):
                        heard = time.monotonic()
                        if told:
                            self.logger.info("The engine adapter on %s is back.", name)
                        elif quiet:
                            self.logger.info("The engine on %s is being heard.", name)
                        told = quiet = False
                    elif time.monotonic() - heard > QUIET and not quiet:
                        self.logger.warning("The engine adapter on %s is open, but nothing readable has come for %d seconds. That's "
                                            "right while the engine's electrics are off. If they're on, check the cable.", name, QUIET)
                        quiet = True
            except (can.CanError, OSError, ValueError) as problem:
                if not told:
                    self.logger.warning("Can't hear the engine adapter on %s: %s. Trying again every %d seconds.",
                                        name, str(problem).replace(self.channel, name), AGAIN)
                    told = True
            finally:
                if bus is not None:
                    self.let_go(bus)
            self.stopping.wait(AGAIN)

    def hear_one(self, bus):
        """Waits up to a second for one message. True if one came."""
        before, message = self.engines.dropped, None
        try:
            message = bus.recv(1.0)
        except (ValueError, IndexError, can.CanOperationError) as problem:
            # A garbled line from the adapter. python-can dresses one kind of those up as a lost adapter.
            if isinstance(problem, can.CanOperationError) and not isinstance(problem.__cause__, UnicodeDecodeError):
                raise
            if hasattr(bus, "flush"):  # only an slcan adapter has it
                bus.flush()
            self.engines.dropped += 1
        # Engines use the long form of address and plain messages, so anything else isn't one of theirs.
        if message and message.is_extended_id and not (message.is_fd or message.is_remote_frame
                                                       or message.is_error_frame):
            with self.lock:
                self.engines.hear(message.arbitration_id, bytes(message.data), time.time())
        if self.engines.dropped > before and (before == 0 or self.engines.dropped % 1000 == 0):
            self.logger.warning("Broken engine messages dropped so far: %d.", self.engines.dropped)
        return message is not None

    @staticmethod
    def let_go(bus):
        """Closes the adapter even if it has gone, or Linux may give it another name when it comes back."""
        try:
            bus.shutdown()
        except (can.CanError, OSError):
            port = getattr(bus, "serialPortOrig", None)  # an slcan adapter's port, which that leaves open
            if port:
                port.close()


if __name__ == "__main__":
    asyncio.run(Module.run_from_registry())
