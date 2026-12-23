# Bring your own app: what it does not do

## Where it really is

Run against the pretend boat only. What a shop-bought NjordLINK+ sends is **UNMEASURED**. The message shape used here is made up, in `pretend-boat/MESSAGE_SHAPE.md`.

## What it does not do

- It only reads. It can't switch, start or send anything on a boat.
- It carries pages and data as text. Pictures, video and live streams don't pass.
- It carries reads only. A button in your app that switches something won't work through it.
- It waits 3 seconds for your app. A slower reply is reported as the app not answering.
- It refuses a reply over 5 MB.
- Only requests sent through `viamLink` are carried. Scripts, styles and pictures are hosted with the page.
- It matches whole paths. A page that adds `?` and something to its requests needs a change to the carrier.

## What nobody has tested

- Any of it with a real box or a real boat.
- Mac or Windows. It has been run on Linux with Python 3.12.
- The two Viam files, on Viam.
- Whether an owner may add a program to a shop-bought box. Ask the maker first.
- How fast it is.

## When not to trust it

- Your page shows figures but no times. The carrier can't tell whether your app's own figures are old.
- Anyone with your Viam key can read what the carrier lists.
