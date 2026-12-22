import { readFileSync } from "node:fs";
import { compare, available } from "../calc.js";
const data = JSON.parse(readFileSync(new URL("../calc-data.json", import.meta.url), "utf8"));
const { rows, dates } = JSON.parse(readFileSync(process.argv[2], "utf8"));
process.stdout.write(JSON.stringify({
  rows: rows.map((c) => compare({ ...c, model: c.price ?? data.models.find((m) => m.id === c.model) }, data)),
  offered: dates.map((d) => available(data.models, d).map((m) => m.id)),
}));
