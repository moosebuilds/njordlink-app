// Lets the standard page read any box the signed-in person may see. Runs before viam/connect.js, which is told the box here.
(() => {
  "use strict";
  const box = new URLSearchParams(location.search).get("box") || "";
  if (!/^[a-z0-9.-]+\.viam\.cloud$/i.test(box)) return location.replace("index.html");
  const token = () => {
    const kept = document.cookie.split("; ").find((one) => one.startsWith("userToken="));
    try { return JSON.parse(decodeURIComponent(kept.slice(10))).access_token || ""; } catch { return ""; }
  };
  window.BOAT_BOX = { hostname: box, get credentials() { return { type: "access-token", payload: token() }; } };
})();
