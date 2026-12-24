// What a signed-in person's Viam account says about their boats. It only looks: nothing here changes anything.

const APP = "njordlink"; // the page an owner's agent hands to Viam is always called this
const MODULE = "njordlink-app";
const READS = ["viam-labs:viamboat", '"all-pgn"']; // the program that reads a boat's network, and what every box calls the part it feeds

/** Whether a machine looks like a NjordLINK box. When there's no telling it says yes, because a boat must never go missing. */
export function mayBeBoat(name, settings) {
  if (/njordlink/i.test(name) || !Object.keys(settings).length) return true; // Viam can keep the settings from a guest
  if (settings.fragments?.length) return true; // the box names settings its maker keeps in one shared copy
  const all = JSON.stringify(settings);
  return READS.some((words) => all.includes(words));
}

/** Viam leaves the person's sign-in in a cookie on every page it hosts for more than one machine. */
export function signIn() {
  for (const part of document.cookie.split(";")) {
    const [name, ...value] = part.trim().split("=");
    if (name !== "userToken") continue;
    try { return JSON.parse(decodeURIComponent(value.join("="))).access_token || ""; } catch { return ""; }
  }
  return "";
}

/** Everyone's own page is at an address made of its name and their organisation's. Null when they've none. */
export function ownPage(org, modules) {
  const space = org.publicNamespace;
  if (!space || !/^[a-z0-9-]+$/.test(space)) return null;
  const module = modules.find((one) => one.moduleId === `${space}:${MODULE}`);
  return module?.apps?.some((app) => app.name === APP) ? `https://${APP}_${space}.viamapplications.com/` : null;
}

/** Asks about each side by side. One that's refused doesn't cost the others. */
async function each(things, ask) {
  const tries = await Promise.allSettled(things.map(ask));
  return { got: tries.filter((one) => one.status === "fulfilled").map((one) => one.value), refused: tries.some((one) => one.status === "rejected") };
}

async function boatsIn(cloud, org) {
  const [modules, places] = await Promise.all([each([org.id], (id) => cloud.listModules(id)), cloud.listLocations(org.id)]);
  const page = ownPage(org, modules.got.flat());
  const machines = await each(places, (place) => cloud.listRobots(place.id));
  const parts = await each(machines.got.flat(), async (machine) => {
    const all = await cloud.getRobotParts(machine.id);
    const main = all.find((part) => part.mainPart) || all[0];
    if (!main?.fqdn) return null;
    const settings = main.robotConfig?.toJson?.() ?? main.robotConfig ?? {};
    return { id: machine.id, name: machine.name, org: org.name, address: main.fqdn, page, reads: mayBeBoat(machine.name, settings),
      seen: Number(main.lastAccess?.seconds || 0) };
  });
  return { machines: parts.got.filter(Boolean), refused: modules.refused || machines.refused || parts.refused };
}

/** The machines that look like boats, the rest, and the organisations that kept something back. Each is {id, name, org, address, page, seen}. */
export async function boats(token) {
  const client = await sdk.createViamClient({ credentials: { type: "access-token", payload: token } });
  const cloud = client.appClient;
  const orgs = await cloud.listOrganizations();
  const tries = await Promise.allSettled(orgs.map((org) => boatsIn(cloud, org)));
  if (orgs.length && tries.every((one) => one.status === "rejected")) throw tries[0].reason;
  const all = tries.flatMap((one) => one.value?.machines || []);
  const recent = Date.now() / 1000 - 60; // every box that's on spoke in the last minute, so those keep one order
  const when = (one) => Math.min(one.seen, recent);
  all.sort((a, b) => when(b) - when(a) || a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
  return { found: all.filter((one) => one.reads), rest: all.filter((one) => !one.reads), silent: orgs.filter((_, i) => tries[i].status === "rejected" || tries[i].value.refused).map((org) => org.name) };
}
