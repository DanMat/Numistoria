// A thin Worker in front of the static site. The site itself is served straight
// from the built assets; this adds one thing a static asset can't: a JSON API of
// the whole collection with CORS enabled, so bots and scripts can pull the same
// data the site renders (a static /collection.json sends no CORS header, so a
// cross-origin fetch from a browser would be blocked).
//
//   GET /api/collection.json               -> the full bundle { generatedAt, stats, worlds[] }
//   GET /api/collection.json?status=owned  -> only owned coins (or ?status=wishlist)
//   GET /api/collection.json?flat=1        -> a flat array of coins, each tagged with its world
//
// /api/collection is an alias. Everything else falls through to the static site.

interface Env {
  ASSETS: { fetch: (req: Request | string | URL) => Promise<Response> };
}

const CORS: Record<string, string> = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "GET, OPTIONS",
  "access-control-allow-headers": "content-type",
};

// Short links for physical labels (QR codes): /w/01 .. /w/20 -> the world's page.
// Numbered by the collection's narrative order and FROZEN here, so a printed label
// keeps working even if the site's hash routing changes later. Kept separate from
// the live `order` field on purpose: reordering the site must not reassign a label.
const WORLD_BY_CODE: Record<string, string> = {
  "01": "coins-of-the-prophets",
  "02": "greek-city-states",
  "03": "alexander-the-hellenistic-age",
  "04": "the-celtic-world",
  "05": "the-silk-road-kingdoms",
  "06": "south-india-the-dravidian-dynasties",
  "07": "bible-coins",
  "08": "roman-world-of-the-bible",
  "09": "christian-roman-empire",
  "10": "the-kingdom-of-aksum",
  "11": "byzantium",
  "12": "the-viking-age-the-north",
  "13": "the-crusaders",
  "14": "the-renaissance",
  "15": "pieces-of-eight",
  "16": "british-empire",
  "17": "france",
  "18": "european-coins",
  "19": "historical-curiosities",
  "20": "fallen-empires",
};

// coin slug -> its world id, read once from the collection and cached per isolate,
// so the per-coin card QR (/c/<slug>) can resolve to the right deep-dive page.
let coinWorld: Record<string, string> | null = null;
async function coinWorldMap(env: Env, origin: string): Promise<Record<string, string>> {
  if (coinWorld) return coinWorld;
  const res = await env.ASSETS.fetch(new URL("/collection.json", origin));
  const data = (await res.json()) as { worlds?: { id: string; coins?: { id: string }[] }[] };
  const m: Record<string, string> = {};
  for (const w of data.worlds ?? []) for (const c of w.coins ?? []) m[c.id] = w.id;
  coinWorld = m;
  return m;
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    // Short label links: /w/01 (or /w/1, or /w/<slug>) -> /#/<slug>. 302 so the
    // target can change later without a hard browser cache pinning old labels.
    if (url.pathname.startsWith("/w/")) {
      const raw = url.pathname.slice(3).replace(/\/+$/, "");
      const code = /^\d+$/.test(raw) ? raw.padStart(2, "0") : raw;
      const slug =
        WORLD_BY_CODE[code] ??
        (Object.values(WORLD_BY_CODE).includes(raw) ? raw : undefined);
      return Response.redirect(slug ? `${url.origin}/#/${slug}` : `${url.origin}/`, 302);
    }

    // Short coin links for per-coin cards: /c/<coin-slug> -> /#/<world>/<coin-slug>.
    if (url.pathname.startsWith("/c/")) {
      const slug = url.pathname.slice(3).replace(/\/+$/, "");
      const world = (await coinWorldMap(env, url.origin))[slug];
      return Response.redirect(world ? `${url.origin}/#/${world}/${slug}` : `${url.origin}/`, 302);
    }

    if (url.pathname === "/api/collection.json" || url.pathname === "/api/collection") {
      if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
      if (request.method !== "GET") return json({ error: "method not allowed" }, 405);

      const status = url.searchParams.get("status");
      if (status !== null && status !== "owned" && status !== "wishlist") {
        return json({ error: "status must be 'owned' or 'wishlist'" }, 400);
      }
      const flat = url.searchParams.get("flat") === "1";

      const src = await env.ASSETS.fetch(new URL("/collection.json", url.origin));
      if (!src.ok) return json({ error: "collection bundle unavailable" }, 502);
      const data = (await src.json()) as Bundle;

      if (!status && !flat) return json(data);

      const worlds = (data.worlds ?? []).map((w) => ({
        ...w,
        coins: (w.coins ?? []).filter((c) => !status || c.status === status),
      }));
      const out = flat
        ? worlds.flatMap((w) =>
            w.coins.map((c) => ({ ...c, world: w.id, worldName: w.name })),
          )
        : { ...data, worlds };
      return json(out);
    }

    return env.ASSETS.fetch(request);
  },
};

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "public, max-age=300",
      ...CORS,
    },
  });
}

type Coin = { status?: string; [k: string]: unknown };
type World = { id: string; name: string; coins?: Coin[]; [k: string]: unknown };
type Bundle = { generatedAt?: string; stats?: unknown; worlds?: World[] };
