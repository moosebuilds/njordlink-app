# Connectors

One folder for each thing a pretend box can be given. `connector.json` says what it is, `pretend.py` plays its plug, and `module/` is the real program that reads it, the same on a real box. One that's on the NMEA 2000 network has only `messages.py`, because the box reads that already.

Each folder works with nothing beside it. The table in [../README.md](../README.md#what-you-can-pick) says what each one does, and so does `docker compose run --rm tools connectors`.
