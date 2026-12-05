// 見張りの古さの警報（edge/pushWorker.mjs の checkFresh）の試験。node --test edge/fresh.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { jstMs, dayWindow, staleList, checkFresh, FRESH_WX } from "./pushWorker.mjs";

const at = (s) => jstMs(s);   // 日本時間の "YYYY-MM-DD HH:MM"
const WIN = [10 * 60 + 45, 20 * 60 + 40];

test("jstMs", () => {
  assert.equal(jstMs("2026-12-05 09:00"), Date.UTC(2026, 11, 5, 0, 0));
  assert.equal(jstMs("壊れた"), null);
  assert.equal(jstMs(null), null);
});

test("dayWindow", () => {
  const idx = { days: { "20261205": { "02_1": ["10:45", []], "24_12": ["20:40", []], "x": [null] } } };
  assert.deepEqual(dayWindow(idx, "20261205"), WIN);
  assert.equal(dayWindow(idx, "20261206"), null);
  assert.equal(dayWindow({}, "20261205"), null);
});

test("staleList：時間外・新しい・古い・読めない", () => {
  const wx = { updatedJst: "2026-12-05 14:00" }, tide = { updatedJst: "2026-12-05 13:30" };
  assert.equal(staleList(at("2026-12-05 09:30"), WIN, wx, tide), null);          // 最初の締切の30分前より前
  assert.equal(staleList(at("2026-12-05 21:00"), WIN, wx, tide), null);          // 最後の締切のあと
  assert.equal(staleList(at("2026-12-05 14:10"), null, wx, tide), null);         // 開催なし
  assert.deepEqual(staleList(at("2026-12-05 14:10"), WIN, wx, tide), []);
  assert.deepEqual(staleList(at("2026-12-05 14:00").valueOf() + (FRESH_WX + 1) * 60000, WIN, wx, tide), ["天気の実況 36分前"]);
  assert.deepEqual(staleList(at("2026-12-05 18:50"), WIN, wx, tide), ["天気の実況 290分前", "潮 320分前"]);  // 12/5 の実際の状態
  assert.deepEqual(staleList(at("2026-12-05 14:10"), WIN, null, { updatedJst: "x" }), ["天気の実況 読めない", "潮 読めない"]);
  assert.equal(staleList(at("2026-12-05 08:20"), [8 * 60 + 30, 16 * 60], wx, tide), null);  // 8:30 より前は見ない
});

function fakeDb() {
  const kv = new Map();
  return {
    kv,
    prepare(sql) {
      return {
        bind(...a) {
          return {
            first: async () => (sql.startsWith("SELECT") && kv.has(a[0]) ? { v: kv.get(a[0]) } : null),
            run: async () => { kv.set(a[0], a[1]); },
          };
        },
      };
    },
  };
}

function fakeFetch(files, calls) {
  return async (url, opt = {}) => {
    calls.push([url, opt.method || "GET"]);
    if (url.startsWith("https://api.github.com/")) return { status: 204, ok: true };
    const p = new URL(url).pathname;
    if (!(p in files)) return { ok: false, status: 404 };
    return { ok: true, status: 200, json: async () => files[p] };
  };
}

test("checkFresh：古ければ1回だけ起動し、2時間は重ねない・鍵が無ければ記録だけ", async () => {
  const files = {
    "/racers/entryIndex.json": { days: { "20261205": { "02_1": ["10:45"], "24_12": ["20:40"] } } },
    "/data/liveWeather.json": { updatedJst: "2026-12-05 14:05" },
    "/data/tideToday.json": { updatedJst: "2026-12-05 14:30" },
  };
  const env = { DZ_DB: fakeDb(), VAPID_SUB: "https://example.pages.dev/x", GH_ALARM_TOKEN: "t" };
  const calls = [];
  let r = await checkFresh(env, at("2026-12-05 18:50"), fakeFetch(files, calls));
  assert.equal(r.dispatched, 204);
  assert.ok(calls.some(c => c[1] === "POST" && c[0].includes("/watcherAlarm.yml/dispatches")));
  r = await checkFresh(env, at("2026-12-05 18:52"), fakeFetch(files, calls));
  assert.equal(r.wait, true);                                   // 5分おき
  r = await checkFresh(env, at("2026-12-05 18:56"), fakeFetch(files, calls));
  assert.equal(r.held, true);                                   // 2時間は重ねない
  const env2 = { DZ_DB: fakeDb(), VAPID_SUB: "https://example.pages.dev/x" };
  r = await checkFresh(env2, at("2026-12-05 18:50"), fakeFetch(files, []));
  assert.equal(r.noToken, true);
  files["/data/liveWeather.json"] = { updatedJst: "2026-12-05 18:45" };
  files["/data/tideToday.json"] = { updatedJst: "2026-12-05 18:13" };
  const env3 = { DZ_DB: fakeDb(), VAPID_SUB: "https://example.pages.dev/x", GH_ALARM_TOKEN: "t" };
  r = await checkFresh(env3, at("2026-12-05 18:50"), fakeFetch(files, []));
  assert.equal(r.ok, true);
});
