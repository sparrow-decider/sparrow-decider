/* Sparrow Decider site. No dependencies, no tracking. Every page works without this file. */
(() => {
  const root = document.documentElement;
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const say = (t) => { const s = $("#status"); s.textContent = ""; setTimeout(() => { s.textContent = t; }, 40); };

  // Theme. Follows the device until the visitor picks one.
  const isLight = () => (root.dataset.theme || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark")) === "light";
  const themeBtn = $("#theme");
  const nameTheme = () => themeBtn.setAttribute("aria-label", isLight() ? "Switch to the dark theme" : "Switch to the light theme");
  themeBtn.addEventListener("click", () => {
    root.dataset.theme = isLight() ? "dark" : "light";
    try { localStorage.setItem("sd-theme", root.dataset.theme); } catch { /* storage is off; the choice lasts for this page */ }
    nameTheme();
  });
  nameTheme();

  // Menu on small screens
  const menu = $(".menu");
  const place = () => menu.style.setProperty("--menu-top", `${$(".top").getBoundingClientRect().bottom}px`);
  menu.addEventListener("toggle", place);
  addEventListener("scroll", () => { if (menu.open) place(); }, { passive: true });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && menu.open) { menu.open = false; $("summary", menu).focus(); } });
  document.addEventListener("click", (e) => { if (menu.open && (!menu.contains(e.target) || e.target.closest("nav a"))) menu.open = false; });

  // Copy buttons
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-copy]");
    if (!b) return;
    const text = b.dataset.copy || $("code", b.closest(".code")).textContent, label = $(".l", b), old = label.textContent;
    let ok = true;
    try { await navigator.clipboard.writeText(text); } catch { ok = false; }
    label.textContent = ok ? "Copied" : "Select and copy";
    say(ok ? "Copied" : "Copy did not work. Select the text and copy it.");
    setTimeout(() => { label.textContent = old; }, 1600);
  });

  // Tabs
  $$("[data-tabs]").forEach((box, n) => {
    const panels = $$(":scope > .panel", box), list = $(".tablist", box);
    const pick = (i, focus) => {
      tabs.forEach((t, j) => { t.setAttribute("aria-selected", String(i === j)); t.tabIndex = i === j ? 0 : -1; panels[j].hidden = i !== j; });
      if (focus) tabs[i].focus();
    };
    const tabs = panels.map((p, i) => {
      const t = document.createElement("button");
      t.type = "button"; t.id = `tab${n}-${i}`; t.textContent = $(".ptitle", p).textContent;
      t.setAttribute("role", "tab");
      p.id ||= `panel${n}-${i}`;
      t.setAttribute("aria-controls", p.id);
      p.setAttribute("role", "tabpanel"); p.setAttribute("aria-labelledby", t.id);
      t.addEventListener("click", () => pick(i));
      t.addEventListener("keydown", (e) => {
        const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: panels.length - 1 }[e.key];
        if (to === undefined) return;
        e.preventDefault();
        pick((to + panels.length) % panels.length, true);
      });
      list.append(t);
      return t;
    });
    const fromHash = () => { const i = panels.findIndex((p) => "#" + p.id === location.hash); if (i >= 0) pick(i); return i >= 0; };
    if (!fromHash()) pick(0);
    addEventListener("hashchange", fromHash);
  });

  // 600 dots. The page starts with the cut-off on.
  $$(".dots").forEach((d) => {
    const b = $("button", d), out = $(".state", d), kept = out.textContent;
    b.addEventListener("click", () => {
      const on = d.classList.toggle("kept");
      b.textContent = on ? "Show with no cut-off" : "Show the 0.9 cut-off";
      out.textContent = on ? kept : "Shown with no cut-off. All 600 are answered.";
    });
  });

  // Pictures that move once when they come into view, and can be replayed
  const seen = "IntersectionObserver" in window && new IntersectionObserver((es) => es.forEach((e) => {
    if (e.isIntersecting) { e.target.classList.add("play"); seen.unobserve(e.target); }
  }), { threshold: .4 });
  if (seen) $$("[data-play]").forEach((el) => seen.observe(el));
  $$("[data-replay]").forEach((b) => b.addEventListener("click", () => {
    const el = $(b.dataset.replay);
    el.classList.remove("play"); void el.offsetWidth; el.classList.add("play");
  }));

  // Model chooser
  const form = $("#chooser");
  if (form) {
    const R = JSON.parse($("#chooser-data").textContent), out = $("output", form);
    const show = () => {
      const v = Object.fromEntries(new FormData(form));
      let k = "server";
      if (v.input === "sensors") k = v.change === "no" ? "pico" : "nano-robot";
      else if (v.input === "both") k = "nano-robot";
      else if (v.input === "text") k = v.place === "chip" ? "nano-general" : "text-computer";
      const r = R[k], name = document.createElement("b"), why = document.createElement("p"), go = document.createElement("a");
      name.textContent = r.name; why.textContent = r.why; go.textContent = r.go; go.href = r.href;
      out.replaceChildren(name, why, go);
    };
    form.addEventListener("change", show);
    form.addEventListener("submit", (e) => e.preventDefault());
    show();
  }
})();
