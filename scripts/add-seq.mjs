// Assign each coin a chronological slot number (`seq`) within its world, oldest
// -> newest, after fetch-data.mjs has written public/collection.json. This is the
// physical case order and the site's display order. It is derived from the coin
// dates, so acquiring a wishlist coin drops it into its date slot with no
// renumbering. Runs in the predev / prebuild chain, after the R2 fetch.
import { readFile, writeFile } from "node:fs/promises";

const FILE = "public/collection.json";

// Sort key = start year, BC negative. Prefer the explicit dateSort when present.
function sortKey(c) {
  if (c.dateSort != null) return c.dateSort;
  const s = (c.date || "").trim();
  const bc = /BC/i.test(s);
  const cen = s.match(/(\d+)\s*(?:st|nd|rd|th)\s*century/i);
  if (cen) {
    const base = (Number(cen[1]) - 1) * 100 + 50;
    return bc ? -base : base;
  }
  const m = s.match(/\d{1,4}/);
  if (!m) return 99999; // undateable -> sorts last within its world
  const y = Number(m[0]);
  return bc ? -y : y;
}

const data = JSON.parse(await readFile(FILE, "utf8"));
let total = 0;
for (const w of data.worlds) {
  const coins = [...(w.coins || [])].sort(
    (a, b) => sortKey(a) - sortKey(b) || (a.order ?? 0) - (b.order ?? 0),
  );
  coins.forEach((c, i) => {
    c.seq = i + 1;
  });
  w.coins = coins; // store the array in chronological order too (for the API/bots)
  total += coins.length;
}
await writeFile(FILE, `${JSON.stringify(data)}\n`, "utf8");
console.log(`✓ assigned chronological seq to ${total} coins across ${data.worlds.length} worlds`);
