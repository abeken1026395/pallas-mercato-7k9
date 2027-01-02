// スリット盤（/slitban/）の材料を、リポジトリを通さずに配る（2027-01-02 けん「B」）。
// 材料は過去のレースの本番ST・着順・決まり手・3連単の配当だけを1レース12バイトに詰めたもの。買い目・確率・予想は扱わない。
// 受け口  POST /api/slitban … 作り手だけ。中身への署名（x-dz-sig・Ed25519）を下の公開鍵で確かめる。
//          1回に1切れ（x-dz-i = 0..n-1）。最後に x-dz-i = -1 で「そろった」を送ると、その版を配り始める
// 配り口  GET  /live/slitban … ページから。/live/ は人間確認の関門（_middleware.js）を通る
// 保存先は D1（DZ_DB）。公開鍵なので公開リポジトリに書いてよい。秘密鍵はリポジトリの外にだけある
import { json } from "./live.mjs";
import { sigOk } from "./tenji.mjs";

export const SLITBAN_PUB = "f0278415afdcbd668ccda69f67943e0b250068a1c83090ac49a4a2bc110ff21b";
const CHUNK_MAX = 1000000;   // 1切れの上限（D1 の1行の上限 2MB より小さく）
const N_MAX = 16;            // 切れの数の上限（今は約6切れ）
const SCHEMA = [
  "CREATE TABLE IF NOT EXISTS slitban (v TEXT NOT NULL, i INTEGER NOT NULL, b BLOB NOT NULL, PRIMARY KEY (v, i))",
  "CREATE TABLE IF NOT EXISTS slitbanCur (k TEXT PRIMARY KEY, v TEXT NOT NULL, n INTEGER NOT NULL, sha TEXT NOT NULL, t INTEGER NOT NULL)",
];
const VER = /^[0-9a-z]{1,24}$/;
const hex = (buf) => [...new Uint8Array(buf)].map(x => x.toString(16).padStart(2, "0")).join("");
export async function sha256hex(bytes) { return hex(await crypto.subtle.digest("SHA-256", bytes)); }
const toBytes = (b) => b instanceof ArrayBuffer ? new Uint8Array(b) : ArrayBuffer.isView(b) ? new Uint8Array(b.buffer, b.byteOffset, b.byteLength) : Array.isArray(b) ? Uint8Array.from(b) : null;

// 署名する文：版:切れ番号:切れの数:中身のsha256:送った時刻(ms)
export const signText = (v, i, n, sha, t) => `slitban:${v}:${i}:${n}:${sha}:${t}`;

export async function onSlitbanPost(context, now = Date.now()) {
  const { request, env } = context;
  if (request.method !== "POST") return json({ ok: false }, 405);
  if (!env || !env.DZ_DB) return json({ ok: false, e: "off" }, 503);
  const h = request.headers, v = h.get("x-dz-v") || "", i = parseInt(h.get("x-dz-i"), 10), n = parseInt(h.get("x-dz-n"), 10), t = Number(h.get("x-dz-t")), sha = (h.get("x-dz-sha") || "").toLowerCase();
  if (!VER.test(v) || !Number.isInteger(i) || !Number.isInteger(n) || n < 1 || n > N_MAX || i < -1 || i >= n || !/^[0-9a-f]{64}$/.test(sha)) return json({ ok: false }, 400);
  if (!(Math.abs(now - t) < 15 * 60000)) return json({ ok: false }, 403);
  if (!(await sigOk(signText(v, i, n, sha, t), h.get("x-dz-sig"), env.DZ_SLITBAN_PUB || SLITBAN_PUB))) return json({ ok: false }, 403);
  const db = env.DZ_DB;
  try {
    await db.batch(SCHEMA.map(s => db.prepare(s)));
    if (i >= 0) {
      const body = new Uint8Array(await request.arrayBuffer());
      if (!body.length || body.length > CHUNK_MAX) return json({ ok: false }, 413);
      if ((await sha256hex(body)) !== sha) return json({ ok: false, e: "sha" }, 400);
      await db.prepare("INSERT INTO slitban (v, i, b) VALUES (?1, ?2, ?3) ON CONFLICT(v, i) DO UPDATE SET b = excluded.b").bind(v, i, body).run();
      return json({ ok: true, i });
    }
    // そろった：全切れをつないだ sha256 が合えば、この版を配る版にし、ほかの版を消す
    const parts = [];
    for (let k = 0; k < n; k++) {
      const row = await db.prepare("SELECT b FROM slitban WHERE v = ?1 AND i = ?2").bind(v, k).first();
      const b = row && toBytes(row.b); if (!b) return json({ ok: false, e: "missing", i: k }, 409);
      parts.push(b);
    }
    const all = concat(parts);
    if ((await sha256hex(all)) !== sha) return json({ ok: false, e: "sha" }, 400);
    await db.batch([
      db.prepare("INSERT INTO slitbanCur (k, v, n, sha, t) VALUES ('cur', ?1, ?2, ?3, ?4) ON CONFLICT(k) DO UPDATE SET v = excluded.v, n = excluded.n, sha = excluded.sha, t = excluded.t").bind(v, n, sha, now),
      db.prepare("DELETE FROM slitban WHERE v <> ?1 OR i >= ?2").bind(v, n),
    ]);
    return json({ ok: true, bytes: all.length });
  } catch (e) { return json({ ok: false }, 500); }
}

function concat(parts) {
  const out = new Uint8Array(parts.reduce((s, p) => s + p.length, 0)); let o = 0;
  for (const p of parts) { out.set(p, o); o += p.length; }
  return out;
}

export async function onSlitbanGet(context) {
  const { request, env } = context;
  if (request.method !== "GET" && request.method !== "HEAD") return json({}, 405);
  if (!env || !env.DZ_DB) return json({ ok: false, e: "off" }, 503);
  const db = env.DZ_DB;
  try {
    let cur = null;
    try { cur = await db.prepare("SELECT v, n, sha FROM slitbanCur WHERE k = 'cur'").first(); } catch (e) { cur = null; }  // 表がまだ無い
    if (!cur) return json({ ok: false, e: "none" }, 404);
    const etag = `"${cur.sha.slice(0, 16)}"`;
    const base = { "etag": etag, "cache-control": "private, max-age=86400", "x-robots-tag": "noindex" };
    if ((request.headers.get("if-none-match") || "") === etag) return new Response(null, { status: 304, headers: base });
    const parts = [];
    for (let k = 0; k < cur.n; k++) {
      const row = await db.prepare("SELECT b FROM slitban WHERE v = ?1 AND i = ?2").bind(cur.v, k).first();
      const b = row && toBytes(row.b); if (!b) return json({ ok: false, e: "missing" }, 503);
      parts.push(b);
    }
    const all = concat(parts);
    return new Response(request.method === "HEAD" ? null : all, { headers: { ...base, "content-type": "application/octet-stream", "content-length": String(all.length) } });
  } catch (e) { return json({ ok: false }, 500); }
}
