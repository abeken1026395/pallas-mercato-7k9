# -*- coding: utf-8 -*-
"""公式の期別成績ファイル（fanYYMM.txt）から docs/data/racerStats.json を作る（2026-12-17）。

経緯
  racerStats.json は 2026後期（fan2604）の値を 7/29 に入れたきりで、作り直す手順が無かった
  （racerStatsMeta.json に「元データは未特定」とあった）。期替わりで級別・勝率を入れ替えるために作る。

元データ
  https://www.boatrace.jp/static_extra/pc_static/download/data/kibetsu/fanYYMM.lzh
  1選手1行・416バイト固定長・Shift_JIS（cp932）・改行 CRLF。ファイル名の YYMM は期の直前の年月
  （fan2604 = 2026後期〔7〜12月適用〕、fan2610 = 2027前期〔1〜6月適用〕）。

並び（バイト位置。0始まり）— fan2604 と、7/29 に入れた racerStats.json の全1,643人の照合で確かめる
   0- 3 登番 / 4-19 氏名（全角8字・全角空白で詰め）/ 20-34 カナ（半角）/ 35-38 支部 / 39-40 級別
  41 年号（S/H など）/ 42-47 生年月日 YYMMDD / 48 性別（1=男・2=女）/ 49-50 年齢 / 51-53 身長 / 54-55 体重
  56-57 血液型 / 58-61 勝率（小数2桁）/ 62-65 複勝率（小数2桁）/ 66-68 1着回数 / 69-71 2着回数
  72-74 出走回数 / 75-76 優出回数 / 77-78 優勝回数 / 79-81 平均ST（小数2桁）
  82-159 コース別 13バイト×6（進入回数3・複勝率4・平均ST3・平均スタート順位3）
  160-161 前期級別 / 162-163 前々期級別 / 164-165 前々々期級別 / 166-169 前期能力指数 / 170-173 今期能力指数
  174-177 年 / 178 期（1=前期・2=後期）/ 179-186 算出期間（自）/ 187-194 算出期間（至）/ 195-197 養成期
  198-401 コース別 34バイト×6（1〜6着回数 各3・F 2・L0 2・L1 2・K0 2・K1 2・S0 2・S1 2・S2 2）
  402-409 コースなし（L0・L1・K0・K1 各2）/ 410-415 出身地（全角3字）

作る項目（racerStats.json の27キー。キーの順も 7/29 の版と同じ）
  power = 今期能力指数（170-173）
  c1  = コース別の 1着回数 ÷ 進入回数（%・小数1桁・Python の round）。進入0なら null
  out = 3〜6コースの 1着回数の和 ÷ 進入回数の和（%・小数1桁）。進入0なら null
  並び順は 勝率の高い順、同じ勝率は登番の小さい順（7/29 の版と同じ）

使い方
  python3 scripts/buildRacerStatsFromFan.py --fan fan2610.txt --out docs/data/racerStats.json
  python3 scripts/buildRacerStatsFromFan.py --fan fan2604.txt --verify docs/data/racerStats.json
    （--verify は書かずに照合だけする。1件でも違えば終了コード1）
"""
import argparse
import json
import os
import re
import sys
import unicodedata

REC_LEN = 416
ERA = {"M": "明治", "T": "大正", "S": "昭和", "H": "平成", "R": "令和"}
KEYS = ["no", "name", "kana", "branch", "home", "female", "birth", "yousei", "rank", "age", "height",
        "weight", "blood", "prevrank", "prev2rank", "power", "win", "fukusho", "syutsu", "win1", "win2",
        "yusyo", "yusyutsu", "avgst", "f", "c1", "out"]


def pct(num, den):
    if den == 0:
        return None
    # 7/29 の版と同じ丸め（Python の round。ちょうど半分は偶数側に寄る：6.25 → 6.2）
    return round(num * 100 / den, 1)


def s(rec, a, b):
    return rec[a:b].decode("cp932").strip()


def n(rec, a, b):
    t = s(rec, a, b)
    if not t.isdigit():
        raise ValueError("数字でない %d-%d: %r" % (a, b, t))
    return int(t)


def dec2(rec, a, b):
    return n(rec, a, b) / 100.0


def parse_record(rec):
    if len(rec) != REC_LEN:
        raise ValueError("長さが %d（%d のはず）" % (len(rec), REC_LEN))
    no = s(rec, 0, 4)
    if not (len(no) == 4 and no.isdigit()):
        raise ValueError("登番が不正: %r" % no)
    era = s(rec, 41, 42)
    if era not in ERA:
        raise ValueError("%s 年号が不明: %r" % (no, era))
    ymd = s(rec, 42, 48)
    birth = "%s%d年%d月%d日" % (ERA[era], int(ymd[0:2]), int(ymd[2:4]), int(ymd[4:6]))
    sex = s(rec, 48, 49)
    if sex not in ("1", "2"):
        raise ValueError("%s 性別が不明: %r" % (no, sex))
    entries = [n(rec, 82 + 13 * i, 85 + 13 * i) for i in range(6)]
    firsts = [n(rec, 198 + 34 * i, 201 + 34 * i) for i in range(6)]
    fcount = sum(n(rec, 216 + 34 * i, 218 + 34 * i) for i in range(6))
    p = {
        "no": no,
        "name": s(rec, 4, 20).replace("\u3000", ""),
        "kana": unicodedata.normalize("NFKC", s(rec, 20, 35)),
        "branch": s(rec, 35, 39),
        "home": s(rec, 410, 416).replace("\u3000", ""),
        "female": sex == "2",
        "birth": birth,
        "yousei": str(n(rec, 195, 198)),
        "rank": s(rec, 39, 41),
        "age": n(rec, 49, 51),
        "height": n(rec, 51, 54),
        "weight": n(rec, 54, 56),
        "blood": s(rec, 56, 58),
        "prevrank": s(rec, 160, 162),
        "prev2rank": s(rec, 162, 164),
        "power": "%.2f" % dec2(rec, 170, 174),
        "win": dec2(rec, 58, 62),
        "fukusho": dec2(rec, 62, 66),
        "syutsu": n(rec, 72, 75),
        "win1": n(rec, 66, 69),
        "win2": n(rec, 69, 72),
        "yusyo": n(rec, 77, 79),
        "yusyutsu": n(rec, 75, 77),
        "avgst": "%.2f" % dec2(rec, 79, 82),
        "f": fcount,
        "c1": [pct(firsts[i], entries[i]) for i in range(6)],
        "out": pct(sum(firsts[2:]), sum(entries[2:])),
    }
    meta = {"year": s(rec, 174, 178), "ki": s(rec, 178, 179), "from": s(rec, 179, 187), "to": s(rec, 187, 195)}
    return p, meta


def parse_file(path):
    raw = open(path, "rb").read()
    recs = [r for r in raw.split(b"\r\n") if r]
    players, metas = [], set()
    for r in recs:
        p, m = parse_record(r)
        players.append(p)
        metas.add(tuple(sorted(m.items())))
    if len(metas) != 1:
        raise ValueError("期・算出期間が行ごとに違う: %r" % metas)
    nos = [p["no"] for p in players]
    if len(set(nos)) != len(nos):
        raise ValueError("登番の重複がある")
    players.sort(key=lambda x: (-x["win"], x["no"]))
    return players, dict(metas.pop())


def verify(players, ref_path):
    ref = json.load(open(ref_path, encoding="utf-8"))["players"]
    bad = 0
    if [p["no"] for p in players] != [p["no"] for p in ref]:
        a, b = {p["no"] for p in players}, {p["no"] for p in ref}
        print("並びか顔ぶれが違う：fan だけ %d 人・正本だけ %d 人" % (len(a - b), len(b - a)))
        bad += 1
    by = {p["no"]: p for p in players}
    diffs = {}
    for r in ref:
        p = by.get(r["no"])
        if p is None:
            continue
        if list(r.keys()) != KEYS:
            diffs.setdefault("(キーの並び)", []).append(r["no"])
        for k in KEYS:
            if p.get(k) != r.get(k):
                diffs.setdefault(k, []).append((r["no"], r.get(k), p.get(k)))
    for k, v in diffs.items():
        bad += 1
        print("違う項目 %s: %d 人 例 %s" % (k, len(v), v[:3]))
    print("照合 %d 人・違う項目 %d" % (len(ref), len(diffs)))
    return bad == 0


def fan_code(path):
    base = os.path.basename(path)
    m = re.match(r"(fan\d{4})\.txt$", base)
    if not m:
        raise ValueError("ファイル名が fanYYMM.txt でない: %r" % base)
    return m.group(1)


def ki_label(meta):
    if meta["ki"] not in ("1", "2"):
        raise ValueError("期が不明: %r" % meta["ki"])
    return "%s%s" % (meta["year"], "前期" if meta["ki"] == "1" else "後期")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fan", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--out")
    g.add_argument("--verify")
    a = ap.parse_args()
    players, meta = parse_file(a.fan)
    print("fan %s：%d 人・%s年 %s期・算出 %s〜%s" % (a.fan, len(players), meta["year"], meta["ki"], meta["from"], meta["to"]))
    if a.verify:
        ok = verify(players, a.verify)
        ref = json.load(open(a.verify, encoding="utf-8"))
        for k, want in (("fan", fan_code(a.fan)), ("期", ki_label(meta))):
            if k in ref and ref[k] != want:
                print("違う項目 %s: %r（fan からは %r）" % (k, ref[k], want))
                ok = False
        return 0 if ok else 1
    if len(players) < 1000:
        print("選手が %d 人しかいない。書かない" % len(players))
        return 1
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump({"fan": fan_code(a.fan), "期": ki_label(meta), "players": [{k: p[k] for k in KEYS} for p in players]},
                  f, ensure_ascii=False, separators=(",", ":"))
    print("wrote", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
