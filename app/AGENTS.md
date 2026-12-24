# AGENTS.md: how an AI agent works on this app

You are an AI agent. "The owner" is the person you are working for. Follow these rules in this order.

1. **Read first.** Read `README.md`, then `web/app.js`, `web/readings.js`, `web/kit.js` and `web/panels.js`. They're short, and they explain the rest.
2. **It reads, and it asks for a switch to go on or off. Nothing else.** An order leaves only from `web/switching.js`, and only because the owner has just pressed that switch. Never send one at start-up, on a timer, on a reconnect or a second time, and never from a pasted panel. A switch shows what the boat last said, never what was asked. On a real boat switching stays off until the owner turns it on. Never add anything that steers, starts an engine, or works a windlass, thruster or gas valve.
3. **Never pass off an old figure as live.** Draw figures with `figure()` or `read()` from `web/figure.js`, which grey them and show their age. Never write a dash or a zero for a reading that hasn't arrived. Leave it out.
4. **Never say the app keeps watch while it's closed.** It doesn't. Say "It can't warn you once it's closed."
5. **Nothing from outside.** No library, no build step, no web font, no address in the code. No `eval`, no `on...` attributes, no `style` attributes: site policies refuse them.
6. **Keep the frame locked.** Don't loosen `sandbox`, the policy in `web/own/frame.js`, or the checks in `web/own/host.js`. Don't give a pasted panel anything that writes or switches. Position reaches one only when the owner says so.
7. **Keep where she is out of what leaves the page.** The message in `web/own/message.js` lists position by name and never by value.
8. **One file, one job.** A new panel is a new file in `web/panels/` and one line in `web/panels.js`.
9. **Check it in two browsers,** Chromium and WebKit, at 320, 393, 882 and 1440 wide. Nothing scrolls sideways, no text is under 13 px, and nothing you tap is under 44 px.
10. **Show the owner what you ran and what it printed.** If you couldn't check something, say so.

## Running it

```
python3 -m http.server 8000 --bind 127.0.0.1 --directory web
```

If you are an agent, start it in the background and keep its process number so you can stop that one program. The three pretend boats are at `?boat=kittiwake`, `?boat=tern` and `?boat=sea-breeze`. The Alerts panel can show an event on each.

## Words

Write plain English, few words and no jargon. Say "she" for the boat. Say what a thing needs, never what it costs.
