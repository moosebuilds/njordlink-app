# Tell me when it matters: what it does not do

## Where it really is

Run against the pretend boat only. What a shop-bought NjordLINK+ sends is **UNMEASURED**. The message shape used here is made up, in `pretend-boat/MESSAGE_SHAPE.md`.

## What it does not do

- It only reads. It can't switch, start or send anything on a boat.
- It is not a safety alarm. Keep your own anchor watch and bilge alarm.
- It prints messages. Sending them to a phone is a step you add.
- It can't tell you that its own computer has stopped.
- It looks once a second, so it can miss a pump run shorter than that.
- It says the bilge pump is running. It can't say why, or whether the pump is moving water.

## What nobody has tested

- Any of it with a real box or a real boat.
- Mac or Windows. It has been run on Linux with Python 3.12.
- Sending a message by any service.
- Any battery but an invented 12 V one.

## When not to trust it

- The battery figure is a voltage. It dips under a heavy load and rises on charge, so it can be wrong about how full the battery is.
- The anchor circle is only as good as the anchor position you gave it.
- The screen and the watch each keep their own count, so between low and recovered they can differ. A screen opened late can show no alert while the watch still counts one. A screen that missed a short recovery can still show one after the watch has said it is over.
