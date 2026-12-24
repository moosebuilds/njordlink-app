"""A Mastervolt system, as Mastervolt's MasterBus to NMEA 2000 interface puts it on the pretend network.

MasterBus itself is Mastervolt's private language and isn't read or played here. Every figure is invented. She is at
sea on battery power: the inverter is running, there's no shore power, and the charger has nothing to charge from.
"""
import math
import struct

SENDER = 20  # one interface speaks for the whole system
NONE32, NONE16, NONE8 = 0xFFFFFFFF, 0xFFFF, 0xFF  # how NMEA 2000 says "not known"
NONE_SIGNED8 = 0x7F


def kelvin(celsius):
    return round((celsius + 273.15) * 100)


def messages(t):
    sway = math.sin(t / 7)
    # House bank: 12.84 V, about 18.6 A going out, 21 C
    yield 127508, SENDER, struct.pack("<BhhHB", 0, 1284, round((-18.6 + sway) * 10), kelvin(21), 0)
    # House bank: a battery, 81% charged, 1140 minutes left
    yield 127506, SENDER, struct.pack("<BBBBBHHH", 0, 0, 0, 81, NONE8, 1140, NONE16, NONE16)
    # Charger, on the house bank: not charging, on its own, switched on, no equalising due
    yield 127507, SENDER, struct.pack("<BBBBH", 0, 0, 0 | 0 << 4, 1 | 0 << 2 | 0xF << 4, NONE16)
    # Inverter, from the house bank: inverting, switched on
    yield 127509, SENDER, struct.pack("<BBBB", 0, 0, 0, 0 | 1 << 4 | 0x3 << 6)
    # Shore power: one line, too low to use, 0 V, 0 A, 0 Hz, 0 W
    yield 127503, SENDER, struct.pack("<BBBHHHHIIb", 0, 1, 0 | 0 << 2 | 0xF << 4, 0, 0, 0, NONE16, 0, NONE32, NONE_SIGNED8)
