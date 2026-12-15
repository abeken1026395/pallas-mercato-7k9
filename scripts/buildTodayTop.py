#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
buildTodayTop.py
トップページ「今日の開催」欄の材料を、小さな公開JSONにまとめる。

入力（すべて公開済み）:
  docs/highlights/highlights.json   当日の全レース（場・レース・締切・企画名・日目・出走選手）
  docs/data/gradeSchedule.json      場ごとの区分（SG/G1/G2/G3）とレディースの印
  docs/data/racerStatsCore.json     選手の female 印（女子戦の判定に使う）
出力:
  docs/data/todayTop.json       highlights.json の日（当日）
  docs/data/todayTopNext.json   highlights_next.json の日（翌日）。夜の処理のあとに作っておき、トップは todayTop.json が
                                昨日のままならこちらを使う。朝の定時起動が飛んでも今日の開催場が出るようにするため（2026-12-15 けん「A」）

トップは約890KBの highlights.json を読まず、このファイル（20KB前後）だけを読む。
予想・確率・判定は入れない。事実（開催・格・企画名・女子の人数・1号艇のイン1着率と走数）だけを入れる。
1号艇のイン1着率と走数は highlights.json の艇の inWinRate・inN をそのまま写す（どちらかが無いレースは入れない）。
1号艇の級別（A1/A2/B1/B2）も highlights.json の艇の 級別 をそのまま写す（それ以外の値は入れない・2026-12-10）。
捲り屋は docs/data/makuri4.json で捲り屋（4コースのまくり勝ちが平均より多い選手）の艇番のリスト（2026-12-14 けん「4捲」）。トップは4コースに入る艇（展示前は4号艇）がこの中にあれば「4捲」を出す。
機番は1号艇から6号艇の順の6つ（無い枠は null・6つとも無いレースは入れない）。トップの「フォロー中の今日」で推しモーターの出るレースを探すのに使う（2026-11-10）。
入力が欠けても落とさない。highlights.json が無いときだけ何も書かずに終わる。
"""

import json
import os
import sys

HL = "docs/highlights/highlights.json"
HL_NEXT = "docs/highlights/highlights_next.json"
GS = "docs/data/gradeSchedule.json"
RS = "docs/data/racerStatsCore.json"
M4 = "docs/data/makuri4.json"
OUT = "docs/data/todayTop.json"
OUT_NEXT = "docs/data/todayTopNext.json"
GRADES = ("SG", "PG1", "G1", "G2", "G3")


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"読めない: {path} ({e})")
        return None


def kiban_of(boats, waku):
    """枠 waku の艇の機番（1から999の整数）。無い・数字でないときは None"""
    b = next((x for x in boats if x.get("枠") == waku), None)
    if not b:
        return None
    s = str(b.get("機番") if b.get("機番") is not None else "").strip()
    if not s.isdigit():
        return None
    n = int(s)
    return n if 1 <= n <= 999 else None


def build(hl):
    day = str(hl.get("開催日") or "")

    gs = load(GS) or {}
    gday = (gs.get("days") or {}).get(day) or {}
    grade = {c: v.get("区分") for c, v in gday.items() if v.get("区分") in GRADES}
    lady = sorted(c for c, v in gday.items() if v.get("レディース"))

    rs = load(RS) or {}
    female = {str(p.get("no")) for p in (rs.get("players") or []) if p.get("female")}

    m4 = load(M4) or {}
    m4s = m4.get("選手") if isinstance(m4.get("選手"), dict) else {}
    makuri = {tb for tb, v in m4s.items() if isinstance(v, list) and len(v) >= 3 and v[2] == 1}

    races = []
    for r in hl["レース"]:
        boats = r.get("艇") or []
        b1 = next((b for b in boats if b.get("枠") == 1), None)
        races.append({
            "場コード": r.get("場コード"),
            "場名": r.get("場名"),
            "レース": r.get("レース"),
            "締切時刻": r.get("締切時刻"),
            "企画名": r.get("企画名") or "",
            "日目": r.get("日目") or "",
            "女子": sum(1 for b in boats if str(b.get("登録番号")) in female),
        })
        if b1 and b1.get("inWinRate") is not None and b1.get("inN"):
            races[-1]["1号艇"] = {"氏名": b1.get("氏名") or "", "inWinRate": b1.get("inWinRate"), "inN": b1.get("inN")}
            if b1.get("級別") in ("A1", "A2", "B1", "B2"):
                races[-1]["1号艇"]["級別"] = b1.get("級別")
        mk = sorted(b.get("枠") for b in boats if b.get("枠") in range(1, 7) and str(b.get("登録番号")) in makuri)
        if mk:
            races[-1]["捲り屋"] = mk
        kiban = [kiban_of(boats, w) for w in range(1, 7)]
        if any(k is not None for k in kiban):
            races[-1]["機番"] = kiban

    out = {
        "開催日": day,
        "生成元": {"highlights": hl.get("生成時刻"), "gradeSchedule": gs.get("updated")},
        "格": grade,
        "レディース": lady,
        "レース": races,
    }
    return out


def write(path, out):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    body = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == body:
                print(f"変化なし: {path}")
                return
    except FileNotFoundError:
        pass
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(body)
    print(f"書き出し: {path} {len(body.encode('utf-8'))}バイト 開催日={out['開催日']} レース={len(out['レース'])} 格={out['格']} レディース={out['レディース']}")


def main():
    hl = load(HL)
    if not hl or not hl.get("レース"):
        print("highlights.json が無いか空のため何もしない")
        return 0
    write(OUT, build(hl))
    nx = load(HL_NEXT)
    if nx and nx.get("レース") and str(nx.get("開催日") or "") > str(hl.get("開催日") or ""):
        write(OUT_NEXT, build(nx))
    else:
        print("翌日分なし（highlights_next.json が無い・空・当日以前）: todayTopNext.json は書かない")
    return 0


if __name__ == "__main__":
    sys.exit(main())
