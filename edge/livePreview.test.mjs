// 動かし方：node --test edge/livePreview.test.mjs（Node 18 以上・配信WFの試験には入れていない）
import test from "node:test";
import assert from "node:assert";
import { onLivePreview, toPreviews, jstToday, V1 } from "./livePreview.mjs";

const SAMPLE = { programs: { stadiums: {
  "12": { races: { "2": { preview: { stadium_number: 12, race_number: 2, wind_speed: 3,
            racers: { "2": { entry_number: 2, exhibition_time: 6.8 }, "1": { entry_number: 1, exhibition_time: null } } } },
                   "1": { preview: { stadium_number: 12, race_number: 1, racers: {} } } } },
  "3": { races: { "1": { preview: null }, "5": { preview: { stadium_number: 3, race_number: 5,
            racers: { "1": { entry_number: 1, exhibition_time: 6.7 } } } } } } } } };
const T0 = Date.UTC(2026, 11, 3, 1, 0); // 10:00 JST

function ctx(q = "", method = "GET") {
  return { request: new Request("https://example.test/api/preview" + q, { method }) };
}
function fakeFetch(body, ok = true) {
  const calls = [];
  const f = async (u) => { calls.push(u); if (body instanceof Error) throw body;
    return { ok, json: async () => body }; };
  f.calls = calls; return f;
}

test("buildPreview.py と同じ並び（場→R の数の順）・racers は entry 順", () => {
  const rows = toPreviews(SAMPLE);
  assert.deepStrictEqual(rows.map((r) => r["場コード"] + r["レース"]), ["035R", "121R", "122R"]);
  assert.deepStrictEqual(rows[2].racers.map((b) => b.entry_number), [1, 2]);
  assert.strictEqual(rows[2].wind_speed, 3);
});

test("日付なし→日本時間の今日・展示タイムの数を数える", async () => {
  const f = fakeFetch(SAMPLE);
  const r = await onLivePreview(ctx(), { fetch: f, cache: null, now: T0 });
  assert.strictEqual(r.status, 200);
  assert.strictEqual(f.calls[0], V1 + "2026/20261203.json");
  const j = await r.json();
  assert.strictEqual(j["開催日"], "20261203");
  assert.strictEqual(j["レース数"], 3);
  assert.strictEqual(j["展示タイム有効数"], 2);
  assert.strictEqual(j["展示タイム枠数"], 3);
  assert.match(r.headers.get("cache-control"), /max-age=60/);
});

test("変な日付は今日に読み替える（取得元の道筋に入れない）", async () => {
  const f = fakeFetch(SAMPLE);
  await onLivePreview(ctx("?d=../../x"), { fetch: f, cache: null, now: T0 });
  await onLivePreview(ctx("?d=20261201"), { fetch: f, cache: null, now: T0 });
  assert.deepStrictEqual(f.calls, [V1 + "2026/20261203.json", V1 + "2026/20261201.json"]);
});

test("取得元が落ちている・壊れている → 502 と空の答え", async () => {
  for (const f of [fakeFetch(null, false), fakeFetch(new Error("x"))]) {
    const r = await onLivePreview(ctx(), { fetch: f, cache: null, now: T0 });
    assert.strictEqual(r.status, 502);
    const j = await r.json();
    assert.strictEqual(j["直前情報"].length, 0);
    assert.strictEqual(r.headers.get("cache-control"), "no-store");
  }
  const r = await onLivePreview(ctx(), { fetch: fakeFetch({ programs: "壊れ" }), cache: null, now: T0 });
  assert.strictEqual(r.status, 200);
  assert.strictEqual((await r.json())["レース数"], 0);
});

test("GET 以外は受けない・置き場に当たれば取得元へ行かない", async () => {
  assert.strictEqual((await onLivePreview(ctx("", "POST"), { fetch: fakeFetch(SAMPLE), cache: null, now: T0 })).status, 405);
  const store = new Map();
  const cache = { match: async (k) => store.get(k.url), put: async (k, v) => { store.set(k.url, v); } };
  const f = fakeFetch(SAMPLE);
  await onLivePreview(ctx(), { fetch: f, cache, now: T0 });
  await onLivePreview(ctx(), { fetch: f, cache, now: T0 });
  assert.strictEqual(f.calls.length, 1);
});

test("jstToday は日本時間で日付を切り替える", () => {
  assert.strictEqual(jstToday(Date.UTC(2026, 11, 2, 14, 59)), "20261202");
  assert.strictEqual(jstToday(Date.UTC(2026, 11, 2, 15, 0)), "20261203");
});
