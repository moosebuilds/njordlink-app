// A box read through Viam: a NjordLINK+, or anything else that runs Viam and sends NMEA 2000 messages.
// It holds no Viam code. The page that joins this app to Viam puts a small object in window.BOAT_VIA_VIAM:
//   address      the machine's address
//   fetchReply() asks the box for its latest messages, and does nothing else
// ../../../box/viam-app/connect.js in the package is that page's half.

import { createRealBoxSource } from "./real_box.js";

export function viamBoat({ address, fetchReply }) {
  const box = createRealBoxSource(fetchReply);
  const machine = address.split(".")[0].replace(/-main$/, "");
  const pretend = machine.startsWith("pretend-"); // what the package calls the box it builds
  return {
    id: `viam-${address.replace(/[^a-z0-9]+/gi, "-")}`,
    name: pretend ? "Storm Petrel" : machine.slice(0, 40),
    pretend,
    start: (onReadings) => box.start(onReadings),
    stop: () => box.stop(),
    history: async (what, hours) => box.history(what, hours),
  };
}
