import { readFileSync } from "node:fs";
import { SparrowModel } from "../sparrow.js";
const f = readFileSync(new URL(`../${process.argv[3]}.bin`, import.meta.url));
const m = new SparrowModel(f.buffer.slice(f.byteOffset, f.byteOffset + f.byteLength));
const rows = JSON.parse(readFileSync(process.argv[2], "utf8")).map((c) => ({
  p: m.probs(c.state, c.q, c.kind, c.opts), ids: m.tok.encode(c.state, 512) }));
process.stdout.write(JSON.stringify({ node: process.version, unicode: process.versions.unicode, rows }));
