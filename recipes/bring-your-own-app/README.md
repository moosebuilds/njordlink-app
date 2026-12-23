# Bring your own app

You already have a web app running beside the boat. This lets you use it through Viam, with no VPN and nothing opened to the internet.

Stage: Written, not run on a real box. It has been run against the pretend boat in this folder, on 23 December 2026.

What it does not do: [LIMITS.md](LIMITS.md).

## See it work

From the top folder, with the pretend boat running (`python3 pretend-boat/pretend_boat.py`):

```
python3 recipes/bring-your-own-app/checks/check.py
```

It carries the starter screen through the same door your app would use, and tries to get past the list of pages.

## What it needs from you

Your app, a list of the pages it reads, a Viam account, and the box maker's word that you may add a program to it.

A real box, a key to it from its maker, and time aboard to compare with your own displays. Not needed for the pretend boat.

## What your agent will tell you

Its check prints one line. PASS means it agrees with the boat. FAIL names what is wrong. UNCONFIRMED means there was nothing to compare with, which is an honest answer and not a pass.

Say this to your agent: "Read AGENTS.md, then build the recipe in recipes/bring-your-own-app for me against the pretend boat, and ask me what you need to know first."
