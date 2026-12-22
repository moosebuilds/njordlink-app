# Where have I been?: what it does not do

## Where it really is

Run against the pretend boat only. What a shop-bought NjordLINK+ sends is **UNMEASURED**. The message shape used here is made up, in `pretend-boat/MESSAGE_SHAPE.md`.

## What it does not do

- It only reads. It can't switch, start or send anything on a boat.
- It draws no map.
- It does not remove a bad position, so one jump can add miles.
- It splits a trip at a stop, or a silence in the record, of over 10 minutes.
- It counts distance over the ground, not through the water.

## What nobody has tested

- Any of it with a real box or a real boat.
- Mac or Windows. It has been run on Linux with Python 3.12.
- History stored in the cloud: how far back it goes, how often it has a point, and its shape.

## When not to trust it

- The log's last line says points were left out.
- A trip starts at the first point in the record. You may have left earlier.
