/* sparrow-nano-general and sparrow-nano-robot in the browser. No dependencies, no server.
 *
 *   import { SparrowModel } from "./sparrow.js";
 *   const model = await SparrowModel.load("sparrow-nano-general-v1.1.bin");
 *   model.ask("I was charged twice", { type: "choice", instructions: "Which tool fits this request?",
 *                                      options: [["flights", "search and book flights"], ["refunds", "refund a payment"]] });
 *
 * A port of python/sparrow_decider/{static,wordpiece}.py from the open source package (Apache-2.0).
 * Base embeddings: potion-base-8M / Model2Vec, MinishLab (MIT). See NOTICE in the repository.
 * _build/parity.py compares every answer with the Python package.
 */

const KINDS = { noul: 0, choice: 1, score: 2 };
const YES_NO = [["false", "the statement does not hold for this state"], ["true", "the statement holds for this state"]];

const DROP = /[\p{C}\uFFFD]/u;                     // control, format and unassigned characters
const SPACE = /[\t\n\r\p{Zs}]/u;
const MARKS = /\p{Mn}/gu;
const PUNCT = /[!-/:-@[-`{-~\p{P}]/u;
const CJK = /[\u4E00-\u9FFF\u3400-\u4DBF\u{20000}-\u{2A6DF}\u{2A700}-\u{2B73F}\u{2B740}-\u{2B81F}\u{2B820}-\u{2CEAF}\uF900-\uFAFF\u{2F800}-\u{2FA1F}]/u;
const PLAIN = /^[ -~]*$/;

export function normalize(text) {
  if (PLAIN.test(text)) return text.toLowerCase();
  let out = "";
  for (const ch of text) {
    if (SPACE.test(ch)) out += " ";
    else if (DROP.test(ch)) continue;
    else out += CJK.test(ch) ? ` ${ch} ` : ch;
  }
  return out.toLowerCase().normalize("NFD").replace(MARKS, "");
}

export function pretokenize(text) {
  const words = [];
  let cur = "";
  for (const ch of text) {
    const gap = ch === " " || ch === "\u2028" || ch === "\u2029";
    if (gap || PUNCT.test(ch)) {
      if (cur) words.push(cur);
      cur = "";
      if (!gap) words.push(ch);
    } else cur += ch;
  }
  if (cur) words.push(cur);
  return words;
}

class WordPiece {
  constructor(pieces) {
    this.ids = new Map(pieces.map((p, i) => [p, i]));
    this.unk = this.ids.get("[UNK]");
  }

  word(word) {
    const ch = Array.from(word), out = [];
    if (ch.length > 100) return [this.unk];
    for (let start = 0; start < ch.length;) {
      let end = ch.length, id;
      for (; end > start; end--) {
        id = this.ids.get((start ? "##" : "") + ch.slice(start, end).join(""));
        if (id !== undefined) break;
      }
      if (id === undefined) return [this.unk];
      out.push(id);
      start = end;
    }
    return out;
  }

  encode(text, max) {
    const ids = [];
    for (const w of pretokenize(normalize(text))) {
      for (const id of this.word(w)) ids.push(id);
      if (ids.length >= max) break;
    }
    return ids.slice(0, max);
  }
}

// Readings such as "battery: 6%", for models that pair a number with its name (nano-robot).
const LINES = /\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/;
const PAIR = /([A-Za-z][A-Za-z0-9_ .\-]{0,40}?)\s*[:=]\s*(-?\d+(?:\.\d+)?)\s*(%?)/g;
const clip = (x) => Math.max(-1, Math.min(1, x));

/** [[name, start of the line, number], ...], at most 16. */
export function readings(text) {
  const out = [];
  for (const line of text.split(LINES)) {
    const head = line.split(":", 1)[0].trim();
    for (const m of line.matchAll(PAIR)) {
      const key = m[1].trim();
      out.push([key, head && head !== key ? head : key, Number(m[2])]);
      if (out.length === 16) return out;
    }
  }
  return out;
}

// The same approximation as the Python runtime (Abramowitz and Stegun 7.1.26).
function gelu(x) {
  const z = x / Math.SQRT2, a = Math.abs(z), t = 1 / (1 + 0.3275911 * a);
  const e = 1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-a * a);
  return 0.5 * x * (1 + Math.sign(z) * e);
}

function softmax(xs) {
  const top = Math.max(...xs), e = xs.map((x) => Math.exp(x - top)), sum = e.reduce((a, b) => a + b);
  return e.map((x) => x / sum);
}

function unit(v) {
  let s = 0;
  for (const x of v) s += x * x;
  s = Math.max(Math.sqrt(s), 1e-12);
  for (let j = 0; j < v.length; j++) v[j] /= s;
  return v;
}

export class SparrowModel {
  constructor(buffer) {
    const dv = new DataView(buffer);
    if (buffer.byteLength < 12 || dv.getUint32(0) !== 0x53504457 || dv.getUint32(4, true) !== 1) {
      throw new Error("This is not a Sparrow browser model file.");
    }
    const n = dv.getUint32(8, true), base = 12 + n;
    this.info = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 12, n)));
    const view = { i8: Int8Array, f32: Float32Array, utf8: Uint8Array };
    this.w = {};
    for (const [k, t] of Object.entries(this.info.tensors)) {
      if (base + t.offset + t.bytes > buffer.byteLength) throw new Error("The model file is incomplete. Load the page again.");
      const T = view[t.type];
      this.w[k] = new T(buffer, base + t.offset, t.bytes / T.BYTES_PER_ELEMENT);
    }
    this.name = this.info.name;
    this.dim = this.info.dim;
    this.maxLen = this.info.max_len;
    this.tok = new WordPiece(new TextDecoder().decode(this.w.vocab).split("\n"));
  }

  /** Download the model once. onProgress(bytesSoFar) is optional. */
  static async load(url, onProgress) {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`The model file did not load (HTTP ${r.status}).`);
    if (!onProgress || !r.body) return new SparrowModel(await r.arrayBuffer());
    const parts = [], reader = r.body.getReader();
    let n = 0;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      parts.push(value);
      onProgress(n += value.length);
    }
    const all = new Uint8Array(n);
    let at = 0;
    for (const p of parts) { all.set(p, at); at += p.length; }
    return new SparrowModel(all.buffer);
  }

  #pool(text) {
    const D = this.dim, q = this.w["emb.weight.q8"], scale = this.w["emb.weight.scale"];
    let ids = this.tok.encode(text, this.maxLen);
    if (!ids.length) ids = [0];
    const v = new Float64Array(D);
    for (const id of ids) {
      const s = scale[id] / ids.length, at = id * D;
      for (let j = 0; j < D; j++) v[j] += q[at + j] * s;
    }
    return v;
  }

  #layer(name, x) {
    const q = this.w[`${name}.weight.q8`], scale = this.w[`${name}.weight.scale`], bias = this.w[`${name}.bias`];
    const out = new Float64Array(bias.length);
    for (let i = 0, at = 0; i < out.length; i++, at += x.length) {
      let s = 0;
      for (let j = 0; j < x.length; j++) s += q[at + j] * x[j];
      out[i] = s * scale[i] + bias[i];
    }
    return out;
  }

  /** For each option: the readings as one vector, and the readings weighted by how well their line fits the option. */
  #pairs(state, os) {
    const D = this.dim, none = new Float64Array(D), pairs = readings(state);
    if (!pairs.length) return os.map(() => [none, none]);
    const vecs = pairs.map(([key, , v]) => {
      const g = this.#layer("g", [clip(v / 100), Math.sign(v) * Math.log1p(Math.abs(v)) / 5, Math.abs(v) > 0 && Math.abs(v) < 1 ? 1 : 0, clip(v / 10)]);
      return unit(this.#pool(key)).map((x, j) => x * Math.tanh(g[j]));
    });
    const lines = pairs.map(([, line]) => unit(this.#pool(line)));
    const mix = (weights) => { const out = new Float64Array(D); vecs.forEach((v, i) => { for (let j = 0; j < D; j++) out[j] += weights[i] * v[j]; }); return out; };
    const all = mix(vecs.map(() => 1 / vecs.length));
    return os.map((o) => [all, mix(softmax(lines.map((l) => this.w.tau[0] * l.reduce((t, x, j) => t + x * o[j], 0))))]);
  }

  /** Probabilities in option order. kind: noul (yes/no), choice or score. opts: [[name, description], ...] */
  probs(state, instructions, kind, opts) {
    const D = this.dim, kw = this.w["kind.weight.q8"], ks = this.w["kind.weight.scale"][KINDS[kind]], at = KINDS[kind] * D;
    const s = unit(this.#pool(state));
    const q = unit(this.#pool(instructions).map((x, j) => x + kw[at + j] * ks));
    const os = opts.map(([name, desc]) => unit(this.#pool(`${name} ${desc || ""}`)));
    const mean = new Float64Array(D);
    for (const o of os) for (let j = 0; j < D; j++) mean[j] += o[j] / os.length;
    const temp = this.info.temperature_by_kind[kind] ?? 1;
    const pairs = this.info.kv ? this.#pairs(state, os) : null;
    const logits = os.map((o, i) => {
      const f = new Float64Array((pairs ? 10 : 6) * D);
      for (let j = 0; j < D; j++) {
        f[j] = o[j];
        f[D + j] = s[j] * o[j];
        f[2 * D + j] = q[j] * o[j];
        f[3 * D + j] = s[j] * q[j] * o[j];
        f[4 * D + j] = o[j] - mean[j];
        f[5 * D + j] = (s[j] - mean[j]) * o[j];
        if (pairs) {
          const [all, own] = pairs[i];
          f[6 * D + j] = all[j] * o[j];
          f[7 * D + j] = all[j] * q[j] * o[j];
          f[8 * D + j] = own[j];
          f[9 * D + j] = own[j] * q[j];
        }
      }
      const h = this.#layer("mlp.2", this.#layer("mlp.0", f).map(gelu)).map(gelu);
      return this.#layer("mlp.4", h)[0] / temp;
    });
    return softmax(logits);
  }

  /** question: { type, instructions, options }. A yes/no (noul) question needs no options.
   *  Returns { type, best, probability, options: [{ name, p }], truncated }. */
  ask(state, question) {
    const { type, instructions } = question;
    if (!(type in KINDS)) throw new Error("The question type must be noul, choice or score.");
    if (typeof state !== "string") throw new Error("The message must be text.");
    if (!instructions || !instructions.trim()) throw new Error("Write a question.");
    const opts = type === "noul" ? question.options || YES_NO : question.options || [];
    if (opts.length < 2) throw new Error("Give at least two answers.");
    if (new Set(opts.map((o) => o[0])).size !== opts.length) throw new Error("Two answers have the same name.");
    const p = this.probs(state, instructions, type, opts);
    const i = p.indexOf(Math.max(...p));
    return { type, best: opts[i][0], probability: p[i], options: opts.map((o, k) => ({ name: o[0], p: p[k] })),
             truncated: this.tok.encode(state, this.maxLen + 1).length > this.maxLen };
  }

  /** Average time of one answer here and now, text to probabilities, from repeated runs. */
  time(state, question, budgetMs = 40) {
    const opts = question.type === "noul" ? question.options || YES_NO : question.options;
    const start = performance.now();
    let runs = 0, spent = 0;
    do { this.probs(state, question.instructions, question.type, opts); runs++; spent = performance.now() - start; }
    while (spent < budgetMs && runs < 5000);
    return { ms: spent / runs, runs };
  }
}
