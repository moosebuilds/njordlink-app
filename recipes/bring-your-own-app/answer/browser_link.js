// The browser's half. WRITTEN, NOT RUN against Viam.
// `sensor` is a SensorClient from Viam's TypeScript SDK, connected as Viam's page shows:
// https://docs.viam.com/build-apps/tasks/connect-to-machine/ (read 22 December 2026)
//
//   window.boatLink = viamLink(new VIAM.SensorClient(machine, "carrier"));
//
// The page then asks for "/tiles.json" as before and gets an ordinary Response back.
export function viamLink(sensor) {
  return async path => {
    const reply = await sensor.getReadings({ path });
    return new Response(reply.body, { status: reply.status, headers: { "Content-Type": reply.type } });
  };
}
