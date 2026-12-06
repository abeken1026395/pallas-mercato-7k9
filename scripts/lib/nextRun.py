# -*- coding: utf-8 -*-
"""「次の便で再試行」と書いてよいかを決める（2026-12-06 Phase 1・事故18）。

決まり：失敗したとき、締切までに次の便が予定されているときだけ「次の便で再試行」と書いてよい。
次の便が無い（最後の便だった）なら FAIL として記録し、通知する。次の便があるかを確かめずに書かない。

schedule は "HH:MM" の並び（その日の便の時刻）。日をまたぐ便は "25:00"（翌 1:00）のように 24 を足して書く。
"""
import datetime


def _minutes(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def next_run(now_hhmm, schedule, deadline_hhmm=None):
    """now より後で、締切（あれば）より前の最初の便の時刻を返す。無ければ None。"""
    now = _minutes(now_hhmm)
    dl = _minutes(deadline_hhmm) if deadline_hhmm else None
    later = sorted(_minutes(s) for s in schedule if _minutes(s) > now and (dl is None or _minutes(s) <= dl))
    if not later:
        return None
    m = later[0]
    return "%02d:%02d" % (m // 60, m % 60)


def on_failure(now_hhmm, schedule, deadline_hhmm=None):
    """失敗したときの記録を返す：("SKIP", "次の便 HH:MM で再試行") か ("FAIL", "最後の便で失敗")。"""
    nxt = next_run(now_hhmm, schedule, deadline_hhmm)
    if nxt is None:
        return "FAIL", "最後の便で失敗（次の便が無い）"
    return "SKIP", "次の便 %s で再試行" % nxt


def jst_hhmm(dt=None):
    dt = dt or datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    return dt.strftime("%H:%M")
