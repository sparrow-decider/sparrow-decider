/* The cost calculator. The reader types the share of calls Sparrow answers; no value is suggested.
 *
 *   <link rel="stylesheet" href="assets/demo/demo.css">
 *   <div id="cost">...what readers see without scripts...</div>
 *   <script type="module">
 *     import { mountCalculator } from "./assets/demo/calculator.js";
 *     mountCalculator(document.getElementById("cost"));
 *   </script>
 *
 * If demo.js is on the same page, the time it measures fills "Sparrow, time per question".
 */
import { available, compare } from "./calc.js";
import { h } from "./ui.js";

const usd = (n) => `${n.toLocaleString("en-US", { maximumFractionDigits: n > 0 && n < 100 ? 2 : 0 })} USD`;
const num = (n, d = 0) => n.toLocaleString("en-US", { maximumFractionDigits: d });
const price = (n) => n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 4 });
const ms = (n) => `${n < 10 ? num(n, 2) : num(n)} ms`;
const link = (url, text) => h("a", { href: url, rel: "noopener" }, text);

export async function mountCalculator(root, { today = new Date().toISOString().slice(0, 10) } = {}) {
  let data;
  try {
    const get = async (f) => { const r = await fetch(new URL(f, import.meta.url)); if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); };
    data = await get("calc-data.json");
  } catch (e) {
    root.append(h("p", { class: "spd-error", role: "alert" }, `The calculator could not load its price list. Load the page again. (${e.message})`));
    return;
  }
  const D = data.defaults, uid = "spc" + Math.random().toString(36).slice(2, 7);
  let measured = null;

  function field(key, text, value, { hint = "", min = 0, max = 1e12, whole = false, blank = false } = {}) {
    const id = uid + key, input = h("input", { id, type: "text", inputmode: "decimal", autocomplete: "off", value, "aria-describedby": id + "h" });
    const err = h("span", { class: "spd-error" });
    const el = h("div", { class: "spd-field" }, h("label", { for: id }, text), input, h("span", { class: "spd-small", id: id + "h" }, hint, " ", err));
    return { el, input, text, get() {
      const raw = input.value.replace(/[,\s_]/g, "");
      const n = raw === "" ? NaN : Number(raw);
      const ok = (blank && raw === "") || (Number.isFinite(n) && n >= min && n <= max && (!whole || Number.isInteger(n)));
      err.textContent = ok ? "" : `Enter ${whole ? "a whole number" : "a number"} from ${num(min)} to ${num(max)}${max >= 1e6 ? ", for example 1000000 or 1,000,000" : ""}.`;
      input.setAttribute("aria-invalid", String(!ok));
      return ok ? (raw === "" ? null : n) : undefined;
    } };
  }

  // ---- inputs
  const models = available(data.models, today);
  const select = h("select", { id: uid + "m" }, ...models.map((m) => h("option", { value: m.id }, m.name)), h("option", { value: "other" }, "Other: enter its price"));
  select.value = models.some((m) => m.id === D.model) ? D.model : models[0].id;
  const priceNote = h("span", { class: "spd-small" });
  const f = {
    pin: field("pi", "Price per million tokens in, USD", "1.00", { max: 1e4 }),
    pout: field("po", "Price per million tokens out, USD", "5.00", { max: 1e4 }),
    requests: field("r", "Messages a month", num(D.requests_per_month), { min: 1 }),
    share: field("sh", "Share of calls Sparrow answers, in percent", "", { max: 100, hint: "From a test on your own messages. With several questions in one call, count a call only when Sparrow is sure of every answer." }),
    stateTokens: field("s", "Tokens in one message", num(D.state_tokens), { max: 1e6, hint: "With one question, 500 tokens in per call. A placeholder; use your own logs." }),
    questions: field("q", "Questions about each message", num(D.questions_per_request), { min: 1, max: 100, whole: true }),
    questionTokens: field("qt", "Tokens in one question", num(D.question_tokens), { min: 1, max: 1e5 }),
    outTokens: field("o", "Tokens out per question", num(D.output_tokens_per_question), { max: 1e5, hint: "Add reasoning tokens. They are billed as output." }),
    llmMs: field("lm", "Your LLM, typical time per call in ms", "", { blank: true, max: 1e7, hint: "From your logs. Optional." }),
    sparrowMs: field("sm", "Sparrow, time per question in ms", "", { blank: true, max: 1e7, hint: "Use your server's time if you have it. The demo on the home page shows the time in your browser; type it here." }),
    cpuMonth: field("c", "Your CPU cost for Sparrow, USD a month", "0", { hint: "0 if it runs on a machine you already have." }),
    setupHours: field("h", "Your hours to set it up and test it", "0", { max: 1e5, hint: `Counted at ${data.developer_hour.usd} USD an hour, from US median developer pay.` }),
  };
  const custom = h("div", { class: "spd-pair" }, f.pin.el, f.pout.el);
  const howBox = h("fieldset", { class: "spd-kinds" }, h("legend", {}, "How you ask today"),
    ...[["together", "All questions in one call"], ["separate", "One call per question"]].map(([v, t]) =>
      h("label", { class: "spd-radio" }, h("input", { type: "radio", name: uid + "hw", value: v, ...(v === "together" ? { checked: "" } : {}) }), h("span", {}, t))));
  const ownBox = h("fieldset", { class: "spd-kinds" }, h("legend", {}, "Does this have to run on a device, or inside your own systems?"),
    ...[["no", "No"], ["yes", "Yes"]].map(([v, t]) =>
      h("label", { class: "spd-radio" }, h("input", { type: "radio", name: uid + "ow", value: v, ...(v === "no" ? { checked: "" } : {}) }), h("span", {}, t))));
  const more = h("details", { class: "spd-details" }, h("summary", {}, "Times and your own costs"), h("div", { class: "spd-pair" }, f.llmMs.el, f.sparrowMs.el), h("div", { class: "spd-pair" }, f.cpuMonth.el, f.setupHours.el));
  const form = h("form", { class: "spd-form", novalidate: "" }, ownBox,
    h("div", { class: "spd-field" }, h("label", { for: uid + "m" }, "LLM you call today"), select, priceNote), custom,
    h("div", { class: "spd-pair" }, f.requests.el, f.questions.el), howBox,
    f.share.el,
    f.stateTokens.el, h("div", { class: "spd-pair" }, f.questionTokens.el, f.outTokens.el),
    more);

  // ---- output
  const verdict = h("div", { class: "spd-verdict", "aria-live": "polite" });
  const bills = h("div", { class: "spd-bills" }), times = h("table", { class: "spd-table" }), sums = h("ul", { class: "spd-sums" });
  const timeBox = h("section", { class: "spd-stack" }, h("h3", {}, "Time to answer one message"), times);
  const out = h("div", { class: "spd-result" }, verdict, h("h3", {}, "Cost for a year"), bills, timeBox,
    h("details", { class: "spd-details", open: "" }, h("summary", {}, "How this is worked out"), sums));
  root.classList.add("spd", "spd-calc");
  root.replaceChildren(form, out, h("p", { class: "spd-limits" }, "Estimate. Leaves out the cost of wrong answers, and your CPU and your time unless you enter them. Accuracy was not compared: test every option on your own examples. ",
    `List prices checked ${data.checked}, without discounts, caching or batch rates. Token counts differ between vendors.`));

  function bar(name, value, most, own, extra = "") {
    const fill = h("i", { class: own ? "spd-own" : "" });
    fill.style.width = `${most > 0 ? Math.max(value / most * 100, value > 0 ? 0.5 : 0) : 0}%`;
    return h("div", { class: "spd-bill" }, h("span", {}, name), h("b", {}, usd(value)), h("div", { class: "spd-bar", "aria-hidden": "true" }, fill), ...(extra ? [h("span", { class: "spd-small" }, extra)] : []));
  }

  function words(r, x, name) {
    const place = "The reason to choose Sparrow is a decision that must happen on the device or inside your own systems.";
    const extra = r.cpu + r.setup === 0 ? ", plus your CPU and setup time, which you have not entered" : "";
    if (r.code === "too_long") return ["Stay with what you have for this job.", `The open source nano model reads only the first ${data.max_state_tokens} tokens of a message. Yours are longer.`];
    if (r.code === "own") return ["Sparrow can run where you need it. Test whether it is accurate enough.", "The open source models are free, and they run on a device or on a server you control.",
      "A hosted LLM or decision API does not meet your rule. Send the cases Sparrow is unsure about to a person, or to an LLM you run yourself. The bills below are for comparison only."];
    if (r.code === "free") return ["Stay with what you have.", "At the numbers you entered your LLM costs nothing, so there is no bill to reduce."];
    if (r.code === "no_saving") return ["Stay with what you have.", r.taken === 0 ? "At a share of 0% Sparrow takes nothing off your bill."
      : `Sparrow would take ${usd(r.taken)} off your LLM bill in a year, and your own costs come to ${usd(r.cpu + r.setup)}.`];
    if (r.code === "small_bill") return ["Stay with what you have, if cost is the only reason.",
      `Your whole bill is ${usd(r.bill)} a year. That is less than one working week of a developer (${usd(r.small)}).`, place];
    if (r.code === "hosted") return ["A hosted decision API costs less than either.", place,
      `If you do not need that, staying with ${name} is reasonable: at the share you entered Sparrow takes off ${usd(r.taken)} a year, about ${num(Math.max(1, r.hours))} hours of a developer's time.`];
    return [`At the share you entered, Sparrow in front of ${name} comes to less.`, `${usd(r.after)} a year${extra}, against ${usd(r.bill)}.`, ...(r.hosted.year < r.bill ? [`A hosted decision API for everything would be ${usd(r.hosted.year)}. Its accuracy was not compared.`] : []),
      "This is arithmetic on your numbers, not a result of ours. Count the mistakes on your own examples too."];
  }

  function draw() {
    const other = select.value === "other";
    custom.hidden = !other;
    const v = Object.fromEntries(Object.entries(f).map(([k, g]) => [k, !other && (k === "pin" || k === "pout") ? null : g.get()]));
    howBox.hidden = !(v.questions > 1);
    const model = other ? { name: "your model", input_per_1m: v.pin, output_per_1m: v.pout } : models.find((m) => m.id === select.value);
    priceNote.replaceChildren(...(other ? [] : [`${price(model.input_per_1m)} USD in and ${price(model.output_per_1m)} USD out per million tokens. `, link(model.source_url, `${model.vendor} price page`), `, checked ${data.checked}.`,
      ...(model.price_change && model.price_change.effective > today ? [` From ${model.price_change.effective}: ${price(model.price_change.input_per_1m)} in, ${price(model.price_change.output_per_1m)} out. Applied by month.`] : []),
      ...(model.shutdown_date ? [` The vendor shuts this model down on ${model.shutdown_date}.`] : [])]));
    const empty = f.share.input.value.trim() === "";
    for (const e of out.children) if (e !== verdict) e.hidden = empty;
    if (empty) {
      f.share.input.removeAttribute("aria-invalid");
      f.share.el.querySelector(".spd-error").textContent = "";
      verdict.className = "spd-verdict";
      verdict.replaceChildren(h("p", { class: "spd-headline" }, "Enter the share of calls Sparrow answers."), h("p", {}, "We do not suggest a number. Test Sparrow on your own messages, choose a cut-off, and count how many it answers and how many of those are right."));
      return;
    }
    const bad = Object.values(v).some((n) => n === undefined);
    out.classList.toggle("spd-stale", bad);
    if (bad) {
      const wrong = Object.entries(f).filter(([k]) => v[k] === undefined).map(([, g]) => g);
      if (wrong.some((g) => more.contains(g.el))) more.open = true;
      verdict.replaceChildren(h("p", {}, `Correct this to see the result: ${wrong.map((g) => g.text).join("; ")}.`));
      return;
    }

    const reference = data.latency_ms[model.id] ?? null;
    const x = { ...v, model, today, own: ownBox.querySelector("input:checked").value === "yes", share: v.share / 100, separate: v.questions > 1 && howBox.querySelector("input:checked").value === "separate",
      llmMs: v.llmMs ?? reference, sparrowMs: v.sparrowMs ?? measured };
    const r = compare(x, data), name = model.name;
    const [first, ...rest] = words(r, x, name);
    if (r.stay && r.code !== "small_bill" && r.hosted.year < r.bill) rest.push(`If you only want a lower bill, a hosted decision API for all of it is ${usd(r.hosted.year)} a year at the lowest list price we found. Its accuracy was not compared.`);
    if (r.together !== null && r.together < r.bill) rest.push(`Try this first: put all ${x.questions} questions in one call to ${name}. That alone makes the bill ${usd(r.together)}.`);
    verdict.className = "spd-verdict" + (r.stay ? " spd-stay" : "");
    verdict.replaceChildren(h("p", { class: "spd-headline" }, first), ...rest.map((t) => h("p", {}, t)));

    const most = Math.max(r.bill, r.after, r.hosted.year);
    bills.replaceChildren(
      bar(`${name}, all calls`, r.bill, most, false),
      bar(`Sparrow in front, ${name} for the rest`, r.after, most, true, `${usd(r.taken)} taken off at the share you entered.` + (r.cpu + r.setup > 0 ? ` Includes ${usd(r.cpu + r.setup)} of your own costs.` : " Plus your CPU and setup time, not entered.")),
      bar("Hosted decision API, all calls", r.hosted.year, most, false, `${x.own ? "Does not meet your rule. " : ""}Accuracy not compared. ${r.hosted.model.name}, ${r.hosted.model.vendor}, the lowest list price we found.`));

    timeBox.hidden = v.llmMs === null && x.sparrowMs === null;      // nothing to show until a time is known
    const L = r.latency, known = (n, why) => (n === null ? why : ms(n));
    const source = v.llmMs !== null ? "From you." : reference ? `Our measurement: p50 of a classifier call over the network from our client, us-east-1, 740 prompts. Another task; use your logs.` : "";
    const tr = (a, b, c) => h("tr", {}, h("th", { scope: "row" }, a), h("td", {}, b), h("td", { class: "spd-small" }, c));
    times.replaceChildren(h("tbody", {},
      tr(name, known(L.llm, "Not known"), L.llm === null ? "Enter the time from your logs under Times and your own costs." : source),
      tr("Sparrow alone", known(L.sparrow, "Not measured yet"), L.sparrow === null ? "Enter a time under Times and your own costs." : v.sparrowMs !== null ? "From you." : "Measured in this browser just now, no network. Your server will differ."),
      tr("Sparrow in front, on average", known(L.average, "Needs both times"), "Every message takes Sparrow's time. The ones it passes on take your LLM's time as well, so those get slower.")));

    const day = (v.questions > 1 && !x.separate) ? `(${num(x.stateTokens)} + ${x.questions} x ${num(x.questionTokens)})` : `(${num(x.stateTokens)} + ${num(x.questionTokens)})`;
    const calls = x.separate ? `${x.questions} calls x ` : "";
    sums.replaceChildren(...[
      `Cost of a message = ${calls}${day} tokens in x price in + ${x.questions} x ${num(x.outTokens)} tokens out x price out, divided by 1,000,000.`,
      `${name} for a year = ${num(x.requests)} messages x 12 months x cost of a message = ${usd(r.bill)}. Prices that change during the year are applied by month.`,
      `Taken over = ${usd(r.bill)} x ${v.share}% = ${usd(r.taken)}.`,
      `With Sparrow = ${usd(r.bill)} - ${usd(r.taken)} + CPU ${usd(r.cpu)} + setup ${usd(r.setup)} = ${usd(r.after)}.`,
      `Average time = Sparrow's time x ${x.questions} question${x.questions > 1 ? "s" : ""} + ${100 - v.share}% x your LLM's time.`,
      `The advice says stay when there is no saving, when messages are over ${data.max_state_tokens} tokens, or when the whole bill is under ${data.small_bill_hours.value} hours of developer time. The ${data.small_bill_hours.value} hours is our judgement.`,
    ].map((t) => h("li", {}, t)), h("li", {}, "Hosted price: ", link(r.hosted.model.source_url, `${r.hosted.model.vendor} price page`), ". Developer pay: ", link(data.developer_hour.urls[0], "US Bureau of Labor Statistics"), ", with ", link(data.developer_hour.urls[1], "employer cost share"), "."));
  }

  root.addEventListener("input", draw);
  root.addEventListener("submit", (e) => e.preventDefault());
  document.addEventListener("sparrow:time", (e) => { measured = e.detail.ms; draw(); });
  draw();
}
