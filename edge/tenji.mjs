// 当日の展示（展示タイム・チルト・スタート展示・オリジナル展示）を、リポジトリを通さずに配る（2026-12-13 けん「展示取る方法は既にあるだろ」）。
// 取るのは PC の定時タスク（collectLive・オリ展の取得。どちらもけんが決めた PC の経路）。ここは受け取って配るだけで、公式にも BOATCAST にも取りに行かない。
// 受け口  POST /api/tenji   … PC だけ。中身への署名（x-dz-sig・Ed25519）を下の公開鍵で確かめる。1回に1レース
//          秘密鍵は PC の pushTenji.json だけにある。ここに置くのは公開鍵なので、公開リポジトリに書いてよい（2026-12-13）
// 配り口  GET  /live/tenji?h=YYYYMMDD&j=場2桁 … ページから。/live/ は人間確認の関門（_middleware.js）を通る
// 保存先は D1（DZ_DB）。買い目・確率・予想は扱わない。生の数字と、その時刻だけ。
import { json } from "./live.mjs";

export const TENJI_PUB = "d70d91544a1214971c67019265d0fd8ac102f88b17cddd452acd622a83d2f9a1";
const hexb = (h) => new Uint8Array((h.match(/../g) || []).map(x => parseInt(x, 16)));
export async function sigOk(txt, sigHex, pub = TENJI_PUB) {
  if (!/^[0-9a-f]{128}$/.test(sigHex || "")) return false;
  try {
    const k = await crypto.subtle.importKey("raw", hexb(pub), { name: "Ed25519" }, false, ["verify"]);
    return await crypto.subtle.verify({ name: "Ed25519" }, k, hexb(sigHex), new TextEncoder().encode(txt));
  } catch (e) { return false; }
}
export const TENJI_SCHEMA = "CREATE TABLE IF NOT EXISTS tenji (rid TEXT PRIMARY KEY, hj TEXT NOT NULL, v TEXT NOT NULL, t INTEGER NOT NULL)";
const RID = /^(0[1-9]|1\d|2[0-4])_(\d{8})_([1-9]|1[0-2])$/;
const num = (x, lo, hi) => { const n = typeof x === "string" ? parseFloat(x) : x; return Number.isFinite(n) && n >= lo && n <= hi ? Math.round(n * 100) / 100 : null; };
const six = (a, f) => { if (!Array.isArray(a) || a.length !== 6) return null; const v = a.map(f); return v.some(x => x !== null) ? v : null; };  // 6艇とも読めなければ無し

// 1レース分を検める。形の違う値は null にし、全部 null なら受け付けない
export function cleanTenji(b, now = Date.now()) {
  if (!b || typeof b !== "object") return null;
  const rid = String(b.rid || "");
  const m = RID.exec(rid); if (!m) return null;
  const out = { rid, t: Math.floor(Number(b.t) || now) };
  if (out.t > now + 600000 || out.t < now - 2 * 86400000) return null;
  out.ex = six(b.ex, x => num(x, 6.0, 7.6));          // 展示タイム（秒）
  out.tl = six(b.tl, x => num(x, -0.5, 3.0));         // チルト
  out.wt = six(b.wt, x => num(x, 40, 70));            // 体重（kg）
  // スタート展示：進入の順に {b:艇番, s:"0.12" | "F0.03" | "L"}
  if (Array.isArray(b.st) && b.st.length >= 1 && b.st.length <= 6) {
    const st = b.st.map(x => { const bb = parseInt(x && x.b, 10); const s = String((x && x.s) || "").trim().toUpperCase().replace(/^F\./, "F0.").replace(/^\./, "0.");
      return bb >= 1 && bb <= 6 && /^(F?0\.\d{2}|F?1\.\d{2}|L)$/.test(s) ? { b: bb, s } : null; });
    out.st = st.every(Boolean) && new Set(st.map(x => x.b)).size === st.length ? st : null;
  } else out.st = null;
  // オリジナル展示：項目名（最大3）と、項目ごとに6艇の値（秒）
  if (b.ori && Array.isArray(b.ori.h) && Array.isArray(b.ori.v) && b.ori.h.length >= 1 && b.ori.h.length <= 3 && b.ori.h.length === b.ori.v.length) {
    const h = b.ori.h.map(x => String(x).replace(/[\s　]/g, "").slice(0, 8));
    const v = b.ori.v.map(a => six(a, x => num(x, 3.0, 50.0)));
    out.ori = h.every(x => /^[぀-ヿ一-鿿]{1,8}$/.test(x)) && v.every(Boolean) ? { h, v } : null;
  } else out.ori = null;
  if (!out.ex && !out.tl && !out.st && !out.ori) return null;
  return out;
}

export async function onTenjiPost(context, now = Date.now()) {
  const { request, env } = context;
  if (request.method !== "POST") return json({ ok: false }, 405);
  if (!env || !env.DZ_DB) return json({ ok: false, e: "off" }, 503);
  let txt, b; try { txt = await request.text(); if (txt.length > 8000) return json({ ok: false }, 413); } catch (e) { return json({ ok: false }, 400); }
  if (!(await sigOk(txt, request.headers.get("x-dz-sig"), env.DZ_TENJI_PUB || TENJI_PUB))) return json({ ok: false }, 403);
  try { b = JSON.parse(txt); } catch (e) { return json({ ok: false }, 400); }
  if (!b || !(Math.abs(now - Number(b.t)) < 15 * 60000)) return json({ ok: false }, 403);  // 古い中身の送り直しは受けない
  const v = cleanTenji(b, now); if (!v) return json({ ok: false }, 400);
  const [j, h] = v.rid.split("_");
  const db = env.DZ_DB;
  try {
    /* 後から届いた中身にオリ展・展示STが無ければ、前に届いたものを残す（送り元が複数・取り直しで欠けることがあるため） */
    if (!v.ori || !v.st) {
      try {
        const old = await db.prepare("SELECT v FROM tenji WHERE rid = ?1").bind(v.rid).first();
        if (old && old.v) { const o = JSON.parse(old.v); if (!v.ori && o.ori) v.ori = o.ori; if (!v.st && o.st) v.st = o.st; }
      } catch (e) { /* 表がまだ無いときなど */ }
    }
    await db.batch([db.prepare(TENJI_SCHEMA),
      db.prepare("INSERT INTO tenji (rid, hj, v, t) VALUES (?1, ?2, ?3, ?4) ON CONFLICT(rid) DO UPDATE SET v = excluded.v, t = excluded.t").bind(v.rid, h + "_" + j, JSON.stringify(v), v.t)]);
    if (Math.random() < 0.02) await db.prepare("DELETE FROM tenji WHERE t < ?1").bind(now - 3 * 86400000).run();
    return json({ ok: true });
  } catch (e) { return json({ ok: false }, 500); }
}

export async function onTenjiGet(context) {
  const { request, env } = context;
  if (request.method !== "GET") return json({}, 405);
  const u = new URL(request.url), h = u.searchParams.get("h") || "", j = u.searchParams.get("j") || "";
  if (!/^\d{8}$/.test(h) || !/^(0[1-9]|1\d|2[0-4])$/.test(j)) return json({}, 400);
  if (!env || !env.DZ_DB) return json({ races: {} });
  try {
    const r = await env.DZ_DB.prepare("SELECT v FROM tenji WHERE hj = ?1").bind(h + "_" + j).all();
    const races = {};
    for (const row of (r.results || [])) { try { const v = JSON.parse(row.v); races[v.rid.split("_")[2]] = v; } catch (e) {} }
    return new Response(JSON.stringify({ races }), { headers: { "content-type": "application/json; charset=utf-8", "cache-control": "public, max-age=20", "x-robots-tag": "noindex" } });
  } catch (e) { return json({ races: {} }); }
}
