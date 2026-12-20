// 直前情報をリポジトリを通さずに配る試し（実験場・2026-12-03 けん「進めてよい」）。
// 置き場所：Pages Functions（functions/api/preview.js）から呼ぶ。
// 取得元は scripts/buildPreview.py と同じ boatraceopenapi/api v1（10分おきに更新されている）。
// 読者がページを開いたときに取りに行き、変換した答えを60秒だけ手元に置く。定時起動・鍵・リポジトリへの書き込みは使わない。
// 形は preview/YYYYMMDD.json と同じ（開催日・取得時刻・レース数・展示タイム有効数・展示タイム枠数・直前情報）。
// 取得元が落ちているときは 502 と空の答えを返す（ページを止めない）。

export const V1 = "https://raw.githubusercontent.com/boatraceopenapi/api/gh-pages/docs/v1/";
export const TTL = 60; // 秒
const DAY = /^20\d{6}$/;

export function jstToday(now = Date.now()) {
  const d = new Date(now + 9 * 3600 * 1000);
  return d.toISOString().slice(0, 10).replace(/-/g, "");
}

// buildPreview.py の to_previews と同じ並び・同じキー
export function toPreviews(data) {
  const rows = [];
  const st = ((data && data.programs) || {}).stadiums || {};
  for (const sn of Object.keys(st).sort((a, b) => +a - +b)) {
    const rmap = (st[sn] || {}).races || {};
    for (const rn of Object.keys(rmap).sort((a, b) => +a - +b)) {
      const pv = (rmap[rn] || {}).preview;
      if (!pv || pv.stadium_number == null || pv.race_number == null) continue;
      const row = { "場コード": String(+pv.stadium_number).padStart(2, "0"), "レース": (+pv.race_number) + "R" };
      for (const k of Object.keys(pv)) if (k !== "racers") row[k] = pv[k];
      const rs = pv.racers || {};
      row.racers = Object.keys(rs).sort((a, b) => +a - +b).map((en) => Object.assign({}, rs[en] || {}));
      rows.push(row);
    }
  }
  return rows;
}

export function build(data, hd, nowIso) {
  const rows = toPreviews(data);
  let slots = 0, filled = 0;
  for (const x of rows) for (const b of x.racers) { slots++; if (b.exhibition_time != null) filled++; }
  return { "開催日": hd, "取得時刻": nowIso, "レース数": rows.length, "展示タイム有効数": filled,
           "展示タイム枠数": slots, "取得元": "live", "直前情報": rows };
}

function json(body, status, maxAge) {
  return new Response(JSON.stringify(body), { status, headers: {
    "content-type": "application/json; charset=utf-8",
    "cache-control": maxAge ? "public, max-age=" + maxAge : "no-store",
    "x-robots-tag": "noindex" } });
}

export async function onLivePreview(context, deps = {}) {
  const f = deps.fetch || fetch;
  const cache = deps.cache !== undefined ? deps.cache : (typeof caches !== "undefined" ? caches.default : null);
  const url = new URL(context.request.url);
  if (context.request.method !== "GET") return json({ error: "GET only" }, 405, 0);
  const q = url.searchParams.get("d");
  const hd = q && DAY.test(q) ? q : jstToday(deps.now);
  const key = new Request(url.origin + "/api/preview?d=" + hd);
  if (cache) {
    try { const hit = await cache.match(key); if (hit) return hit; } catch (e) { /* 置き場が使えなくても続ける */ }
  }
  let data = null;
  try {
    const r = await f(V1 + hd.slice(0, 4) + "/" + hd + ".json", { cf: { cacheTtl: TTL, cacheEverything: true } });
    if (r.ok) data = await r.json();
  } catch (e) { data = null; }
  if (!data) return json({ "開催日": hd, "レース数": 0, "直前情報": [], error: "upstream" }, 502, 0);
  const res = json(build(data, hd, new Date(deps.now || Date.now()).toISOString()), 200, TTL);
  if (cache) {
    try { const p = cache.put(key, res.clone()); if (context.waitUntil) context.waitUntil(p); else await p; } catch (e) { /* 同上 */ }
  }
  return res;
}
