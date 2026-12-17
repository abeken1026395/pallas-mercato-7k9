# -*- coding: utf-8 -*-
"""期替わりに、選手図鑑の期首成績（racerStats.json と core／detail）を新しい期の公式ファイルで作り直す（2026-12-17）。

毎朝 updateRacerStatsKibetsu.yml から呼ぶ。今日（JST）に当たる期のファイル名を決め、
racerStats.json の "fan" と同じなら何もしない（SKIP）。違えば次の順で作り直す。

  1. 今の期のファイル（racerStats.json の "fan"）と、新しい期のファイルを公式から取る
  2. 今の期のファイルから作った物が、今の racerStats.json と全員・全項目で一致するか確かめる
     （一致しなければ、公式のファイルの並びが変わった。書かずに FAIL）
  3. 新しい期のファイルで racerStats.json を作り、期の名前が日付の期と合うか確かめる
  4. buildRacerStatsSplit.py で core／detail を作り直す
  5. 3ファイルを --stage に写す（書き込みは呼び出し側が safePush で行う）

期とファイル名（ファイル名は期の直前の年月で付く）
  1〜6月に使う期（前期）= 前年10月の fanYY10 ／ 7〜12月に使う期（後期）= その年4月の fanYY04

終了コード：0 = 作り直した／10 = 同じ期で何もしない（SKIP）／1 = FAIL
"""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import buildRacerStatsFromFan as fanlib  # noqa: E402

URL = "https://www.boatrace.jp/static_extra/pc_static/download/data/kibetsu/{fan}.lzh"
UA = "Mozilla/5.0 boatrace-data-collector"
JST = datetime.timezone(datetime.timedelta(hours=9))
FILES = ("docs/data/racerStats.json", "docs/data/racerStatsCore.json", "docs/data/racerStatsDetail.json")


def target_for(day):
    """(ファイル名, 期の名前) を返す。"""
    if day.month <= 6:
        return "fan%02d10" % ((day.year - 1) % 100), "%d前期" % day.year
    return "fan%02d04" % (day.year % 100), "%d後期" % day.year


def fetch(fan, workdir):
    lzh = os.path.join(workdir, fan + ".lzh")
    req = urllib.request.Request(URL.format(fan=fan), headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read()
    if len(body) < 10000:
        raise RuntimeError("%s.lzh が小さすぎる（%d バイト）" % (fan, len(body)))
    with open(lzh, "wb") as f:
        f.write(body)
    subprocess.run(["lha", "-xq", lzh], cwd=workdir, check=True)
    txt = os.path.join(workdir, fan + ".txt")
    if not os.path.isfile(txt):
        raise RuntimeError("%s.lzh の中に %s.txt が無い" % (fan, fan))
    print("取得 %s（%d バイト）" % (fan, len(body)))
    return txt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True)
    ap.add_argument("--today", help="YYYYMMDD（試験用）")
    a = ap.parse_args()
    day = datetime.datetime.strptime(a.today, "%Y%m%d").date() if a.today else datetime.datetime.now(JST).date()
    fan, ki = target_for(day)
    rs_path = os.path.join(ROOT, FILES[0])
    cur = json.load(open(rs_path, encoding="utf-8"))
    cur_fan = cur.get("fan")
    if not cur_fan:
        print("FAIL racerStats.json に fan が無い")
        return 1
    if cur_fan == fan:
        print("SKIP 同じ期（%s・%s）" % (fan, cur.get("期")))
        return 10
    print("期替わり：%s → %s（%s）" % (cur_fan, fan, ki))
    work = tempfile.mkdtemp(prefix="kibetsu")
    try:
        old_txt = fetch(cur_fan, work)
        new_txt = fetch(fan, work)
        old_players, _ = fanlib.parse_file(old_txt)
        if not fanlib.verify(old_players, rs_path):
            print("FAIL 今の期（%s）から作った物が今の racerStats.json と一致しない。公式のファイルの並びが変わった可能性" % cur_fan)
            return 1
        players, meta = fanlib.parse_file(new_txt)
        got_ki = fanlib.ki_label(meta)
        if got_ki != ki:
            print("FAIL %s の中身の期が %s（日付からは %s）" % (fan, got_ki, ki))
            return 1
        if len(players) < 1000:
            print("FAIL 選手が %d 人しかいない" % len(players))
            return 1
        with open(rs_path, "w", encoding="utf-8") as f:
            json.dump({"fan": fan, "期": ki, "players": [{k: p[k] for k in fanlib.KEYS} for p in players]},
                      f, ensure_ascii=False, separators=(",", ":"))
        subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "buildRacerStatsSplit.py")], cwd=ROOT, check=True)
        for rel in FILES:
            dst = os.path.join(a.stage, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(os.path.join(ROOT, rel), dst)
        print("OK %s（%s・%d 人）" % (fan, ki, len(players)))
        with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a", encoding="utf-8") as f:
            f.write("fan=%s\nki=%s\ncount=%d\n" % (fan, ki, len(players)))
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=False)


if __name__ == "__main__":
    sys.exit(main())
