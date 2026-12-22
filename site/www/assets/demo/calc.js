/* The arithmetic behind the calculator. No page code here, so it can be tested alone.
 * _build/calc_test.py checks it against a separate Python version. */

/** First days of the 12 months that start after `today` (YYYY-MM-DD). */
export function yearFrom(today) {
  const [y, m] = today.split("-").map(Number);
  return Array.from({ length: 12 }, (_, i) => {
    const k = m + i;                                // m is 1-based, so this is next month
    return `${y + Math.floor(k / 12)}-${String(k % 12 + 1).padStart(2, "0")}-01`;
  });
}

/** List price in USD per million tokens [in, out] on a day. */
export function priceOn(model, day, prompt) {
  const p = model.price_change && day >= model.price_change.effective ? { ...model, ...model.price_change } : model;
  return prompt > (p.long_prompt_threshold_tokens ?? Infinity) ? [p.long_prompt_input_per_1m, p.long_prompt_output_per_1m]
    : [p.input_per_1m, p.output_per_1m];
}

export function requestCost(model, x, day) {
  const q = x.questions, calls = x.separate ? q : 1, prompt = x.stateTokens + x.questionTokens * (x.separate ? 1 : q);
  const [pin, pout] = priceOn(model, day, prompt);
  return (calls * prompt * pin + q * x.outTokens * pout) / 1e6;
}

export const yearCost = (model, x) => yearFrom(x.today).reduce((t, d) => t + requestCost(model, x, d), 0) * x.requests;

/** Models to offer: not those that shut down within 90 days. */
export function available(models, today) {
  const limit = new Date(Date.parse(today) + 90 * 864e5).toISOString().slice(0, 10);
  return models.filter((m) => !m.shutdown_date || m.shutdown_date > limit);
}

/** x: model, requests, stateTokens, questionTokens, questions, outTokens, separate, share, today,
 *     cpuMonth, setupHours, llmMs, sparrowMs (the last two may be null), own (it must run on a device or in your systems). */
export function compare(x, data) {
  const bill = yearCost(x.model, x), taken = bill * x.share;
  const cpu = x.cpuMonth * 12, setup = x.setupHours * data.developer_hour.usd;
  const after = bill - taken + cpu + setup;
  const together = x.separate && x.questions > 1 ? yearCost(x.model, { ...x, separate: false }) : null;
  const hosted = data.decision_apis.map((m) => ({ model: m, year: yearCost(m, { ...x, separate: false }) }))
    .reduce((a, b) => (b.year < a.year ? b : a));
  const net = bill - after, small = data.small_bill_hours.value * data.developer_hour.usd;
  const code = x.stateTokens > data.max_state_tokens ? "too_long" : x.own ? "own" : bill === 0 ? "free" : net <= 0 ? "no_saving" : bill < small ? "small_bill"
    : hosted.year < after ? "hosted" : "sparrow";
  const llm = x.llmMs, own = x.sparrowMs === null ? null : x.sparrowMs * x.questions;
  const llmTotal = llm === null ? null : llm * (x.separate ? x.questions : 1);
  return { bill, taken, cpu, setup, after, net, together, hosted, small, code, stay: ["too_long", "free", "no_saving", "small_bill"].includes(code),
    hours: taken / data.developer_hour.usd,
    latency: { llm: llmTotal, sparrow: own, average: llmTotal === null || own === null ? null : own + (1 - x.share) * llmTotal } };
}
