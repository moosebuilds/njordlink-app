"""A bank of eight switches on the pretend NMEA 2000 network. It says how each one is, and obeys the standard order.

PGN 127501 is the bank speaking and 127502 is an order to it. Both are the bank's number, then two bits for each of 28
switches, lowest first: 0 off, 1 on, 3 not known. In an order, 3 means leave that one alone. Every switch is invented.
"""
SAYS, ORDER = 127501, 127502
SENDER, BANK = 21, 0
OFF, ON, LEAVE = 0, 1, 3
STUCK = 8  # this one ignores every order, so the app's "No answer" can be seen
switches = {1: OFF,    # Cabin lights
            2: OFF,    # Cockpit light
            3: ON,     # Courtesy lights
            4: ON,     # Fridge
            5: ON,     # Fresh water pump
            6: OFF,    # Anchor light
            7: OFF,    # Television
            STUCK: OFF}


def bank():
    bits = sum(switches.get(n, LEAVE) << 2 * (n - 1) for n in range(1, 29))
    return SAYS, SENDER, bytes([BANK]) + bits.to_bytes(7, "little")


def messages(t):
    yield bank()


def heard(number, body):
    """Obey an order to this bank, and say how the switches are now if any of them moved."""
    if number != ORDER or len(body) != 8 or body[0] != BANK:
        return []
    bits, before = int.from_bytes(body[1:], "little"), dict(switches)
    for n in switches:
        wanted = bits >> 2 * (n - 1) & 3
        if wanted in (OFF, ON) and n != STUCK:
            switches[n] = wanted
    return [bank()] if switches != before else []
