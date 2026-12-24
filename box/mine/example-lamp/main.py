"""A practice lamp, to copy when you write a program of your own. There's no real lamp: the program only remembers it.

It is a Viam sensor that does two things:

    get_readings   says how the lamp is. The app draws it
    do_command     takes one press from the app

A real one would ask the thing itself in get_readings, and pass the press on to it in do_command. Its one setting,
in Viam, is "label", which is what the owner calls the lamp. It can be left out.
"""
import asyncio
import time

from viam.components.sensor import Sensor
from viam.module.module import Module
from viam.resource.easy_resource import EasyResource


class PracticeLamp(Sensor, EasyResource):
    MODEL = "your-namespace:your-program:lamp"  # `send` fills in the first two parts

    @classmethod
    def new(cls, config, dependencies):
        self = super().new(config, dependencies)
        label = dict(config.attributes).get("label")
        self.label = label if isinstance(label, str) and label else "Practice lamp"
        self.on = False
        return self

    async def get_readings(self, **_):
        """{name: {value, unit, at}}. A name that starts with "switch." can be pressed. "at" is when it was last known."""
        return {"switch.practice_lamp": {"value": self.on, "unit": "on/off", "at": time.time(), "label": self.label}}

    async def do_command(self, command, **_):
        """The app sends {"switch": "practice_lamp", "on": true}. {"asked": True} says only that the order was taken."""
        if set(command) != {"switch", "on"} or command["switch"] != "practice_lamp" or type(command["on"]) is not bool:
            raise ValueError('This takes {"switch": "practice_lamp", "on": true} and nothing else.')
        self.on = command["on"]
        return {"asked": True}


if __name__ == "__main__":
    asyncio.run(Module.run_from_registry())
