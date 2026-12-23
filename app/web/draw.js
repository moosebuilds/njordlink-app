// Three small tools the screens are drawn with: h() makes an element, s() makes a piece of a
// picture, and patch() turns what is on the page into a newer drawing of the same thing without
// disturbing what the owner is touching.
//
// Handlers must read event.currentTarget, never a node they made: patch() keeps the old nodes.

const HANDLERS = ["onclick", "oninput", "onchange", "onkeydown", "onpointerdown", "onpointermove",
  "onpointerup", "onpointercancel"];

function build(node, attributes, children) {
  for (const [key, value] of Object.entries(attributes || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on") || key === "checked" || key === "value") node[key] = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat(3).filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

/** h("p.note", {id: "x"}, "words", anotherNode) */
export function h(tag, attributes, ...children) {
  const [name, ...classes] = tag.split(".");
  const node = document.createElement(name);
  if (classes.length) node.className = classes.join(" ");
  return build(node, attributes, children);
}

/** The same for shapes: s("circle", {r: 5}). The page holds one svg to copy the kind from. */
export function s(tag, attributes, ...children) {
  const kind = document.querySelector("svg").namespaceURI;
  return build(document.createElementNS(kind, tag), attributes, children);
}

export function patch(old, fresh) {
  if (old.nodeType === Node.TEXT_NODE) {
    if (old.data !== fresh.data) old.data = fresh.data;
    return;
  }
  for (const { name } of [...old.attributes]) if (!fresh.hasAttribute(name)) old.removeAttribute(name);
  for (const { name, value } of fresh.attributes) if (old.getAttribute(name) !== value) old.setAttribute(name, value);
  for (const on of HANDLERS) old[on] = fresh[on];
  if (old.nodeName === "INPUT" && old !== document.activeElement) {
    old.value = fresh.value;
    old.checked = fresh.checked;
  }
  if (!fresh.hasAttribute("data-keep")) patchChildren(old, [...fresh.childNodes]);
}

export function patchChildren(parent, fresh) {
  const old = [...parent.childNodes];
  fresh.forEach((node, i) => {
    const was = old[i];
    if (!was) parent.append(node);
    else if (was.nodeName === node.nodeName && was.dataset?.id === node.dataset?.id) patch(was, node);
    else was.replaceWith(node);
  });
  old.slice(fresh.length).forEach((node) => node.remove());
}

/** A sheet over the page. `draw` returns its nodes, and redraw() calls it again. */
export function openSheet(title, draw, closed) {
  const body = h("div.sheet-body");
  const box = h("dialog.sheet", {
    "aria-label": title,
    onclick: (event) => { if (event.target === event.currentTarget) event.currentTarget.close(); },
  }, h("div.sheet-inner", {},
    h("header.sheet-head", {}, h("h2", {}, title),
      h("button.quiet", { type: "button", onclick: () => box.close() }, "Close")),
    body));
  const sheet = {
    body,
    close: () => box.close(),
    redraw: () => patchChildren(body, [draw(sheet)].flat().filter(Boolean)),
  };
  box.addEventListener("close", () => { box.remove(); closed?.(); });
  document.body.append(box);
  sheet.redraw();
  box.showModal();
  return sheet;
}

let hide;
/** One line at the foot of the screen, with one thing to do about it if you like. */
export function toast(message, label, act) {
  document.querySelector(".toast")?.remove();
  clearTimeout(hide);
  const note = h("div.toast", { role: "status" }, h("span", {}, message),
    label && h("button.quiet", { type: "button", onclick: () => { note.remove(); act(); } }, label));
  (document.querySelector("dialog[open]") || document.body).append(note);
  hide = setTimeout(() => note.remove(), 8000);
}

export async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast("Copied");
    return true;
  } catch {
    // No clipboard for us: show the words so the owner can copy them by hand.
    const area = h("textarea.paste", { rows: 12, readonly: true, "aria-label": "Text to copy", value: text });
    openSheet("Copy this", () => [h("p", {}, "This browser wouldn't copy it for you. Select it all and copy."), area]);
    area.select();
    return false;
  }
}
