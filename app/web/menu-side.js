// Chooses the side the menu goes on. app.css draws it.
//
// Most phones are tall, so the bar at the foot costs little. A folding phone is short and squat when it's shut, and
// some keep a strip of the screen for the clock. There the menu stands at the side, by the right thumb.

const STRIP = 70; // px: a strip this wide on the right alone has room for the menu
const SQUAT = 0.6; // a screen's short side against its long one: a tall phone is under 0.57, a folding phone shut is 0.69

/** "strip" in the strip the phone keeps clear, "side" just inside the page, or "" for the usual place. */
export function menuSide({ left, right, width, height, screenWide, screenHigh }) {
  if (right >= STRIP && left < STRIP / 2) return "strip";
  const squat = Math.min(screenWide, screenHigh) / Math.max(screenWide, screenHigh) > SQUAT;
  return squat && width < 700 && height > width ? "side" : "";
}

/** The iPhone app draws the menu itself, in the phone's own glass. Null in a browser. */
const phone = window.webkit?.messageHandlers?.menu;
let told = "";

/** Hands the menu to the iPhone app, which sends back a "menu" event for each press. False when there's no app to take it. */
export function phoneMenu(tabs, lit) {
  if (!phone) return false;
  const now = JSON.stringify({ tabs: tabs.map(([id, label]) => ({ id, label })), lit });
  if (now !== told) phone.postMessage(JSON.parse(now));
  told = now;
  return true;
}

/** Sets it now, and again whenever the phone is folded, opened or turned. */
export function keepMenuSide() {
  const probe = document.createElement("div");
  probe.className = "insets";
  document.body.append(probe);
  document.documentElement.classList.toggle("menu-phone", Boolean(phone));
  const set = () => {
    if (phone) return;
    const clear = getComputedStyle(probe);
    const chosen = menuSide({
      left: parseFloat(clear.paddingLeft) || 0, right: parseFloat(clear.paddingRight) || 0,
      width: document.documentElement.clientWidth, height: innerHeight, screenWide: screen.width, screenHigh: screen.height,
    });
    for (const name of ["strip", "side"]) document.documentElement.classList.toggle(`menu-${name}`, chosen === name);
  };
  set();
  new ResizeObserver(set).observe(probe); // a strip can come or go a moment after the page has its new size
  addEventListener("resize", set);
}
