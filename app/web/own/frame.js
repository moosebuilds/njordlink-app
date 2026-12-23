// Runs inside the sandboxed frame that holds one pasted panel. It is handed a single port, puts the
// panel on the page, and gives it window.boat: onReadings(fn) and history(name, hours). That's all.
// A plain script, because a module can't load in a sandboxed frame.
(function () {
  "use strict";
  var WIDTH = 340;
  var port = null;
  var latest = null;
  var listeners = [];
  var waiting = {};
  var asked = 0;
  var stopped = false;
  var root = document.getElementById("panel");

  function say(message) { if (port) port.postMessage(message); }
  function stop(error) {
    if (stopped) return;
    stopped = true;
    say({ stopped: String((error && error.message) || error).slice(0, 2000) });
  }
  function tell(fn) {
    try { fn(latest); } catch (error) { stop(error); }
  }
  function blob(text, type) { return URL.createObjectURL(new Blob([text], { type: type })); }

  // From here on the frame may load only what is made inside it. This can't be in the page itself:
  // it would refuse this file too.
  var policy = document.createElement("meta");
  policy.httpEquiv = "Content-Security-Policy";
  policy.content = "default-src 'none'; script-src blob:; style-src blob:; base-uri 'none'; form-action 'none'";
  document.head.append(policy);
  // The policy above doesn't cover these two, and a panel has no use for them.
  delete window.RTCPeerConnection;
  delete window.webkitRTCPeerConnection;

  Object.defineProperty(window, "boat", { value: Object.freeze({
    onReadings: function (fn) {
      listeners.push(fn);
      if (latest) setTimeout(tell, 0, fn);
    },
    history: function (name, hours) {
      return new Promise(function (resolve) {
        asked += 1;
        waiting[asked] = resolve;
        say({ ask: asked, name: name, hours: hours });
      });
    },
  }) });

  addEventListener("error", function (event) {
    // Browsers report this one when a panel changes size while it's being measured. Nothing is wrong.
    if (/^ResizeObserver loop/.test(event.message)) event.preventDefault();
    else stop(event.message || "A script would not start");
  });
  addEventListener("unhandledrejection", function (event) { stop(event.reason); });

  // style="" is refused by the site's policy; the same words set from a script are not.
  function restyle(node) {
    if (node.nodeType !== 1) return;
    [node].concat(Array.from(node.querySelectorAll("[style]"))).forEach(function (each) {
      var words = each.getAttribute("style");
      if (words && !each.style.length) each.style.cssText = words;
    });
  }

  function put(html) {
    var page = new DOMParser().parseFromString(html, "text/html");
    page.querySelectorAll("style").forEach(function (style) {
      var link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = blob(style.textContent, "text/css");
      document.head.append(link);
      style.remove();
    });
    var scripts = Array.from(page.querySelectorAll("script")).filter(function (script) {
      return !script.type || /javascript|module/.test(script.type);
    });
    scripts.forEach(function (script) { script.remove(); });
    new MutationObserver(function (changes) {
      changes.forEach(function (change) { change.addedNodes.forEach(restyle); });
    }).observe(root, { childList: true, subtree: true });
    root.append.apply(root, Array.from(page.body.childNodes));

    (function next() {
      var script = scripts.shift();
      if (!script) {
        // Some panels wait for the page to finish loading, which happened before they arrived.
        document.dispatchEvent(new Event("DOMContentLoaded"));
        window.dispatchEvent(new Event("load"));
        say({ ready: true });
        return;
      }
      var run = document.createElement("script");
      run.src = blob(script.textContent, "text/javascript");
      run.onload = next;
      run.onerror = function () { stop("A script would not start"); };
      document.body.append(run);
    }());
  }

  function fit() {
    // A narrow phone shrinks the panel to fit, so nothing runs off the side.
    root.style.zoom = Math.min(1, innerWidth / WIDTH);
    say({ height: Math.ceil(root.getBoundingClientRect().height) });
  }

  addEventListener("message", function (event) {
    if (port || !event.ports[0]) return;
    port = event.ports[0];
    document.body.style.cssText = "margin:0;background:#0f1722;color:#e8eef6;font:16px/1.4 system-ui,sans-serif;overflow-x:hidden";
    port.onmessage = function (sent) {
      if (sent.data.answer) {
        waiting[sent.data.answer](sent.data.points);
        delete waiting[sent.data.answer];
      }
      if (sent.data.readings) {
        latest = sent.data.readings;
        listeners.forEach(tell);
        if (listeners.length || root.textContent.trim()) say({ alive: true });
      }
    };
    put(event.data.html);
    new ResizeObserver(function () { setTimeout(fit, 0); }).observe(root);
    addEventListener("resize", fit);
  });
}());
