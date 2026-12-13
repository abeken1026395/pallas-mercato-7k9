// 動かし方：node --test edge/tenji.test.mjs（Node 22 以上）
import test from "node:test";
import assert from "node:assert";
import { DatabaseSync } from "node:sqlite";
import { cleanTenji, onTenjiPost, onTenjiGet, sigOk } from "./tenji.mjs";
import { generateKeyPairSync, sign as nsign } from "node:crypto";

function fakeD1() {
  const db = new DatabaseSync(":memory:");
  const prep = (sql) => { const st = { args: [], bind(...a) { st.args = a; return st; },
    all: async () => ({ results: db.prepare(sql).all(...st.args) }), first: async () => db.prepare(sql).get(...st.args) ?? null, run: async () => { db.prepare(sql).run(...st.args); return {}; },
    _exec() { const p = db.prepare(sql); return /^\s*select/i.test(sql) ? { results: p.all(...st.args) } : (p.run(...st.args), { results: [] }); } }; return st; };
  return { prepare: prep, batch: async (sts) => sts.map(s => s._exec()) };
}
const NOW = Date.UTC(2026, 11, 13, 5, 0);
const ok = { rid: "02_20261213_9", t: NOW - 60000, ex: ["6.69", 6.71, 6.72, 6.62, 6.79, 6.64], tl: [-0.5, 0, 0, 0.5, 0, 0], st: [{ b: 1, s: ".12" }, { b: 2, s: "F.03" }, { b: 3, s: "0.15" }, { b: 4, s: "L" }, { b: 5, s: "0.20" }, { b: 6, s: "0.08" }], ori: { h: ["一　周", "まわり足", "直　線"], v: [[36.7, 36.9, 37.2, 36.8, 37.1, 36.5], [5.6, 5.5, 5.5, 5.3, 5.6, 5.4], [6.8, 6.9, 7.0, 6.8, 6.9, 6.9]] } };
const KP = generateKeyPairSync("ed25519"), BAD = generateKeyPairSync("ed25519");
const PUB = KP.publicKey.export({ format: "der", type: "spki" }).subarray(-32).toString("hex");
const sg = (txt, k = KP) => nsign(null, Buffer.from(txt), k.privateKey).toString("hex");
const post = (b, k = KP) => { const txt = JSON.stringify(b); return { request: new Request("https://x.test/api/tenji", { method: "POST", headers: { "x-dz-sig": sg(txt, k) }, body: txt }), env: { DZ_DB: E.db, DZ_TENJI_PUB: PUB } }; };
const E = { db: fakeD1() };

test("形を整える", () => {
  const v = cleanTenji(ok, NOW);
  assert.deepStrictEqual(v.ex, [6.69, 6.71, 6.72, 6.62, 6.79, 6.64]);
  assert.deepStrictEqual(v.st.map(x => x.s), ["0.12", "F0.03", "0.15", "L", "0.20", "0.08"]);
  assert.deepStrictEqual(v.ori.h, ["一周", "まわり足", "直線"]);
});
test("おかしな値は落とす", () => {
  assert.strictEqual(cleanTenji({ ...ok, rid: "25_20261213_9" }, NOW), null);
  assert.strictEqual(cleanTenji({ rid: ok.rid, t: ok.t }, NOW), null);
  assert.strictEqual(cleanTenji({ ...ok, ex: [1, 2, 3, 4, 5, 9] }, NOW).ex, null);
  assert.deepStrictEqual(cleanTenji({ ...ok, ex: [1, 6.7, 6.8, 6.6, 6.9, 6.5] }, NOW).ex, [null, 6.7, 6.8, 6.6, 6.9, 6.5]);
  assert.strictEqual(cleanTenji({ ...ok, st: [{ b: 1, s: ".1" }] }, NOW).st, null);
  assert.strictEqual(cleanTenji({ ...ok, ori: { h: ["<b>"], v: [[1, 2, 3, 4, 5, 6]] } }, NOW).ori, null);
});
test("署名を確かめる", async () => {
  const txt = JSON.stringify(ok);
  assert.strictEqual(await sigOk(txt, sg(txt), PUB), true);
  assert.strictEqual(await sigOk(txt + " ", sg(txt), PUB), false);
  assert.strictEqual(await sigOk(txt, sg(txt, BAD), PUB), false);
});
test("署名が違えば断る・合えば保存して配る", async () => {
  assert.strictEqual((await onTenjiPost(post(ok, BAD), NOW)).status, 403);
  assert.strictEqual((await onTenjiPost(post(ok), NOW)).status, 200);
  const r = await onTenjiGet({ request: new Request("https://x.test/live/tenji?h=20261213&j=02"), env: { DZ_DB: E.db } });
  const j = await r.json();
  assert.deepStrictEqual(j.races["9"].ex, [6.69, 6.71, 6.72, 6.62, 6.79, 6.64]);
  const r2 = await onTenjiGet({ request: new Request("https://x.test/live/tenji?h=2026121&j=02"), env: { DZ_DB: E.db } });
  assert.strictEqual(r2.status, 400);
});

test("後から届いた中身にオリ展が無ければ前のを残す", async () => {
  assert.strictEqual((await onTenjiPost(post({ ...ok, ex: [6.6, 6.7, 6.8, 6.6, 6.9, 6.5], ori: undefined }), NOW)).status, 200);
  const r = await onTenjiGet({ request: new Request("https://x.test/live/tenji?h=20261213&j=02"), env: { DZ_DB: E.db } });
  const v = (await r.json()).races["9"];
  assert.deepStrictEqual(v.ex, [6.6, 6.7, 6.8, 6.6, 6.9, 6.5]);
  assert.deepStrictEqual(v.ori.h, ["一周", "まわり足", "直線"]);
});
