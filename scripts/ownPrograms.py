# -*- coding: utf-8 -*-
"""SITENAMEJAが持っている生データから、BoatraceOpenAPI v2 と同じ形の番組表・直前情報を作る。

BoatraceOpenAPI/programs・previews（v2）の配信が 2026-12-01 から止まったため、
v2 を直接取っていた処理（1マークの見立て・M8・検証ページ）はここを先に通す。

  ・番組表  ＝ docs/racers/racers_today.csv（公式から毎日作っている出走表）。
             CSV に無い項目（レースの格・距離・体重・支部と出身の番号）だけ
             boatraceopenapi/api v1（結果・直前情報の取得元と同じ）から足す。
  ・直前情報 ＝ preview/YYYYMMDD.json（v1 から毎日作っている直前情報）を読み替える。
その日の分が無いときは None を返す（呼び出し側で従来の取得元に回す）。
"""
import csv
import datetime
import re
import unicodedata
import io
import json
import os
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(ROOT, "docs", "racers", "racers_today.csv")
PREVIEW_DIR = os.path.join(ROOT, "preview")
V1 = "https://raw.githubusercontent.com/boatraceopenapi/api/gh-pages/docs/v1/{0}/{1}.json"
KYU = {"A1": 1, "A2": 2, "B1": 3, "B2": 4}


def _n(x):
    """全角の英数字を半角に（v2 の表記に合わせる）。"""
    return unicodedata.normalize("NFKC", x or "")


def _name(x):
    return re.sub(r"\s+", " ", _n(x)).strip()


def _f(x):
    try:
        return float(x)
    except Exception:
        return None


def _i(x):
    try:
        return int(float(x))
    except Exception:
        return None


def _v1_programs(hd):
    """v1 の番組表を {(場,R): race} で返す。取れなければ {}。"""
    try:
        req = urllib.request.Request(V1.format(hd[:4], hd), headers={"User-Agent": "data-seme/1.0"})
        j = json.loads(urllib.request.urlopen(req, timeout=40).read().decode("utf-8"))
    except Exception as e:
        print("v1 programs miss", hd, e)
        return {}
    out = {}
    for jcd, st in ((j.get("programs") or {}).get("stadiums") or {}).items():
        for rno, r in (st.get("races") or {}).items():
            out[(int(jcd), int(rno))] = r
    return out


def programs_for(hd, csv_text=None, strict=False):
    """その日の番組表を v2 の形 {"programs": [...]} で返す。CSV が別の日なら None。
    strict=True（pv2/ に書き残すとき）は、v1 と全レースがそろって一致したときだけ返す
    （1:21 の更新では一部の場が欠けていた日がある・12/2 実測 132/144R）。"""
    if csv_text is None:
        try:
            with open(CSV_PATH, encoding="utf-8-sig") as f:
                csv_text = f.read()
        except Exception:
            return None
    races = {}
    for r in csv.DictReader(io.StringIO(csv_text.lstrip("﻿"))):
        if r.get("開催日") != hd:
            continue
        k = (int(r["場コード"]), int(str(r["レース"]).rstrip("R")))
        p = races.setdefault(k, {
            "race_date": "%s-%s-%s" % (hd[:4], hd[4:6], hd[6:]),
            "race_stadium_number": k[0], "race_number": k[1],
            "race_closed_at": "%s-%s-%s %s:00" % (hd[:4], hd[4:6], hd[6:], r["締切時刻"]),
            "race_grade_number": None, "race_title": _n(r["節名"]), "race_subtitle": _n(r["企画名"]),
            "race_distance": None, "boats": []})
        p["boats"].append({
            "racer_boat_number": _i(r["枠"]), "racer_name": _name(r["氏名"]), "racer_number": _i(r["登録番号"]),
            "racer_class_number": KYU.get(r["級別"]), "racer_branch_number": None,
            "racer_birthplace_number": None, "racer_age": _i(r["年齢"]), "racer_weight": None,
            "racer_flying_count": _i(r["F数"]), "racer_late_count": _i(r["L数"]),
            "racer_average_start_timing": _f(r["平均ST"]),
            "racer_national_top_1_percent": _f(r["全国勝率"]), "racer_national_top_2_percent": _f(r["全国2連率"]),
            "racer_national_top_3_percent": _f(r["全国3連率"]), "racer_local_top_1_percent": _f(r["当地勝率"]),
            "racer_local_top_2_percent": _f(r["当地2連率"]), "racer_local_top_3_percent": _f(r["当地3連率"]),
            "racer_assigned_motor_number": _i(r["モーターNo"]),
            "racer_assigned_motor_top_2_percent": _f(r["モーター2連率"]),
            "racer_assigned_motor_top_3_percent": _f(r["モーター3連率"]),
            "racer_assigned_boat_number": _i(r["ボートNo"]),
            "racer_assigned_boat_top_2_percent": _f(r["ボート2連率"]),
            "racer_assigned_boat_top_3_percent": _f(r["ボート3連率"])})
    if not races:
        return None
    v1 = _v1_programs(hd)  # CSV に無い項目だけ足す
    if strict and set(v1) != set(races):
        print("own programs incomplete", hd, len(races), "v1", len(v1))
        return None
    for k, p in races.items():
        r1 = v1.get(k) or {}
        p["race_grade_number"] = r1.get("grade_number")
        p["race_distance"] = r1.get("distance")
        rs = r1.get("racers") or {}
        for b in p["boats"]:
            x = rs.get(str(b["racer_boat_number"])) or {}
            if x.get("number") == b["racer_number"]:
                b["racer_weight"] = x.get("weight")
                b["racer_branch_number"] = x.get("branch_number")
                b["racer_birthplace_number"] = x.get("birthplace_number")
        p["boats"].sort(key=lambda b: b["racer_boat_number"] or 0)
    return {"programs": [races[k] for k in sorted(races)]}


def previews_for(hd, finished_only=False):
    """preview/YYYYMMDD.json を v2 の直前情報の形 {"previews": [...]} にする。無ければ None。
    finished_only=True（pv2/ に書き残すとき）は、その日が終わった（JST で前日以前）ときだけ返す。"""
    today = (datetime.datetime.utcnow() + datetime.timedelta(hours=9)).strftime("%Y%m%d")
    if finished_only and hd >= today:
        return None
    try:
        with open(os.path.join(PREVIEW_DIR, hd + ".json"), encoding="utf-8") as f:
            j = json.load(f)
    except Exception:
        return None
    out = []
    for x in j.get("直前情報") or []:
        out.append({
            "race_date": x.get("date"), "race_stadium_number": x.get("stadium_number"),
            "race_number": x.get("race_number"), "race_wind": x.get("wind_speed"),
            "race_wind_direction_number": x.get("wind_direction_number"), "race_wave": x.get("wave_height"),
            "race_weather_number": x.get("weather_number"), "race_temperature": x.get("air_temperature"),
            "race_water_temperature": x.get("water_temperature"),
            "boats": [{"racer_boat_number": b.get("entry_number"), "racer_course_number": b.get("course_number"),
                       "racer_start_timing": b.get("start_timing"), "racer_weight": b.get("weight"),
                       "racer_weight_adjustment": b.get("weight_adjustment"),
                       "racer_exhibition_time": b.get("exhibition_time"),
                       "racer_tilt_adjustment": b.get("tilt_adjustment")}
                      for b in sorted(x.get("racers") or [], key=lambda b: b.get("entry_number") or 0)]})
    return {"previews": out} if out else None
