"""The instruments, tanks and two batteries on the pretend NMEA 2000 network. Every figure is invented.

SHOWS in wires.py says which reading each message is, by its number and sender, so change the two together.
"""
import math
import struct

NONE16, NONE8 = 0xFFFF, 0xFF  # how NMEA 2000 says "not known"


def turn(degrees):
    return int(math.radians(degrees % 360) * 10000)


def kelvin(celsius):
    return int((celsius + 273.15) * 100)


def tank(kind, percent, tenths_of_a_litre):
    return struct.pack("<BhIB", kind << 4, int(percent / 0.004), tenths_of_a_litre, NONE8)


def messages(t, house_battery=True):
    """`house_battery` is False when another connector reports that battery, so two devices don't claim it."""
    sway = math.sin(t / 7)
    yield 127250, 10, struct.pack("<BHhhB", 0, turn(90 + 3 * sway), 0x7FFF, 0x7FFF, 0xFD)            # heading, magnetic
    yield 129025, 11, struct.pack("<ii", int(10.0 * 1e7), int((-40.0 + (t % 86400) * 1.46e-5) * 1e7))  # where she is
    yield 129026, 11, struct.pack("<BBHHH", 0, 0xFC, turn(90 + sway), int(160 + 5 * sway), NONE16)   # course and speed
    yield 128267, 12, struct.pack("<BIhB", 0, int((4.2 + 0.1 * sway) * 100), 500, NONE8)             # depth
    yield 130306, 13, struct.pack("<BHHBH", 0, int((6 + sway) * 100), turn(45), 0xFA, NONE16)        # wind
    if house_battery:
        yield 127508, 15, struct.pack("<BhhHB", 0, 1284, -123, kelvin(18), 0)                        # house battery
    yield 127508, 15, struct.pack("<BhhHB", 1, 1271, 0, NONE16, 0)                                   # start battery
    if house_battery:
        yield 127506, 15, struct.pack("<BBBBBHH", 0, 0, 0, 76, NONE8, NONE16, NONE16)                # its charge
    # Viam's reader keeps one message for each number, sender and instance. These are all instance 0, as on many
    # boats, so each has a sender of its own.
    yield 127505, 16, tank(0, 62, 4000)                                                              # fuel
    yield 127505, 17, tank(1, 48, 3000)                                                              # water
    yield 127505, 18, tank(5, 20, 1000)                                                              # waste
