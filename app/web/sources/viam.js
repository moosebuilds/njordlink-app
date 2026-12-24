// A box read through Viam: a NjordLINK+, or anything else that runs Viam and sends NMEA 2000 messages.
// It holds no Viam code. The page that joins this app to Viam puts a small object in window.BOAT_VIA_VIAM:
//   address      the machine's address
//   fetchReply() asks the box for its latest messages, and does nothing else
//   ask(name, on)  asks for one switch to go on or off. It says the box took it, never that she did it
//   signedOut      true when the page was opened without the box's key, so there's nothing to wait for
//   canAsk(name)   false when the box has nothing to send that one with
//   switchNames    optional { "switch.1.1": "Fridge", ... } for a pretend box on this computer
// ../../../box/viam-app/connect.js in the package is that page's half.

import { createRealBoxSource } from "./real_box.js";

// What the pretend box's own switches are, as connectors/n2k-switching/messages.py in the package has them.
const PRETEND_NAMES = {
  "switch.0.1": "Cabin lights",
  "switch.0.2": "Cockpit light",
  "switch.0.3": "Courtesy lights",
  "switch.0.4": "Fridge",
  "switch.0.5": "Fresh water pump",
  "switch.0.6": "Anchor light",
  "switch.0.7": "Television",
  "switch.0.8": "One that never answers",
};

export function viamBoat({ address, fetchReply, ask, canAsk, signedOut, switchNames }) {
  const box = createRealBoxSource(fetchReply);
  const machine = address.split(".")[0].replace(/-main$/, "");
  const pretend = machine.startsWith("pretend-"); // what the package calls the box it builds
  const ownNames = pretend && switchNames && typeof switchNames === "object" ? switchNames : null;
  return {
    id: `viam-${address.replace(/[^a-z0-9]+/gi, "-")}`,
    name: pretend ? "Storm Petrel" : machine.slice(0, 40),
    pretend,
    signedOut,
    get switchNames() { return pretend ? { ...PRETEND_NAMES, ...ownNames } : {}; },
    ask,
    canAsk,
    start: (onReadings) => box.start(onReadings),
    stop: () => box.stop(),
    history: async (what, hours) => box.history(what, hours),
  };
}
