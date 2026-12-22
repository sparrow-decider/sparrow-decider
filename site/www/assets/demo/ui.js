/* Small helpers shared by demo.js and calculator.js. Text always goes in as text, never as HTML. */

export function h(tag, attrs = {}, ...kids) {
  const el = tag.startsWith("svg:") ? document.createElementNS("http://www.w3.org/2000/svg", tag.slice(4)) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v);
  }
  el.append(...kids);
  return el;
}

export function copyButton(text) {
  const b = h("button", { type: "button", class: "spd-copy", onclick: async () => {
    try {
      await navigator.clipboard.writeText(text());
      b.textContent = "Copied";
    } catch {
      getSelection().selectAllChildren(b.previousElementSibling);
      b.textContent = "Selected. Press Ctrl or Cmd and C";
    }
    setTimeout(() => { b.textContent = "Copy"; }, 2500);
  } }, "Copy");
  return b;
}
