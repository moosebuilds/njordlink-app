"""Lists the USB serial adapters plugged into the box, so its owner can choose a port from a distance.

It is a Viam sensor with nothing to set. It reads the names Linux keeps for each adapter, and never opens a port.
`docker compose run --rm tools plugs` puts it on the box, prints the list and takes it off again.
"""
import asyncio
from pathlib import Path

from viam.components.sensor import Sensor
from viam.module.module import Module
from viam.resource.easy_resource import EasyResource


def words(port, root):
    """{maker, product}, as the USB device itself gives them. One it doesn't give is left out."""
    if port.is_symlink():  # a pretend plug, which Linux knows nothing about
        return {}
    inside = (root / "sys/class/tty" / port.name / "device").resolve()
    device = next((folder for folder in (inside, *inside.parents) if (folder / "idVendor").is_file()), None)
    found = {}
    for word, file in (("maker", "manufacturer"), ("product", "product")) if device else ():
        try:
            said = " ".join((device / file).read_text(encoding="utf-8", errors="replace").split())
        except OSError:
            continue
        if said:
            found[word] = said
    return found


def plugs(root="/"):
    """[{port, by_id, maker, product}] for each adapter. Anything the box doesn't know about one is left out."""
    root = Path(root)
    links = {}
    for link in sorted(root.glob("dev/serial/by-id/*")):
        links.setdefault(link.resolve(), "/" + str(link.relative_to(root)))
    found = []
    for port in sorted([*root.glob("dev/ttyUSB*"), *root.glob("dev/ttyACM*")], key=lambda p: (len(p.name), p.name)):
        by_id = links.get(port.resolve())
        found.append({"port": "/dev/" + port.name, **({"by_id": by_id} if by_id else {}), **words(port, root)})
    return found


class Plugs(Sensor, EasyResource):
    MODEL = "your-namespace:your-program:plugs"  # `plugs` fills in the first two parts

    async def get_readings(self, **_):
        return {"plugs": plugs()}


if __name__ == "__main__":
    asyncio.run(Module.run_from_registry())
