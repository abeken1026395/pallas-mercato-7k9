# -*- coding: utf-8 -*-
"""
buildMakuri4.py

4コースの捲り屋（出走表・見どころの「4捲」の印）の元データを作る
（2026-12-14 けん「案①で4捲みたいな分かりやすい印つけよう」。オープンチャットからの依頼）。
当てるための印ではなく、4コースにまくって勝つ選手がいることを知らせる目印。

入力:
  results/YYYYMMDD.json   艇[].コース・着・登番、決まり手。外部アクセスは無い。

出力:
  docs/data/makuri4.json  出走表（template_racers.html）と見どころ（docs/highlights/index.html）が fetch する。

数え方:
  - 期間は results の最新日から数えて直近365日。
  - 進入コースが4だった走を数える（枠ではない）。欠場（着16）・着の無い走は除く。失格などの着7〜15は分母に残す。
  - その走で1着になり、レースの決まり手が「まくり」か「まくり差し」なら「まくり勝ち」に数える。
  - 平均＝期間中の4コースの全走に対する、まくり勝ちの割合。
  - 捲り屋＝4コースを20走以上していて、まくり勝ちの割合を走数の少なさで割り引いた値
    （ウィルソンの下限・95%）が平均を上回る選手。走数が少ないうちに偶然勝った選手を拾わないため。
"""

import json
import math
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.environ.get("MAKURI4_RESULTS", os.path.join(REPO_ROOT, "results"))
OUT_PATH = os.environ.get("MAKURI4_OUT", os.path.join(REPO_ROOT, "docs", "data", "makuri4.json"))
JST = timezone(timedelta(hours=9))
MIN_N = 20
DAYS = 365
MAKURI = ("まくり", "まくり差し")


def wilson_low(k, n, z=1.96):
    if n <= 0:
        return 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / d


def main():
    files = sorted(f for f in os.listdir(RESULTS_DIR) if f.endswith(".json") and f[:8].isdigit() and len(f) == 13)
    if not files:
        print("makuri4: results が見つからない", file=sys.stderr)
        return 1
    last = datetime.strptime(files[-1][:8], "%Y%m%d")
    start = (last - timedelta(days=DAYS - 1)).strftime("%Y%m%d")
    use = [f for f in files if f[:8] >= start]

    per = defaultdict(lambda: [0, 0])
    tot_n = tot_k = races = 0
    for f in use:
        with open(os.path.join(RESULTS_DIR, f), encoding="utf-8") as fp:
            d = json.load(fp)
        for r in d.get("結果") or []:
            tech = r.get("決まり手")
            if not tech:
                continue
            races += 1
            for b in r.get("艇") or []:
                t = b.get("着")
                if b.get("コース") != 4 or not b.get("登番") or not isinstance(t, int) or not 1 <= t <= 15:
                    continue
                k = 1 if (t == 1 and tech in MAKURI) else 0
                row = per[str(b["登番"])]
                row[0] += 1
                row[1] += k
                tot_n += 1
                tot_k += k
    if tot_n == 0:
        print("makuri4: 4コースの走が0件", file=sys.stderr)
        return 1
    base = tot_k / tot_n
    senshu = {}
    for tb in sorted(per, key=lambda x: int(x) if x.isdigit() else 0):
        n, k = per[tb]
        flag = 1 if (n >= MIN_N and wilson_low(k, n) > base) else 0
        senshu[tb] = [n, k, flag]
    out = {
        "出典": "results/（公式 競走成績）",
        "期間": [use[0][:8], use[-1][:8]],
        "レース数": races,
        "生成": datetime.now(JST).strftime("%Y-%m-%d %H:%M JST"),
        "平均": round(base, 4),
        "平均の分母": tot_n,
        "最低走数": MIN_N,
        "定義": "4コース（進入）から走った回数と、そのうち1着で決まり手が「まくり」「まくり差し」だった回数。"
                "捲り屋＝4コースを20走以上していて、まくり勝ちの割合を走数の少なさで割り引いても（ウィルソンの下限・95%）平均を上回る選手。",
        "形式": "選手[登番] = [4コースの走, まくり勝ち, 捲り屋なら1]",
        "選手": senshu,
    }
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as fp:
        json.dump(out, fp, ensure_ascii=False, separators=(",", ":"))
    nflag = sum(v[2] for v in senshu.values())
    print(f"makuri4: {len(use)}日 {races}レース 4コース{tot_n}走 平均{base:.4f} 選手{len(senshu)}人 捲り屋{nflag}人 → {OUT_PATH} {os.path.getsize(OUT_PATH):,}B")
    return 0


if __name__ == "__main__":
    sys.exit(main())
