// A past cook as a file for a spreadsheet, in the unit that is shown. Where decimals have a comma, spreadsheets expect semicolons between the columns.
import { clock, comma, digits, goal, stamp, t, unit } from "./words.js";
import { sensors } from "./numbers.js";

// c: the cook. rows: its readings with Unix seconds. food: how it is called. The answer: {name, text}
export function table(c, rows, food) {
  const between = comma() ? ";" : ",", count = sensors(rows), said = new Map();
  // Text that begins like a formula must not become one, and what has a separator in it goes into quotes
  const cell = (v) => { const s = String(v ?? ""), safe = /^[=+@\t\r]|^-(?!\d)/.test(s) ? `'${s}` : s; return /[",;\n\r]/.test(safe) && !/^-?\d+[.,]\d+$/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe; };
  const note = (at, text) => { const row = rows.reduce((a, b) => (Math.abs(b[0] - at) < Math.abs(a[0] - at) ? b : a)); said.set(row, [...(said.get(row) ?? []), text]); };   // beside the reading that is nearest to it
  if (rows.length) {
    if (c.alert != null) note(rows[0][0], t("target.at", { goal: goal(c.alert) }));
    for (const m of c.marks ?? []) note(m.at, `${m.kind === "other" ? m.text || t("note") : t(`kind.${m.kind}`)} (${clock(m.at)})`);
    if (c.out) note(c.out, `${t("came_out")} (${clock(c.out)})`);
    for (const judged of [c.verdict && t(`verdict.${c.verdict}`), c.note]) if (judged) note(rows.at(-1)[0], judged);   // what it was like stands at the end
  }
  const head = [t("table.time"), t("table.seconds"), `${t("air")} (${unit()})`, ...Array.from({ length: count }, (_, i) => `${count > 1 ? t("sensor", { n: i + 1 }) : t("middle")} (${unit()})`), t("notes")];
  const lines = rows.map((r) => [stamp(r[0]), Math.round(r[0] - c.began), ...r.slice(1, 2 + count).map((v) => digits(v)), (said.get(r) ?? []).join("; ")]);
  return { name: `cook-${stamp(c.began).slice(0, 10)}-${food.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "-")}.csv`, text: `\ufeff${[head, ...lines].map((line) => line.map(cell).join(between)).join("\r\n")}\r\n` };   // the mark at the beginning tells Excel that it is UTF-8
}

// Gives the file to the person. The app on an iPhone shows no downloads, but it has the sheet to share. With a mouse a plain download is what people expect
export async function hand({ name, text }) {
  const file = new File([text], name, { type: "text/csv" });
  if (matchMedia("(any-pointer: coarse)").matches && navigator.canShare?.({ files: [file] })) try { await navigator.share({ files: [file] }); return true; } catch (error) { if (error.name === "AbortError") return false; }   // closed without choosing
  const link = document.createElement("a"), url = URL.createObjectURL(file); link.href = url; link.download = name; document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 60000); return true;
}
