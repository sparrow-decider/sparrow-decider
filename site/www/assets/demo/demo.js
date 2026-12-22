/* The live demo. Runs sparrow-nano-general-v1.1 in this page, and sparrow-nano-robot-v1.2 for the robot example.
 *
 *   <link rel="stylesheet" href="assets/demo/demo.css">          after tokens.css
 *   <div id="try">...what readers see without scripts...</div>
 *   <script type="module">
 *     import { mountDemo } from "./assets/demo/demo.js";
 *     mountDemo(document.getElementById("try"));
 *   </script>
 *
 * Options: { openSetup: true } unfolds the question and answers on a wide screen. { showTime: true }. Set it to false to hide the time measured in the visitor's browser.
 * The only requests are one GET for each model file, after a press of Ask. Nothing typed is sent.
 */
import { SparrowModel } from "./sparrow.js";
import { h, copyButton } from "./ui.js";

const MODELS = {
  general: { name: "sparrow-nano-general-v1.1", mb: "2.4 MB", size: "The browser version of the 2.2 MB model is a 2.4 MB file." },
  robot: { name: "sparrow-nano-robot-v1.2", mb: "1.2 MB", size: "The robot model. The browser version of the 1.11 MB model is a 1.2 MB file." },
};
const READING = /^\s*[A-Za-z][A-Za-z_ .-]*[:=]\s*-?\d/m;     // a line such as "battery: 6%"
const MAX_TEXT = 2000, MAX_ANSWERS = 6;

const TOOLS = [["flights", "search and book flights"], ["refunds", "refund a payment"],
  ["weather", "forecasts for a city"], ["calendar", "create or move meetings"]];
const TEAMS = [["billing", "charges, invoices and refunds"], ["technical", "errors, crashes and bugs"],
  ["account", "login, password and profile"], ["sales", "plans, pricing and upgrades"]];
const TOOL_Q = "Which tool fits this request?";
const DOUBLE = "I was charged twice for order 1182, I want my money back";

const MOVES = [["continue", "keep driving toward the goal"], ["slow", "reduce speed and keep going"], ["stop", "halt immediately"],
  ["dock", "go back to the charging dock"], ["replan", "plan a new route"]];

// `p` holds the recorded result, shown before the model is loaded. _build/demo_test.py checks each one
// against the Python package.
export const PRESETS = [
  { chip: "Support ticket", state: "The app crashes when I upload a photo", type: "choice", q: "Which team should handle this ticket?",
    opts: TEAMS, p: [0.0025, 0.987, 0.0081, 0.0024] },
  { chip: "A miss", state: "I need to get to Delhi on Monday morning", type: "choice", q: TOOL_Q, opts: TOOLS, p: [0.1288, 0.0244, 0.1628, 0.684],
    note: "This is a wrong answer. The right one was flights. At a cut-off of 0.60 your code would have accepted this mistake." },
  { chip: "Refund", state: DOUBLE, type: "choice", q: TOOL_Q, opts: TOOLS, p: [0.0081, 0.9782, 0.0048, 0.0089] },
  { chip: "None fit", state: "Thanks, that is all for today", type: "choice", q: TOOL_Q, opts: TOOLS, p: [0.2813, 0.3633, 0.1618, 0.1937],
    note: "No answer in the list fits. The model cannot say so. It still has to pick one, so it gives a low probability." },
  { chip: "Yes or no, weak", state: DOUBLE, type: "noul", q: "Is the user upset?", opts: null, p: [0.664, 0.336],
    note: "Most people would say yes. On general yes/no judgement questions this model is near chance (74 public JevBench items). Use a larger model or an LLM for those." },
  { chip: "Robot", model: "robot", state: "battery: 6%\nfront_obstacle_m: 7.0\npath: clear", type: "choice", q: "What should the robot do next?", opts: MOVES,
    p: [0.0019, 0.0031, 0.00001, 0.9897, 0.0053],
    note: "Send every reading each time. If one is missing, this model can be wrong with a high probability." },
];

const BACK = "M18.58 36.9C19.94 21.41 29.32 9 43 9C50 9 54.5 13 55.7 18.6L61.5 21.6L54.9 24.2C54.89 24.27 54.88 24.34 54.87 24.42Q41.35 24.64 29.48 30.36Q24.11 32.95 18.58 36.9ZM43 17.2C43 18.8 44.3 20.1 45.9 20.1C47.5 20.1 48.8 18.8 48.8 17.2C48.8 15.6 47.5 14.3 45.9 14.3C44.3 14.3 43 15.6 43 17.2Z";
const BREAST = "M2.5 55 3.88 53.53Q17.83 39.09 30.7 32.89Q41.76 27.56 54.33 27.23C51.36 39.76 41.34 47.5 26.5 47.5Z";

export const show = (p) => (p > 0 && p < 0.005 ? "<0.01" : p.toFixed(2));
const LABEL = { false: "no", true: "yes" };
const label = (r, name) => (r.type === "noul" ? LABEL[name] : name);

/** Answers as birds on a wire. The picked one is in colour; every probability is printed. */
function wire(r, w, play) {
  const n = r.options.length, H = 190, size = n > 4 && w < 480 ? 11 : 14, slot = w / n;
  const y = (x) => 104 + 36 * (x / w) * (1 - x / w), fit = Math.max(4, Math.floor(slot / (size * 0.6)));
  const s = (tag, at, ...kids) => h("svg:" + tag, at, ...kids);
  const birds = r.options.flatMap(({ name, p }, i) => {
    const x = slot * (i + 0.5), live = name === r.best, k = live ? 1.5 : 0.85, text = label(r, name);
    return [
      s("g", { transform: `translate(${x - 33 * k} ${y(x) - 51.6 * k}) scale(${k})` },
        s("g", { class: "spd-bird" + (live ? " spd-live" : "") },
          s("path", { class: "spd-leg", d: "M30.5 46.5v5.2M36 45.5v6.2" }), s("path", { class: "spd-back", d: BACK }), s("path", { class: "spd-breast", d: BREAST }))),
      s("text", { class: live ? "spd-opt spd-live" : "spd-opt", x, y: y(x) + 28, "font-size": size }, s("title", {}, text),
        Array.from(text).length > fit ? Array.from(text).slice(0, fit - 2).join("") + ".." : text),
      s("text", { class: live ? "spd-p spd-live" : "spd-p", x, y: y(x) + 50, "font-size": size + 1 }, show(p)),
    ];
  });
  return s("svg", { class: "spd-wire" + (play ? " spd-play" : ""), viewBox: `0 0 ${w} ${H}`, width: w, height: H, role: "img",
    "aria-label": `Picked ${label(r, r.best)}. ` + r.options.map((o) => `${label(r, o.name)} ${show(o.p)}`).join(", ") },
  s("path", { class: "spd-line", d: `M0 104Q${w / 2} 122 ${w} 104` }), ...birds);
}

const py = (s) => JSON.stringify(s);              // a JSON string is also a valid Python string
const sh = (s) => `'${s.replace(/'/g, `'\\''`)}'`;

/** Code that gives the same answer with the released package. */
export function pythonCode(x, cut, r) {
  const yn = x.type === "noul";
  const crit = yn ? "" : `,\n    "criteria": {\n${x.opts.map(([n, d]) => `        ${py(n)}: ${py(d)},`).join("\n")}\n    }`;
  const read = yn
    ? `p_yes = answer["noul"]\nbest, p = ("yes", p_yes) if p_yes >= 0.5 else ("no", 1 - p_yes)`
    : `best = answer["choice"]\np = answer["probabilities"][best]`;
  return `from sparrow_decider import Decider

model = Decider.load("${MODELS[x.use].name}")
question = {
    "type": "${x.type}",
    "instructions": ${py(x.q)}${crit},
}
answer = model.ask(${py(x.state)}, {"q": question})["q"]
${read}
print(best, round(p, 2))
if p < ${cut.toFixed(2)}:
    print("Not sure enough: ask your LLM or a person")${r ? `\n# In this page: ${label(r, r.best).replace(/\s+/g, " ")} ${r.probability.toFixed(2)}` : ""}
`;
}

export function shellCode(x) {
  const names = x.type === "noul" ? [] : x.opts.map((o) => o[0]);
  if ([x.state, x.q].some((s) => s.startsWith("-")) || names.some((n) => n.includes("=") || n.startsWith("-"))) return null;
  return [`sparrow-decider ask ${sh(x.state)}`, `--${x.type} ${sh(x.q)}`,
    ...(x.type === "noul" ? [] : x.opts.map(([n, d]) => `-o ${sh(`${n}=${d}`)}`)),
    ...(x.use === "general" ? [] : [`--model ${MODELS[x.use].name}`])].join(" \\\n  ") + "\n";
}

export function mountDemo(root, { showTime = true, openSetup = true } = {}) {
  let use = "general", result = null, preset = PRESETS[0], timer = 0, clock = 0, lastBest = null;
  const loaded = {}, loading = {};
  const uid = "spd" + Math.random().toString(36).slice(2, 7), inForm = { form: uid + "f" };

  // ---- the form
  const state = h("textarea", { id: uid + "s", rows: 3, maxlength: MAX_TEXT, spellcheck: "false" });
  const question = h("input", { ...inForm, id: uid + "q", type: "text", maxlength: 300, autocomplete: "off" });
  const kind = (value, text) => h("label", { class: "spd-radio" }, h("input", { ...inForm, type: "radio", name: uid + "k", value }), h("span", {}, text));
  const kinds = h("fieldset", { class: "spd-kinds" }, h("legend", {}, "Kind of answer"), kind("choice", "Pick one from my list"), kind("noul", "Yes or no"));
  const rows = h("div", { class: "spd-rows" });
  const add = h("button", { type: "button", class: "spd-quiet" }, "Add an answer");
  const answers = h("fieldset", { class: "spd-answers" }, h("legend", {}, "Answers you accept"), rows, add);
  const ask = h("button", { type: "submit", class: "spd-main" }, "Ask");
  const reset = h("button", { type: "button", class: "spd-quiet" }, "Reset");
  const chips = PRESETS.map((p) => h("button", { type: "button", class: "spd-chip", "aria-pressed": "false", onclick: () => { choose(p); reveal(); } }, p.chip));
  const error = h("p", { class: "spd-error", role: "alert" });
  const size = h("span");
  const hintText = h("span"), hintGo = h("button", { type: "button", class: "spd-quiet", onclick: () => { use = use === "robot" ? "general" : "robot"; edited(); } });
  const hint = h("div", { class: "spd-hint" }, hintText, hintGo);
  const form = h("form", { class: "spd-form", id: uid + "f", novalidate: "" },
    h("div", { class: "spd-chips", role: "group", "aria-label": "Examples" }, ...chips),
    h("label", { for: uid + "s" }, "Message"), state, hint, error,
    h("div", { class: "spd-actions" }, ask, reset),
    h("p", { class: "spd-small" }, "Your text stays in this page. The model runs in your browser. ", size));
  // Folded on a phone, so that the answer sits right under the message.
  const setup = h("details", { class: "spd-details spd-setup", ...(openSetup && root.clientWidth >= 860 ? { open: "" } : {}) }, h("summary", {}, "Change the question and the answers"),
    h("div", { class: "spd-stack" }, h("label", { for: uid + "q" }, "Question"), question, kinds, answers));

  // ---- the result
  const status = h("p", { class: "spd-status" });
  const asked = h("p", { class: "spd-asked" });
  const stage = h("div", { class: "spd-stage" });
  const headline = h("p", { class: "spd-headline", "aria-live": "polite" });
  const cut = h("input", { id: uid + "c", type: "range", min: 0, max: 1, step: 0.01, value: 0.7 });
  const cutText = h("output", { for: uid + "c" });
  const mark = h("i", { class: "spd-mark", "aria-hidden": "true" });
  const next = h("p", { class: "spd-next", "aria-live": "polite" });
  const note = h("p", { class: "spd-note" });
  const time = h("p", { class: "spd-small spd-time" });
  const code = { python: h("code"), shell: h("code") };
  const shellPart = h("div", {}, h("p", { class: "spd-codename" }, "Or on the command line"), h("div", { class: "spd-code" }, h("pre", { tabindex: 0 }, code.shell), copyButton(() => code.shell.textContent)));
  const codeBox = h("details", { class: "spd-details" }, h("summary", {}, "Show the code for this question"),
    h("p", { class: "spd-codename" }, "Install"), h("div", { class: "spd-code" }, h("pre", { tabindex: 0 }, h("code", {}, "pip install sparrow-decider")), copyButton(() => "pip install sparrow-decider")),
    h("p", { class: "spd-codename" }, "Python"), h("div", { class: "spd-code" }, h("pre", { tabindex: 0 }, code.python), copyButton(() => code.python.textContent)), shellPart);
  const cutBox = h("div", { class: "spd-cut" }, h("label", { for: uid + "c" }, "Accept an answer at ", cutText, " or more"), h("div", { class: "spd-track" }, mark, cut), h("p", { class: "spd-small" }, "The dot is the probability of this answer."));
  const answer = h("div", { class: "spd-answer spd-stack" }, status, asked, stage, headline, next, note);
  const panel = h("div", { class: "spd-result" }, answer, cutBox, time, codeBox);
  const reveal = () => answer.scrollIntoView({ block: "nearest" });

  root.classList.add("spd", "spd-demo");
  root.replaceChildren(h("div", { class: "spd-cols" }, form, panel, setup),
    h("p", { class: "spd-limits" }, "This small model is made for picking from a short list on a familiar subject. It is weak on yes/no judgement and on subjects it was not trained for. Do not use it to approve risky actions. The examples are single cases, not a test of accuracy."));

  // ---- reading and writing the form
  const type = () => kinds.querySelector("input:checked").value;
  function row(name = "", desc = "") {
    const n = rows.children.length + 1;
    const el = h("div", { class: "spd-row" },
      h("input", { ...inForm, type: "text", class: "spd-name", value: name, maxlength: 60, placeholder: "answer", autocomplete: "off", "aria-label": `Answer ${n}` }),
      h("input", { ...inForm, type: "text", class: "spd-desc", value: desc, maxlength: 200, placeholder: "what it means", autocomplete: "off", "aria-label": `What answer ${n} means` }),
      h("button", { type: "button", class: "spd-x", "aria-label": `Remove answer ${n}`, onclick: () => { el.remove(); number(); edited(); add.focus(); } }, "Remove"));
    rows.append(el);
    number();
  }
  function number() {
    [...rows.children].forEach((r, i) => {
      const [a, b, x] = r.children;
      a.setAttribute("aria-label", `Answer ${i + 1}`);
      b.setAttribute("aria-label", `What answer ${i + 1} means`);
      x.setAttribute("aria-label", `Remove answer ${i + 1}`);
      x.disabled = rows.children.length <= 2;
    });
    add.disabled = rows.children.length >= MAX_ANSWERS;
  }
  function read() {
    const t = type();
    return { use, type: t, state: state.value, q: question.value.trim(), opts: t === "noul" ? null
      : [...rows.children].map((r) => [r.children[0].value.trim(), r.children[1].value.trim()]).filter((o) => o[0]) };
  }
  function problem(x) {
    if (!x.state.trim()) return "Write a message first.";
    if (!x.q) return "Write a question first.";
    if (x.opts && x.opts.length < 2) return "Give at least two answers to choose from.";
    if (x.opts && new Set(x.opts.map((o) => o[0])).size !== x.opts.length) return "Two answers have the same name. Rename one.";
    return "";
  }

  // ---- showing a result
  function paint(play) {
    const c = Number(cut.value), x = read();
    cutText.textContent = c.toFixed(2);
    asked.textContent = x.q;
    const now = MODELS[use], plain = x.state.trim() && !READING.test(x.state);
    ask.textContent = loaded[use] ? "Ask" : `Ask (loads ${now.mb} once)`;
    size.textContent = loaded[use] ? "" : now.size;
    hint.hidden = use === "robot" ? !plain : !READING.test(x.state);
    hintText.textContent = use === "robot" ? "You are using the robot model, and this message has no readings such as battery: 6%." : "This looks like a sensor reading. You are using the general text model, which does not pair numbers with their names.";
    hintGo.textContent = use === "robot" ? "Use the text model" : "Use the robot model";
    stage.classList.toggle("spd-empty", !result);
    cutBox.hidden = next.hidden = !result;
    if (result) {
      const name = label(result, result.best), p = result.probability, sure = p >= c;
      stage.replaceChildren(wire(result, Math.max(260, Math.round(stage.clientWidth || 480)), play));
      headline.replaceChildren(h("b", {}, name), " ", h("span", {}, show(p)));
      mark.style.left = `calc(${p} * (100% - 24px) + 12px)`;
      cut.setAttribute("aria-valuetext", `${c.toFixed(2)}. The top answer has ${show(p)}.`);
      next.className = "spd-next " + (sure ? "spd-sure" : "spd-unsure");
      next.textContent = sure ? `Your code acts on "${name}".` : "Not sure enough. Your code asks your LLM or a person.";
    } else {
      stage.replaceChildren(h("p", {}, "Press Ask to see the answer."));
      headline.replaceChildren();
    }
    note.textContent = (result && preset?.note) || "";
    if (result?.truncated) note.textContent = "The model read only the first 512 tokens of this message.";
    if (!problem(x)) {
      code.python.textContent = pythonCode(x, c, result);
      const s = shellCode(x);
      shellPart.hidden = !s;
      code.shell.textContent = s || "";
      codeBox.hidden = false;
    } else codeBox.hidden = true;
  }

  function run() {
    const x = read(), bad = problem(x);
    error.textContent = bad;
    clearTimeout(clock);
    time.textContent = "";
    if (bad) { result = null; status.textContent = ""; paint(); return; }
    const q = { type: x.type, instructions: x.q, options: x.opts || undefined };
    const model = loaded[use];
    result = model.ask(x.state, q);
    status.textContent = `Live answer from ${model.name}, in this browser`;
    paint(result.best !== lastBest);
    lastBest = result.best;
    if (showTime) {
      clock = setTimeout(() => {
        const t = model.time(x.state, q);
        const ms = t.ms < 0.1 ? t.ms.toFixed(3) : t.ms < 10 ? t.ms.toFixed(2) : t.ms.toFixed(0);
        time.textContent = `About ${ms} ms per answer in this browser, right now. Average of ${t.runs} repeat runs of this question; the download is not counted. It depends on your device and is not a benchmark.`;
        document.dispatchEvent(new CustomEvent("sparrow:time", { detail: { ms: t.ms, runs: t.runs } }));
      }, 600);
    }
  }

  function load(which) {
    const m = MODELS[which];
    loading[which] ||= (async () => {
      ask.disabled = true;
      status.textContent = `Loading the model, ${m.mb}`;
      try {
        loaded[which] = await SparrowModel.load(new URL(`${m.name}.bin`, import.meta.url), (n) => { status.textContent = `Loading the model, ${(n / 1e6).toFixed(1)} of ${m.mb}`; });
      } catch (e) {
        loading[which] = null;
        status.textContent = "";
        error.textContent = `The model could not be loaded, so there is no live answer. Check your connection and press Ask again, or run it on your computer: pip install sparrow-decider. (${e.message})`;
      }
      ask.disabled = false;
    })();
    return loading[which];
  }

  function edited() {
    preset = null;
    chips.forEach((c) => c.setAttribute("aria-pressed", "false"));
    error.textContent = "";
    clearTimeout(timer);
    clearTimeout(clock);
    if (loaded[use]) timer = setTimeout(run, 120);
    else { result = null; lastBest = null; status.textContent = ""; paint(); }
  }

  function choose(p) {
    clearTimeout(timer);
    preset = p;
    use = p.model || "general";
    chips.forEach((c, i) => c.setAttribute("aria-pressed", String(PRESETS[i] === p)));
    state.value = p.state;
    question.value = p.q;
    kinds.querySelector(`[value=${p.type}]`).checked = true;
    answers.hidden = p.type === "noul";
    rows.replaceChildren();
    (p.opts || TOOLS).forEach((o) => row(...o));
    lastBest = null;
    error.textContent = "";
    if (loaded[use]) return run();
    const names = p.opts ? p.opts.map((o) => o[0]) : ["false", "true"], i = p.p.indexOf(Math.max(...p.p));
    result = { type: p.type, best: names[i], probability: p.p[i], options: names.map((name, k) => ({ name, p: p.p[k] })) };
    status.textContent = `Recorded result from ${MODELS[use].name}. Press Ask to run it here.`;
    paint(true);
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const bad = problem(read());
    if (bad) { error.textContent = bad; return; }
    error.textContent = "";
    const which = use;
    if (!loaded[which]) await load(which);
    if (!loaded[which]) return;
    if (which === use) { lastBest = null; run(); }
    else paint();                                   // another example was picked while this model loaded
    reveal();
  });
  for (const part of [form, setup]) part.addEventListener("input", (e) => {
    if (e.target.type === "radio") answers.hidden = type() === "noul";
    edited();
  });
  add.addEventListener("click", () => { row(); edited(); rows.lastChild.firstChild.focus(); });
  reset.addEventListener("click", () => { cut.value = 0.7; choose(PRESETS[0]); });
  cut.addEventListener("input", () => paint(false));
  let width = 0;
  new ResizeObserver(() => { if (stage.clientWidth !== width) { width = stage.clientWidth; paint(false); } }).observe(stage);
  choose(PRESETS[0]);
}
