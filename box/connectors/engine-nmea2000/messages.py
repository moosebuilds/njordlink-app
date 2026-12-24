"""One engine, as a gateway of its own puts it on the pretend NMEA 2000 network. Every figure is invented."""
import math
import struct

NONE16, NONE8 = 0xFFFF, 0xFF  # how NMEA 2000 says "not known"


def kelvin(celsius):
    return int((celsius + 273.15) * 100)


def messages(t):
    sway = math.sin(t / 7)
    yield 127488, 14, struct.pack("<BHHbH", 0, int((1800 + 20 * sway) * 4), 1500, 0, NONE16)         # engine speed
    yield 127489, 14, struct.pack("<BHHHhhIHHBHHbb", 0, int(4000 + 50 * sway), NONE16, kelvin(80), 1410, 62, 337320,  # engine health
                                  1000, 300, NONE8, 0, 0, 40, 0x7F)
