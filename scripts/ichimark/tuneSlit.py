#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tuneSlit.py — スリット図（ふだんの並び）の艇の位置の基準を月1で見直す（けん承認 2026-11-29「全て承認する」）。

物差しはスリットの形（けん 2026-11-29「この話の結果の定義はスリットの形」）。
  形の外れ＝レースごとに、全艇の平均を引いた本番ST と 全艇の平均を引いた基準 の差の絶対値の平均（全体の早い・遅いのずれを消す）
  順の一致＝レースの中の6艇の、本番ST の順と基準の順の順位相関
直近 DAYS 日（前日まで）を前半・後半に分けて、候補（slitConfig.json の base になれるもの）を今の基準と比べる。
同じレースの集合（6艇とも本番STが 0以上1未満で、どの候補も6艇の基準を出せるレース）で比べる。

関門（すべて通った候補のうち、形の外れがいちばん小さいものに切り替える。1つも通らなければ今のまま）
  1. 形の外れが今より小さく、差が標準誤差の3倍以上
  2. 順の一致が今より下がらない
  3. 前半・後半のどちらでも、形の外れが今より小さい
  4. スロー（1〜3コース）・ダッシュ（4〜6コース）のどちらでも、形の外れが今より大きくならない
切り替えたら slitConfig.json を書き換える（次の朝の見立てから効く。出した見立ては書き換えない）。
採用・不採用とも health/slitTune.md に1回分を追記する。

使い方:  python scripts/ichimark/tuneSlit.py [--dry] [--end YYYYMMDD]   （--dry は書かずに結果だけ出す。--end は対象の最終日の翌日、既定は今日）
"""
import datetime
import gzip
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import buildMae as B  # noqa: E402

DAYS = 56
SE_K = 3.0
CANDS = ["off", "r20", "r30", "r50", "half20", "half30", "half50"]
LOG = os.path.join(B.ROOT, "health", "slitTune.md")


def rankdata(a):
    o = np.argsort(a, kind="mergesort"); r = np.empty(len(a)); r[o] = np.arange(len(a))
    for v in np.unique(a):
        m = a == v
        if m.sum() > 1:
            r[m] = r[m].mean()
    return r


def programs(d):
    p = os.path.join(B.ROOT, "pv2", "programs", d + ".json.gz")
    try:
        with gzip.open(p, "rt", encoding="utf-8") as f:
            return json.load(f).get("programs", [])
    except Exception:
        return []


def main():
    dry = "--dry" in sys.argv
    end = sys.argv[sys.argv.index("--end") + 1] if "--end" in sys.argv else datetime.datetime.now(B.JST).strftime("%Y%m%d")
    start = B.ymd(end, DAYS); mid = B.ymd(end, DAYS // 2)
    ev, keys, races = B.load_history(end)
    cfg = B.load_slit_cfg(); cur = cfg["base"]
    cands = CANDS if cur in CANDS else CANDS + [cur]
    off = {}
    for d in sorted({r[0] for r in races if start <= r[0] < end}):
        for p in programs(d):
            for b in p.get("boats", []):
                off[(d, int(p["race_stadium_number"]), int(p["race_number"]), b.get("racer_number"))] = b.get("racer_average_start_timing")
    rows = []  # (half, {cand: (shape, rho, slow[], dash[])})
    for d, v, rn, r, _ in races:
        if not (start <= d < end):
            continue
        bs = r.get("艇", [])
        if len(bs) != 6 or not all(isinstance(b.get("ST"), (int, float)) and 0 <= b["ST"] < 1 and b.get("着") not in (14, 15, 16) for b in bs):
            continue
        act = np.array([b["ST"] for b in bs], float); cs = [b.get("コース") for b in bs]
        base = {}
        for c in cands:
            x = [B.slit_st(ev, keys, b["登番"], d, off.get((d, v, rn, b["登番"])), c) for b in bs]
            if any(y is None for y in x):
                base = None; break
            base[c] = np.array(x, float)
        if base is None:
            continue
        ra = rankdata(act); res = {}
        for c in cands:
            bv = base[c]; e = np.abs((act - act.mean()) - (bv - bv.mean())); rb = rankdata(bv)
            rho = np.nan if ra.std() == 0 or rb.std() == 0 else float(np.corrcoef(ra, rb)[0, 1])
            res[c] = (float(e.mean()), rho, [float(e[i]) for i in range(6) if cs[i] in (1, 2, 3)], [float(e[i]) for i in range(6) if cs[i] in (4, 5, 6)])
        rows.append((0 if d < mid else 1, res))
    n = len(rows)
    if n < 2000:
        print("対象レースが少ない（%d）。今回は見直さない" % n)
        return log_line(end, n, cur, cur, [], dry, "対象が2,000レース未満")
    h = np.array([x[0] for x in rows])
    S = {c: np.array([x[1][c][0] for x in rows]) for c in cands}
    RHO = {c: np.array([x[1][c][1] for x in rows]) for c in cands}
    SL = {c: np.mean([e for x in rows for e in x[1][c][2]]) for c in cands}
    DA = {c: np.mean([e for x in rows for e in x[1][c][3]]) for c in cands}
    table = []; passed = []
    for c in cands:
        dd = S[c] - S[cur]; se = dd.std() / np.sqrt(n)
        m = ~(np.isnan(RHO[c]) | np.isnan(RHO[cur])); drho = float((RHO[c][m] - RHO[cur][m]).mean())
        h0 = float(dd[h == 0].mean()); h1 = float(dd[h == 1].mean())
        g = [dd.mean() < 0 and -dd.mean() >= SE_K * se, drho >= 0, h0 < 0 and h1 < 0, SL[c] <= SL[cur] and DA[c] <= DA[cur]]
        ok = c != cur and all(g)
        table.append((c, float(S[c].mean()), float(dd.mean()), float(se), drho, h0, h1, float(SL[c]), float(DA[c]), g))
        if ok:
            passed.append((float(S[c].mean()), c))
    for t in table:
        print("%-7s 形の外れ %.4f 差 %+.4f (SE %.5f) 順の一致の差 %+.3f 前半 %+.4f 後半 %+.4f スロー %.4f ダッシュ %.4f 関門 %s" % (t[0], t[1], t[2], t[3], t[4], t[5], t[6], t[7], t[8], "".join("○" if x else "×" for x in t[9])))
    new = min(passed)[1] if passed else cur
    print("対象 %d レース（%s〜%s）。今の基準 %s → %s" % (n, start, B.ymd(end, 1), cur, new))
    if new != cur and not dry:
        with open(B.SLIT_CFG_PATH, encoding="utf-8") as f:
            c = json.load(f)
        nid = "s%d" % (int(str(c.get("id", "s1")).lstrip("s") or 1) + 1)
        c.update({"id": nid, "base": new, "since": end})
        c.setdefault("history", []).append({"id": nid, "base": new, "since": end,
                                            "note": "tuneSlit.py（%s〜%s・%dレース）形の外れ %.4f→%.4f" % (start, B.ymd(end, 1), n, float(S[cur].mean()), float(S[new].mean()))})
        with open(B.SLIT_CFG_PATH, "w", encoding="utf-8") as f:
            f.write(json.dumps(c, ensure_ascii=False, indent=2) + "\n")
    return log_line(end, n, cur, new, table, dry, "")


def log_line(end, n, cur, new, table, dry, note):
    if dry:
        return
    best = min(table, key=lambda t: t[1]) if table else None
    line = "| %s | %d | %s | %s | %s | %s |\n" % (
        end, n, cur, new, ("%s %.4f" % (best[0], best[1])) if best else "－", note or ("切り替え" if new != cur else "据え置き"))
    head = "# スリット図の基準の月1見直し（tuneSlit.py）\n\n| 実行日 | レース数 | 前の基準 | 後の基準 | 形の外れが最小の候補 | 結果 |\n|---|---|---|---|---|---|\n"
    old = open(LOG, encoding="utf-8").read() if os.path.exists(LOG) else head
    with open(LOG, "w", encoding="utf-8") as f:
        f.write(old + line)


if __name__ == "__main__":
    main()
