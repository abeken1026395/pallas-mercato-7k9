// 動かし方：node --test edge/slitban.test.mjs（Node 22 以上）
import test from "node:test";
import assert from "node:assert";
import { DatabaseSync } from "node:sqlite";
import { onSlitbanPost, onSlitbanGet, signText, sha256hex } from "./slitban.mjs";
import { generateKeyPairSync, sign as nsign } from "node:crypto";

function fakeD1() {
  const db = new DatabaseSync(":memory:");
  const prep = (sql) => { const st = { args: [], bind(...a) { st.args = a; return st; },
    first: async () => db.prepare(sql).get(...st.args) ?? null, run: async () => { db.prepare(sql).run(...st.args); return {}; },
    _exec() { const p = db.prepare(sql); return /^\s*select/i.test(sql) ? { results: p.all(...st.args) } : (p.run(...st.args), { results: [] }); } }; return st; };
  return { prepare: prep, batch: async (sts) => sts.map(s => s._exec()) };
}
const KP = generateKeyPairSync("ed25519"), BAD = generateKeyPairSync("ed25519");
const PUB = KP.publicKey.export({ format: "der", type: "spki" }).subarray(-32).toString("hex");
const NOW = Date.UTC(2027, 0, 2, 9, 0);
const E = { db: fakeD1() };
const env = () => ({ DZ_DB: E.db, DZ_SLITBAN_PUB: PUB });
async function post(v, i, n, bytes, shaAll, k = KP, t = NOW) {
  const sha = i >= 0 ? await sha256hex(bytes) : shaAll;
  const sig = nsign(null, Buffer.from(signText(v, i, n, sha, t)), k.privateKey).toString("hex");
  const req = new Request("https://x.test/api/slitban", { method: "POST", headers: { "x-dz-v": v, "x-dz-i": String(i), "x-dz-n": String(n), "x-dz-t": String(t), "x-dz-sha": sha, "x-dz-sig": sig }, body: i >= 0 ? bytes : "" });
  return onSlitbanPost({ request: req, env: env() }, NOW);
}
const data = new Uint8Array(2500).map((_, i) => (i * 7) % 251);
const parts = [data.slice(0, 1000), data.slice(1000, 2000), data.slice(2000)];

test("まだ無いときは404", async () => {
  const r = await onSlitbanGet({ request: new Request("https://x.test/live/slitban"), env: env() });
  assert.strictEqual(r.status, 404);
});
test("署名が違う・古いものは断る", async () => {
  assert.strictEqual((await post("v1", 0, 3, parts[0], null, BAD)).status, 403);
  assert.strictEqual((await post("v1", 0, 3, parts[0], null, KP, NOW - 20 * 60000)).status, 403);
  assert.strictEqual((await post("V!", 0, 3, parts[0])).status, 400);
});
test("そろう前にそろったと言っても配らない", async () => {
  assert.strictEqual((await post("v1", 0, 3, parts[0])).status, 200);
  const all = await sha256hex(data);
  assert.strictEqual((await post("v1", -1, 3, null, all)).status, 409);
});
test("全部送るとつないで配る・ETag で304", async () => {
  await post("v1", 1, 3, parts[1]); await post("v1", 2, 3, parts[2]);
  const all = await sha256hex(data);
  assert.strictEqual((await post("v1", -1, 3, null, "0".repeat(64))).status, 400);
  assert.strictEqual((await post("v1", -1, 3, null, all)).status, 200);
  const r = await onSlitbanGet({ request: new Request("https://x.test/live/slitban"), env: env() });
  assert.strictEqual(r.status, 200);
  assert.deepStrictEqual(new Uint8Array(await r.arrayBuffer()), data);
  const et = r.headers.get("etag");
  const r2 = await onSlitbanGet({ request: new Request("https://x.test/live/slitban", { headers: { "if-none-match": et } }), env: env() });
  assert.strictEqual(r2.status, 304);
});
test("新しい版に替えると古い版は消える", async () => {
  const d2 = data.slice(0, 1500);
  await post("v2", 0, 2, d2.slice(0, 800)); await post("v2", 1, 2, d2.slice(800));
  assert.strictEqual((await post("v2", -1, 2, null, await sha256hex(d2))).status, 200);
  const r = await onSlitbanGet({ request: new Request("https://x.test/live/slitban"), env: env() });
  assert.deepStrictEqual(new Uint8Array(await r.arrayBuffer()), d2);
  const left = await E.db.prepare("SELECT count(*) AS c FROM slitban WHERE v = 'v1'").first();
  assert.strictEqual(left.c, 0);
});
