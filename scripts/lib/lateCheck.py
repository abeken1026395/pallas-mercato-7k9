# -*- coding: utf-8 -*-
"""定時起動の遅れを確かめる（2026-12-13 Phase 3）。

GitHub の定時起動は何時間も遅れることがある。12/12 の実測：
- 締切一覧（定時 JST 23:45）が翌日 16:12 に動き、「翌日」を 1 日先に取って締切 0 件で FAIL
- 実況天候（定時 JST 07:47）が翌日 04:37 に動き、展示前なので 0 場で FAIL
どちらも仕組みの故障ではなく「時刻がずれた実行」。決めた時刻から大きく遅れた実行は、
理由つきの SKIP にして中身を動かさない（次の定時で動く）。手動起動（workflow_dispatch）は止めない。

使い方（WF の最初の手順）：
  python3 scripts/lib/lateCheck.py --slots 07:47,13:17 --max-late-min 90
  python3 scripts/lib/lateCheck.py --slots 23:45 --skip-window 12:00-20:30 --window-reason "翌日の出走表がまだ公開されていない時間帯"
--skip-window は、遅れの長さではなく「動いても中身が作れない時間帯」で見送るとき（締切一覧は定時がほぼ毎日
数時間遅れるので、遅れの長さで切ると毎日見送りになる。12/2〜12/12 の10回中、成功7回は JST 21:39〜09:56、失敗3回は 12:46〜16:12）。
GITHUB_OUTPUT に skip=0/1・reason・slotDate（定時の日付 YYYYMMDD）・slotNext（その翌日）を書く。
"""
import argparse
import datetime
import os
import sys

JST = datetime.timezone(datetime.timedelta(hours=9))


def latest_slot(now, slots):
    """now 以前で一番近い定時（JST の datetime）。前日の定時も候補にする。"""
    cands = []
    for back in (0, 1):
        day = (now - datetime.timedelta(days=back)).date()
        for s in slots:
            h, m = map(int, s.split(":"))
            t = datetime.datetime(day.year, day.month, day.day, h, m, tzinfo=JST)
            if t <= now:
                cands.append(t)
    return max(cands)


def in_window(now, window):
    a, b = window.split("-")
    m = now.hour * 60 + now.minute
    ha, ma = map(int, a.split(":"))
    hb, mb = map(int, b.split(":"))
    return ha * 60 + ma <= m < hb * 60 + mb


def judge(now, slots, max_late_min, event, window=None, window_reason=""):
    slot = latest_slot(now, slots)
    late = int((now - slot).total_seconds() // 60)
    out = {"slotDate": slot.strftime("%Y%m%d"),
           "slotNext": (slot + datetime.timedelta(days=1)).strftime("%Y%m%d"),
           "lateMin": str(late), "skip": "0", "reason": ""}
    if event != "schedule":
        return out
    if window and in_window(now, window):
        out["skip"] = "1"
        out["reason"] = "%s（%s）に動いたので見送り。定時 %s から %d時間%d分遅れ（次の定時で動く）" % (
            window_reason or "見送りの時間帯", window, slot.strftime("%m/%d %H:%M"), late // 60, late % 60)
    elif max_late_min is not None and late > max_late_min:
        out["skip"] = "1"
        out["reason"] = "定時 %s から %d時間%d分遅れて起動したので見送り（次の定時で動く）" % (
            slot.strftime("%m/%d %H:%M"), late // 60, late % 60)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--slots", required=True, help="JST の定時 HH:MM をカンマ区切り")
    ap.add_argument("--max-late-min", type=int)
    ap.add_argument("--skip-window", help="JST の HH:MM-HH:MM。この時間帯に動いた定時起動は見送る")
    ap.add_argument("--window-reason", default="")
    ap.add_argument("--now", help="試験用 YYYY-MM-DDTHH:MM（JST）")
    ap.add_argument("--event", default=os.environ.get("GITHUB_EVENT_NAME", ""))
    a = ap.parse_args(argv)
    now = (datetime.datetime.strptime(a.now, "%Y-%m-%dT%H:%M").replace(tzinfo=JST)
           if a.now else datetime.datetime.now(JST))
    if a.max_late_min is None and not a.skip_window:
        ap.error("--max-late-min か --skip-window のどちらかが要る")
    out = judge(now, [s.strip() for s in a.slots.split(",") if s.strip()], a.max_late_min, a.event,
                a.skip_window, a.window_reason)
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a", encoding="utf-8") as f:
            for k, v in out.items():
                f.write("%s=%s\n" % (k, v))
    if out["skip"] == "1":
        print("::notice::SKIP %s" % out["reason"])
    print("定時 %s・遅れ %s分・skip=%s" % (out["slotDate"], out["lateMin"], out["skip"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
