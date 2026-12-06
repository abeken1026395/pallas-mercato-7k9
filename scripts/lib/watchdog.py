# -*- coding: utf-8 -*-
"""見張り役（2026-12-06 Phase 1・事故6・7・14・16）。

health/runs/<今日>.jsonl を expectedJobs.json の期待リストと突き合わせ、
「OK でない job」が1つでもあれば自分を FAIL（終了コード1）にする。FAIL は Actions の失敗メールでけんに届く。

OK でないもの
  - 期限（by）を過ぎたのに記録が無い（事故6：定時の不発火・PC の停止）
  - 最後の記録が FAIL
  - 最後の記録が SKIP で、その job に認めた SKIP の理由（okSkip）のどれにも当たらない
期待リストの job は since（その日から見張る）を持つ。Phase 2・3 で記録を出すように移した job から since を入れる。
--test-fail を付けると、わざと FAIL する（失敗メールが届くかの確認用・事故7）。
"""
import argparse
import datetime
import json
import os
import sys

JST = datetime.timezone(datetime.timedelta(hours=9))
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
EXPECTED = os.path.join(HERE, "expectedJobs.json")
RUNS_DIR = os.path.join(ROOT, "health", "runs")
WEEK = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def load_records(day8, runs_dir=RUNS_DIR):
    p = os.path.join(runs_dir, day8 + ".jsonl")
    if not os.path.isfile(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def due(job, now):
    if not job.get("since") or now.strftime("%Y-%m-%d") < job["since"]:
        return False
    days = job.get("days", "daily")
    if days != "daily" and WEEK[now.weekday()] not in days:
        return False
    return now.strftime("%H:%M") >= job["by"]


def check(expected, records, now):
    """[(job, 判定, 理由)] を返す。判定は OK か NG。"""
    out = []
    for job in expected:
        if not due(job, now):
            continue
        mine = [r for r in records if r.get("job") == job["job"]]
        if not mine:
            out.append((job["job"], "NG", "%s までに記録が無い（起動していない・PC が止まっている など）" % job["by"]))
            continue
        last = mine[-1]
        st, why = last.get("status"), last.get("reason") or ""
        if st == "OK":
            out.append((job["job"], "OK", "件数 %s" % last.get("count")))
        elif st == "SKIP" and any(w in why for w in job.get("okSkip", [])):
            out.append((job["job"], "OK", "SKIP（認めた理由）: " + why))
        elif st == "SKIP":
            out.append((job["job"], "NG", "認めていない SKIP: " + why))
        else:
            out.append((job["job"], "NG", "FAIL: " + why))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--test-fail", action="store_true")
    ap.add_argument("--now", help="試験用 YYYY-MM-DDTHH:MM（JST）")
    ap.add_argument("--expected", default=EXPECTED)
    ap.add_argument("--runs-dir", default=RUNS_DIR)
    a = ap.parse_args(argv)
    now = datetime.datetime.strptime(a.now, "%Y-%m-%dT%H:%M").replace(tzinfo=JST) if a.now else datetime.datetime.now(JST)
    with open(a.expected, encoding="utf-8") as f:
        expected = json.load(f)["jobs"]
    res = check(expected, load_records(now.strftime("%Y%m%d"), a.runs_dir), now)
    for job, j, why in res:
        print("%s %s: %s" % (j, job, why))
    ng = [r for r in res if r[1] == "NG"]
    if a.test_fail:
        print("FAIL 試験のためにわざと失敗させた（失敗メールが届くかの確認）")
        return 1
    if ng:
        print("FAIL OK でない job が %d 本" % len(ng))
        return 1
    print("OK 見張りの対象 %d 本（期限前・見張り開始前を除く）" % len(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
