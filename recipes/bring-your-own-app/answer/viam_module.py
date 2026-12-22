#!/usr/bin/env python3
"""The carrier as a Viam sensor. WRITTEN, NOT RUN on a Viam machine. It needs viam-sdk.

A sensor, because reading is all a sensor offers: this adds no way to command anything.
Method names are from Viam's own pages, read 22 December 2026:
https://docs.viam.com/build-modules/write-a-driver-module/
"""

import asyncio

from viam.components.sensor import Sensor
from viam.module.module import Module
from viam.resource.easy_resource import EasyResource

from carrier import carry


class AppCarrier(Sensor, EasyResource):
    MODEL = "your-namespace:your-app:carrier"  # replace this with your own Viam namespace

    async def get_readings(self, *, extra=None, timeout=None, **kwargs):
        request = {"path": (extra or {}).get("path")}
        # carry waits for the app, so it runs on a thread of its own.
        return await asyncio.get_running_loop().run_in_executor(None, carry, request)


if __name__ == "__main__":
    asyncio.run(Module.run_from_registry())
