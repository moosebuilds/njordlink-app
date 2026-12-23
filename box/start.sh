#!/bin/sh
# Lay the pretend wires, then start Viam's program as a real box does.
if [ ! -s /box-keys/viam.json ]; then
  echo "This box has no key yet. Run: docker compose run --rm tools setup" >&2
  exit 1
fi
# No wires, no box: a box that carried on alone would keep handing out its last figures.
{ python3 -u /box/wires.py; echo "The pretend wires stopped, so the box is stopping too." >&2; kill 1; } &
sleep 1
exec viam-server -config /box-keys/viam.json
