// プッシュ通知の送り役（Cloudflare Workers・1分ごとの定時起動）。再訪設計 段階3（2026-11-13）。
// 配置はリポジトリの配信WFではなく、Cloudflare の Workers に直接置く（名前 dz-push・定時 "* * * * *"）。この本文はその控え。
// 必要な設定：D1（バインディング名 DZ_DB・Pages と同じデータベース）、秘密の値 VAPID_PRIVATE（P-256 の秘密鍵 JWK）・VAPID_SUB（連絡先の https）。
//   サイトの住所は VAPID_SUB の住所を使う（結果データを読むため）。住所はリポジトリに書かない。
// 送るもの（どちらも、出走表・見どころで本人が選んだレースだけ・1日の上限なし＝2026-11-13 けん裁定）：
//   10分前：締切の10分前。締切は公式の締切予定時刻（場ごとの一覧ページ）で確かめ、ずれたら新しい時刻の10分前に送る。
//           同じ分に重なったレースは1通にまとめる。締切を過ぎたら送らない。
//   結果：サイトの結果データ（/results/data/YYYYMMDD.json）に着順が入ったら送る。締切から3時間入らなければあきらめる。
//   推し・モーター（2026-11-17 けん）：本人が選んだ推し選手（p:登録番号）・推しモーター（m:場コード_機番）が出るレースを、
//           出走表の索引（/racers/entryIndex.json・10分おきに読む）から締切40分前までに足し、上と同じ10分前の仕組みで送る。上限なし。
//   その日のまとめ（2026-11-19 けん）：買い目を保存したレース（s）の結果がその日の分すべて入ったら、日本時間21:40以降に1通だけ
//           「今日の記録｜○レースの結果が出そろいました」と送る。外れの日も送る。的中・払戻は送り役は知らない（端末の中で出す）。
// 届かなかった購読（404・410）は消す。
import { sendPush } from "./webPush.mjs";
import { jstDay } from "./junkai.mjs";

export const LEAD_MS = 10 * 60 * 1000;
const OFFI_EVERY = 3 * 60 * 1000;      // 公式の締切を読み直す間隔（場ごと）
const OFFI_MAX = 4;                     // 1回に読む場の数の上限
const RES_EVERY = 2 * 60 * 1000;        // 結果データを読み直す間隔（日ごと）
const RES_GIVEUP = 3 * 3600 * 1000;
const ENT_EVERY = 10 * 60 * 1000;       // 出走表の索引を読み直す間隔
const ENT_AHEAD = 40 * 60 * 1000;       // 推し・モーターのレースを足すのは締切の40分前から
export const SUM_AT = 21 * 60 + 40;     // その日のまとめを送るのは日本時間のこの分（21:40）から
const SUM_WAIT = 60 * 60 * 1000;        // まとめの前に、締切からこれ以上たって結果の入らないレースは待たない
const JO = { "01": "桐生", "02": "戸田", "03": "江戸川", "04": "平和島", "05": "多摩川", "06": "浜名湖", "07": "蒲郡", "08": "常滑", "09": "津", "10": "三国", "11": "びわこ", "12": "住之江", "13": "尼崎", "14": "鳴門", "15": "丸亀", "16": "児島", "17": "宮島", "18": "徳山", "19": "下関", "20": "若松", "21": "芦屋", "22": "福岡", "23": "唐津", "24": "大村" };

export function hhmm(ms) { return new Date(ms + 9 * 3600000).toISOString().slice(11, 16); }
function parts(rid) { const [j, hd, rn] = rid.split("_"); return { j, hd, rn }; }
function name(j) { return JO[j] || j; }

// 日付（YYYYMMDD）と「時:分」から締切のミリ秒（日本時間）
export function toMs(hd, t) {
  const m = /^(\d{1,2}):(\d{2})$/.exec(t || "");
  if (!m || !/^\d{8}$/.test(hd)) return null;
  return Date.UTC(+hd.slice(0, 4), +hd.slice(4, 6) - 1, +hd.slice(6, 8), +m[1] - 9, +m[2]);
}

// 公式の場ごとの一覧ページから {R番号: "HH:MM"} を読む
export function parseOfficial(html) {
  const out = {};
  const re = /racelist\?rno=(\d{1,2})&amp;jcd=\d{2}&amp;hd=\d{8}">\d{1,2}R<\/a>\s*<\/td>\s*<td>(\d{1,2}:\d{2})<\/td>/g;
  let m;
  while ((m = re.exec(html))) out[+m[1]] = m[2];
  return out;
}

// サイトの結果データ（文字列のまま）から、そのレースの着順と3連単の配当を探す（全体を読み解かずに済ませる）
export function findResult(text, j, rn) {
  const key = '"場コード":"' + j + '","レース":"' + rn + 'R","着順":"';
  const i = text.indexOf(key);
  if (i < 0) return null;
  const s = i + key.length, e = text.indexOf('"', s);
  const fin = text.slice(s, e);
  if (!/^\d-\d-\d$/.test(fin)) return null;
  const pm = /"三連単配当":(\d+)/.exec(text.slice(e, e + 200));
  return { fin, pay: pm ? +pm[1] : null };
}

export function msg10(races, now) {
  const r = races[0], p = parts(r.rid);
  const min = Math.max(1, Math.round((r.dl - now) / 60000));
  const more = races.length > 1 ? "（ほか" + (races.length - 1) + "レース）" : "";
  return { t: "締切" + min + "分前｜" + name(p.j) + " " + p.rn + "R", b: hhmm(r.dl) + "締切" + (r.o ? "・" + r.o : "") + more, u: "/racers/#v" + p.j + "r" + p.rn + "d" + p.hd, g: "dz-" + r.rid };
}

// 出走表の索引 {"days":{日付:{"場_R":["HH:MM",[登録番号×6],[機番×6],[氏名×6]]}}} から、
// 締切がいまから ahead までのレースで、推し・モーターに当たるものを {sid, rid, dl, o} で返す
export function followRaces(idx, fols, now, ahead = ENT_AHEAD) {
  const out = [];
  if (!idx || !idx.days || !fols.length) return out;
  const want = new Map();
  for (const f of fols) { if (!want.has(f.k)) want.set(f.k, []); want.get(f.k).push(f.sid); }
  for (const hd of Object.keys(idx.days)) {
    if (!/^\d{8}$/.test(hd)) continue;
    const day = idx.days[hd] || {};
    for (const key of Object.keys(day)) {
      const km = /^(0[1-9]|1\d|2[0-4])_([1-9]|1[0-2])$/.exec(key), v = day[key];
      if (!km || !Array.isArray(v)) continue;
      const dl = toMs(hd, v[0]);
      if (!dl || dl <= now + LEAD_MS - 60000 || dl > now + ahead) continue;
      const tb = Array.isArray(v[1]) ? v[1] : [], mo = Array.isArray(v[2]) ? v[2] : [], nm = Array.isArray(v[3]) ? v[3] : [];
      const got = new Map();
      for (let i = 0; i < 6; i++) {
        const pk = "p:" + String(tb[i] || ""), mk = "m:" + km[1] + "_" + String(mo[i] || "");
        for (const sid of want.get(pk) || []) if (!got.has(sid)) got.set(sid, "推し " + String(nm[i] || tb[i]).replace(/[\s\u3000]+/g, "").slice(0, 12));
        for (const sid of want.get(mk) || []) if (!got.has(sid)) got.set(sid, "モーター " + name(km[1]) + String(mo[i]) + "号機");
      }
      for (const [sid, o] of got) out.push({ sid, rid: km[1] + "_" + hd + "_" + km[2], dl, o });
    }
  }
  return out;
}

export function msgRes(items) {
  const r = items[0], p = parts(r.rid);
  const more = items.length > 1 ? "（ほか" + (items.length - 1) + "レース）" : "";
  return { t: "結果｜" + name(p.j) + " " + p.rn + "R", b: r.fin + (r.pay != null ? "　3連単 " + r.pay.toLocaleString("ja-JP") + "円" : "") + more, u: "/racers/#v" + p.j + "r" + p.rn + "d" + p.hd, g: "dz-r-" + r.rid };
}

// その日のまとめ（hd＝YYYYMMDD・n＝結果が入ったレースの数）
export function msgSum(hd, n) {
  return { t: "今日の記録｜" + n + "レースの結果が出そろいました", b: "的中と払戻は、自分の記録で確かめられます", u: "/note/#bets", g: "dz-day-" + hd };
}

async function kvGet(db, k) { const r = await db.prepare("SELECT v FROM kv WHERE k = ?1").bind(k).first(); return r ? r.v : null; }

async function deliver(db, sid, sub, payload, env, send, out) {
  let code = 0;
  try { code = await send(sub, JSON.stringify(payload), env.__jwk, env.VAPID_SUB); } catch (e) { code = -1; }
  if (code === 404 || code === 410) {
    out.gone++;
    await db.batch([db.prepare("DELETE FROM races WHERE sid = ?1").bind(sid), db.prepare("DELETE FROM daily WHERE sid = ?1").bind(sid), db.prepare("DELETE FROM fols WHERE sid = ?1").bind(sid), db.prepare("DELETE FROM subs WHERE id = ?1").bind(sid)]);
  } else if (code >= 200 && code < 300) out.sent++;
  else out.fail++;
}

export async function runOnce(env, now = Date.now(), send = sendPush, fetchFn = fetch) {
  const db = env.DZ_DB;
  if (!db || !env.VAPID_PRIVATE || !env.VAPID_SUB) return { skip: true };
  env.__jwk = typeof env.VAPID_PRIVATE === "string" ? JSON.parse(env.VAPID_PRIVATE) : env.VAPID_PRIVATE;
  const site = new URL(env.VAPID_SUB).origin;
  const out = { sent: 0, gone: 0, fail: 0, offi: 0, res: 0, ent: 0, fol: 0 };

  // ---- 推し・モーターのレースを足す ----
  const fols = (await db.prepare("SELECT sid, k FROM fols").all()).results || [];
  if (fols.length) {
    let txt = await kvGet(db, "ent:j");
    const last = Number(await kvGet(db, "ent:t") || 0);
    if (!txt || now - last >= ENT_EVERY) {
      await db.prepare("INSERT INTO kv (k, v) VALUES ('ent:t', ?1) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(String(now)).run();
      try {
        const res = await fetchFn(site + "/racers/entryIndex.json?_=" + now, { cf: { cacheTtl: 0 }, headers: env.DZ_GATE_KEY ? { "x-dz-key": env.DZ_GATE_KEY } : {} });  // 人間確認の関門を秘密の合図で通る（2026-11-23）
        if (res.ok) {
          const t = await res.text();
          if (t.length < 500000) { txt = t; out.ent++; await db.prepare("INSERT INTO kv (k, v) VALUES ('ent:j', ?1) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(t).run(); }
        }
      } catch (e) { /* 読めなければ前の写しのまま */ }
    }
    let idx = null;
    try { idx = txt ? JSON.parse(txt) : null; } catch (e) { idx = null; }
    const add = followRaces(idx, fols, now);
    if (add.length) {
      await db.batch(add.map(x => db.prepare("INSERT INTO races (sid, rid, dl, sent, m, k, sr, o) VALUES (?1, ?2, ?3, 0, 1, 0, 0, ?4) ON CONFLICT(sid, rid) DO UPDATE SET o = COALESCE(races.o, excluded.o), m = CASE WHEN races.sent = 0 THEN 1 ELSE races.m END").bind(x.sid, x.rid, x.dl, x.o)));
      out.fol = add.length;
    }
  }

  // ---- 10分前 ----
  const rows = (await db.prepare(
    "SELECT r.sid, r.rid, r.dl, r.o, s.ep, s.p256dh, s.auth FROM races r JOIN subs s ON s.id = r.sid WHERE r.m = 1 AND r.sent = 0 AND r.dl > ?1 AND r.dl <= ?2 ORDER BY r.sid, r.dl, r.rid"
  ).bind(now - 3600000, now + 45 * 60000).all()).results || [];
  // 公式の締切：締切40分前に入ったレースのある場だけ、3分おきに読む
  const want = new Map();
  for (const x of rows) { if (x.dl <= now + 40 * 60000) { const p = parts(x.rid); want.set(p.j + "_" + p.hd, p); } }
  const offi = new Map();
  if (want.size) {
    const keys = [...want.keys()];
    const have = (await db.prepare("SELECT jh, t, j FROM offi WHERE jh IN (SELECT value FROM json_each(?1))").bind(JSON.stringify(keys)).all()).results || [];
    for (const h of have) offi.set(h.jh, { t: h.t, j: JSON.parse(h.j) });
    const stale = keys.filter(k => !offi.has(k) || offi.get(k).t < now - OFFI_EVERY).sort((a, b) => (offi.get(a) ? offi.get(a).t : 0) - (offi.get(b) ? offi.get(b).t : 0)).slice(0, OFFI_MAX);
    for (const k of stale) {
      const p = want.get(k);
      try {
        const res = await fetchFn("https://www.boatrace.jp/owpc/pc/race/raceindex?jcd=" + p.j + "&hd=" + p.hd, { headers: { "user-agent": "Mozilla/5.0", "accept-language": "ja" } });
        if (!res.ok) continue;
        const j = parseOfficial(await res.text());
        if (!Object.keys(j).length) continue;
        offi.set(k, { t: now, j });
        out.offi++;
        await db.prepare("INSERT INTO offi (jh, t, j) VALUES (?1, ?2, ?3) ON CONFLICT(jh) DO UPDATE SET t = excluded.t, j = excluded.j").bind(k, now, JSON.stringify(j)).run();
      } catch (e) { /* 読めなければ出走表の時刻のまま */ }
    }
  }
  const fix = new Map(), due = new Map(), missed = [];
  for (const x of rows) {
    const p = parts(x.rid), o = offi.get(p.j + "_" + p.hd);
    let dl = x.dl;
    const t = o && o.j[+p.rn] ? toMs(p.hd, o.j[+p.rn]) : null;
    if (t && t !== dl) { dl = t; fix.set(x.rid, t); }
    if (dl <= now + 30000) { missed.push(x); continue; }
    if (dl - now <= LEAD_MS + 30000) {
      if (!due.has(x.sid)) due.set(x.sid, { sub: { ep: x.ep, p256dh: x.p256dh, auth: x.auth }, races: [] });
      due.get(x.sid).races.push({ rid: x.rid, dl, o: x.o || "" });
    }
  }
  const st = [];
  for (const [rid, t] of fix) st.push(db.prepare("UPDATE races SET dl = ?2 WHERE rid = ?1").bind(rid, t));
  for (const x of missed) st.push(db.prepare("UPDATE races SET sent = 1 WHERE sid = ?1 AND rid = ?2").bind(x.sid, x.rid));
  for (const [sid, g] of due) for (const r of g.races) st.push(db.prepare("UPDATE races SET sent = 1 WHERE sid = ?1 AND rid = ?2").bind(sid, r.rid));
  if (st.length) await db.batch(st);
  for (const [sid, g] of due) { g.races.sort((a, b) => a.dl - b.dl || (a.rid < b.rid ? -1 : 1)); await deliver(db, sid, g.sub, msg10(g.races, now), env, send, out); }

  // ---- 結果 ----
  const rr = (await db.prepare(
    "SELECT r.sid, r.rid, r.dl, r.k, s.ep, s.p256dh, s.auth FROM races r JOIN subs s ON s.id = r.sid WHERE (r.k = 1 OR r.s = 1) AND r.sr = 0 AND r.dl <= ?1 ORDER BY r.sid, r.dl, r.rid"
  ).bind(now - 10 * 60000).all()).results || [];
  if (rr.length) {
    const days = [...new Set(rr.map(x => parts(x.rid).hd))];
    const text = new Map();
    for (const hd of days) {
      const last = Number(await kvGet(db, "res:" + hd) || 0);
      if (now - last < RES_EVERY) continue;
      await db.prepare("INSERT INTO kv (k, v) VALUES (?1, ?2) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind("res:" + hd, String(now)).run();
      try {
        const res = await fetchFn(site + "/results/data/" + hd + ".json?_=" + now, { cf: { cacheTtl: 0 } });
        if (res.ok) { text.set(hd, await res.text()); out.res++; }
      } catch (e) {}
    }
    const got = new Map(), done = [];
    for (const x of rr) {
      const p = parts(x.rid), t = text.get(p.hd);
      const f = t ? findResult(t, p.j, p.rn) : null;
      if (f) {
        // 1レースずつの「結果」は、本人が「結果を知らせる」を押したレースだけ（まとめだけのレースは印を付けるだけ）
        if (x.k === 1) {
          if (!got.has(x.sid)) got.set(x.sid, { sub: { ep: x.ep, p256dh: x.p256dh, auth: x.auth }, items: [] });
          got.get(x.sid).items.push({ rid: x.rid, fin: f.fin, pay: f.pay });
        }
        done.push([x, 1]);
      } else if (now - x.dl > RES_GIVEUP) done.push([x, 2]);
    }
    if (done.length) await db.batch(done.map(([x, v]) => db.prepare("UPDATE races SET sr = ?3 WHERE sid = ?1 AND rid = ?2").bind(x.sid, x.rid, v)));
    for (const [sid, g] of got) await deliver(db, sid, g.sub, msgRes(g.items), env, send, out);
  }

  // ---- その日のまとめ（21:40 から。その日の買い目のレースの結果がすべて入ったら1通・1日1回） ----
  const jm = new Date(now + 9 * 3600000), mins = jm.getUTCHours() * 60 + jm.getUTCMinutes();
  if (mins >= SUM_AT) {
    const day = jstDay(now), hd = day.replace(/-/g, "");
    const sm = (await db.prepare(
      "SELECT r.sid, SUM(CASE WHEN r.sr = 1 THEN 1 ELSE 0 END) AS f, SUM(CASE WHEN r.sr = 0 AND r.dl > ?3 THEN 1 ELSE 0 END) AS w, s.ep, s.p256dh, s.auth FROM races r JOIN subs s ON s.id = r.sid " +
      "WHERE r.s = 1 AND substr(r.rid, 4, 8) = ?1 AND NOT EXISTS (SELECT 1 FROM daily d WHERE d.sid = r.sid AND d.day = ?2) GROUP BY r.sid"
    ).bind(hd, day, now - SUM_WAIT).all()).results || [];
    const go = sm.filter(x => x.w === 0 && x.f > 0);
    if (go.length) {
      await db.batch(go.map(x => db.prepare("INSERT INTO daily (sid, day, n) VALUES (?1, ?2, 1) ON CONFLICT(sid, day) DO NOTHING").bind(x.sid, day)));
      for (const x of go) await deliver(db, x.sid, { ep: x.ep, p256dh: x.p256dh, auth: x.auth }, msgSum(hd, x.f), env, send, out);
      out.sum = go.length;
    }
  }

  // ---- 片づけ：締切から1日たったレース、30日使われていない購読、古い公式の写し ----
  if (new Date(now).getUTCMinutes() % 30 === 0) {
    await db.batch([
      db.prepare("DELETE FROM races WHERE dl < ?1").bind(now - 86400000),
      db.prepare("DELETE FROM daily WHERE day < ?1").bind(jstDay(now - 2 * 86400000)),
      db.prepare("DELETE FROM races WHERE sid IN (SELECT id FROM subs WHERE seen < ?1)").bind(now - 30 * 86400000),
      db.prepare("DELETE FROM fols WHERE sid IN (SELECT id FROM subs WHERE seen < ?1)").bind(now - 30 * 86400000),
      db.prepare("DELETE FROM subs WHERE seen < ?1").bind(now - 30 * 86400000),
      db.prepare("DELETE FROM offi WHERE t < ?1").bind(now - 2 * 86400000),
      db.prepare("DELETE FROM kv WHERE k LIKE 'res:%' AND CAST(v AS INTEGER) < ?1").bind(now - 2 * 86400000),
    ]);
  }
  return out;
}

// ---- 見張りの古さの警報（2026-12-05 けん裁定「ア」）----
// GitHub の細かい定時起動はほとんど動かない（12/2〜12/5 実測：20分おきの警報WFは予定273回中6回）。
// そこで確実に1分ごとに動くこの送り役が、本番の天気の実況（見張りが10分おきに書く）と潮（1時間おき）の更新時刻を5分おきに見る。
// その日の最初の締切の30分前（早くても 8:30）から最後の締切までに、天気が FRESH_WX 分・潮が FRESH_TIDE 分より古ければ、
// わざと失敗するWF（watcherAlarm.yml）を起動して、GitHub の失敗メールでけんに知らせる（2時間に1回まで）。
// 起動の鍵 GH_ALARM_TOKEN（このリポジトリの Actions の書き込みだけを許したもの）が無いときは、D1 の kv に記録だけする。
export const FRESH_EVERY = 5 * 60 * 1000;
export const FRESH_WX = 35;      // 分
export const FRESH_TIDE = 130;   // 分
const ALARM_GAP = 2 * 3600 * 1000;
const ALARM_REPO = "abeken1026395/pallas-mercato-7k9";

// "YYYY-MM-DD HH:MM"（日本時間）→ ミリ秒。読めなければ null
export function jstMs(s) {
  const m = /^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})/.exec(String(s || ""));
  return m ? Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4] - 9, +m[5]) : null;
}

// 出走表の索引からその日の最初と最後の締切（日本時間の分）
export function dayWindow(idx, hd) {
  const d = idx && idx.days && idx.days[hd];
  if (!d) return null;
  const ms = Object.values(d).map(v => /^(\d{1,2}):(\d{2})$/.exec(String(v && v[0] || ""))).filter(Boolean).map(m => +m[1] * 60 + +m[2]);
  return ms.length ? [Math.min(...ms), Math.max(...ms)] : null;
}

// 古さの判定（純粋な関数・試験用）。返り値：null＝見張る時間外、[]＝問題なし、["…"]＝古いもの
export function staleList(now, win, wx, tide) {
  if (!win) return null;
  const jm = Math.floor(((now + 9 * 3600000) % 86400000) / 60000);
  if (jm < Math.max(8 * 60 + 30, win[0] - 30) || jm > win[1]) return null;
  const out = [];
  const age = t => (t == null ? null : Math.floor((now - t) / 60000));
  const a = age(jstMs(wx && wx.updatedJst)), b = age(jstMs(tide && tide.updatedJst));
  if (a == null || a > FRESH_WX) out.push("天気の実況 " + (a == null ? "読めない" : a + "分前"));
  if (b == null || b > FRESH_TIDE) out.push("潮 " + (b == null ? "読めない" : b + "分前"));
  return out;
}

async function kvSet(db, k, v) { await db.prepare("INSERT INTO kv (k, v) VALUES (?1, ?2) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(k, String(v)).run(); }

export async function checkFresh(env, now = Date.now(), fetchFn = fetch) {
  const db = env.DZ_DB;
  if (!db || !env.VAPID_SUB) return { skip: true };
  if (now - Number(await kvGet(db, "fr:t") || 0) < FRESH_EVERY) return { wait: true };
  await kvSet(db, "fr:t", now);
  const site = new URL(env.VAPID_SUB).origin;
  const get = async p => {
    try {
      const r = await fetchFn(site + p + "?_=" + now, { cf: { cacheTtl: 0 }, headers: env.DZ_GATE_KEY ? { "x-dz-key": env.DZ_GATE_KEY } : {} });
      return r.ok ? await r.json() : null;
    } catch (e) { return null; }
  };
  const hd = jstDay(now).replace(/-/g, "");
  let win = null;
  const wtxt = await kvGet(db, "fr:w");
  if (wtxt && wtxt.startsWith(hd + ",")) { const p = wtxt.split(","); win = p[1] === "" ? null : [+p[1], +p[2]]; }
  else {
    const idx = await get("/racers/entryIndex.json");
    if (idx) { win = dayWindow(idx, hd); await kvSet(db, "fr:w", hd + "," + (win ? win.join(",") : ",")); }
  }
  const st = staleList(now, win, await get("/data/liveWeather.json"), await get("/data/tideToday.json"));
  await kvSet(db, "fr:s", JSON.stringify({ at: now, win, st }));
  if (!st || !st.length) return { ok: true, st };
  if (now - Number(await kvGet(db, "fr:a") || 0) < ALARM_GAP) return { stale: st, held: true };
  if (!env.GH_ALARM_TOKEN) return { stale: st, noToken: true };
  const r = await fetchFn("https://api.github.com/repos/" + ALARM_REPO + "/actions/workflows/watcherAlarm.yml/dispatches", {
    method: "POST",
    headers: { authorization: "Bearer " + env.GH_ALARM_TOKEN, accept: "application/vnd.github+json", "user-agent": "dz-push", "content-type": "application/json" },
    body: JSON.stringify({ ref: "main", inputs: { msg: st.join("・") } }),
  });
  if (r.status === 204) await kvSet(db, "fr:a", now);
  return { stale: st, dispatched: r.status };
}

export default {
  async scheduled(event, env, ctx) {
    const t = event.scheduledTime || Date.now();
    ctx.waitUntil(runOnce(env, t).then(r => console.log(JSON.stringify(r))).catch(e => console.log("失敗", String(e))));
    ctx.waitUntil(checkFresh(env, t).then(r => { if (!r.wait) console.log("fresh", JSON.stringify(r)); }).catch(e => console.log("fresh 失敗", String(e))));
  },
  async fetch() { return new Response("", { status: 404 }); },
};
