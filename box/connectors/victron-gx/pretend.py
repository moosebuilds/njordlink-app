"""A pretend Victron GX on the box's own network. This is the only made-up part.

    pretend.py --port 127.0.0.1:18502

A real one answers questions about its registers over Modbus TCP, and this answers the same ones. Every figure is
invented. The battery and the solar go the same way as the ones on the pretend Victron cables, so they agree.
"""
import argparse
import math
import socketserver
import struct
import sys
import time

AMP_HOURS = 400  # the size of the pretend house battery
SWING = 7200     # seconds from emptying, to filling, to emptying again
relays = {806: 0, 807: 0}


def registers(t):
    """{register: number}, t seconds after the start. A number below 0 goes out as 65536 more, as Modbus does it."""
    turn = 2 * math.pi * t / SWING
    amps = -12.3 * math.cos(turn)
    used = 0.24 * AMP_HOURS + 12.3 * SWING / 3600 / (2 * math.pi) * math.sin(turn)  # amp hours, which is the amps added up
    volts = 12.84 + 0.01 * (amps + 12.3)
    found = {**relays, 826: 240,  # no shore lead
             840: volts * 10, 841: amps * 10, 842: volts * amps, 843: 100 * (1 - used / AMP_HOURS),
             844: 1 if amps > 0 else 2, 845: used * 10, 850: 200 + 40 * math.sin(t % 86400 / 600)}
    return {register: round(number) % 65536 for register, number in found.items()}


def answer(t, unit, function, body):
    """The answer to one question, or the function with 128 added and a number saying why not."""
    if function not in (3, 6) or len(body) != 4:  # a real one has 4 and 16 too, which nothing here uses
        return bytes([function | 128, 1])
    if unit != 100:
        return bytes([function | 128, 11])
    first, value = struct.unpack(">HH", body)
    if function == 6:
        print("asked to set %d to %d" % (first, value), flush=True)
        if first not in relays:
            return bytes([134, 2])
        relays[first] = value
        return bytes([6]) + body
    now = registers(t)
    if not 0 < value <= 125 or not all(r in now for r in range(first, first + value)):
        return bytes([131, 2])
    return struct.pack(">BB%dH" % value, 3, 2 * value, *(now[r] for r in range(first, first + value)))


class Link(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            while len(head := self.rfile.read(8)) == 8:
                number, protocol, length, unit, function = struct.unpack(">HHHBB", head)
                said = answer(time.time() - self.server.began, unit, function, self.rfile.read(max(0, length - 2)))
                self.wfile.write(struct.pack(">HHHB", number, protocol, len(said) + 1, unit) + said)
        except ConnectionError:
            pass  # the reader has gone


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = daemon_threads = True


def main(argv=None):
    ap = argparse.ArgumentParser(description="A pretend Victron GX.")
    ap.add_argument("--port", required=True, help="where to answer, such as 127.0.0.1:18502")
    host, _, port = ap.parse_args(argv).port.rpartition(":")
    if not host.startswith("127.") or not port.isdigit():
        print("This is for a pretend box only, so --port has to be on the box itself, such as 127.0.0.1:18502.", file=sys.stderr)
        return 2
    try:
        server = Server((host, int(port)), Link)
    except (OSError, OverflowError) as why:
        print("Can't answer at %s:%s. (%s)" % (host, port, why), file=sys.stderr)
        return 2
    server.began = time.time()
    print("gx: ready on %s:%s" % (host, port), flush=True)
    server.serve_forever()


if __name__ == "__main__":
    sys.exit(main())
