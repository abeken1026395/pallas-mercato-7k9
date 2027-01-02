#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""senshuCommentIndex.py — PCに集めている選手コメント（場の出走表）から、掲載日の分を引く。

選手コメントは PC の C:\\Users\\USER\\senshuComment に毎日集めている（リポジトリの外。公開しない）。
各場が「レース当日の出走表」を前の晩に出し、その中の「選手コメント」欄に前日のレース後の談話が載る。

使い道（2026-10-28 けん裁定）:
  1) 夕方便の素材作り（buildKansenkiSource.py --ready-only）で、選手コメント欄のある場は
     「掲載日の出走表（コメント付き）が取れていること」を書く条件に加える。
     デイの場は早い回、ナイターの場は遅い回に、場ごとに自然に分かれる。
  2) 執筆の直前に、掲載日の分を scripts/logs/commentsFor_<掲載日>.json に書き出し、書き手に渡す。
     scripts/logs/ は .gitignore 済み。コメントの原文はリポジトリにも公開ページにも入れない。

選手コメント欄が無い場（桐生＝記者評のみ 等）と、掲載日を特定できない場は対象外。
URL に日付が無い徳山・芦屋・唐津は、本文の日付表記で掲載日の分を選ぶ（2026-12-14 統括支給・HEADER_SITES）。
コメントの置き場が無い環境（GitHub Actions など）では何もしない（条件をかけない）。

使い方:
  python scripts/senshuCommentIndex.py <掲載日YYYYMMDD> [--out <path>]
"""

import io
import json
import os
import re
import sys
import csv
import datetime

ROOT = os.environ.get("SENSHU_COMMENT_ROOT", r"C:\Users\USER\senshuComment")

# 選手コメント欄があり、URL に日付が入っている場（場コード → 集める側のサイト名）。2026-10-28 に実物で確認。
# 1日1ファイル（その日の全レース）に選手コメントが載る場。
COMMENT_SITES = {
    "04": "heiwajima", "06": "hamanako", "07": "gamagori", "08": "tokoname",
    "10": "mikuni", "14": "naruto", "15": "marugame", "16": "kojima",
    "19": "shimonoseki", "20": "wakamatsu", "22": "fukuoka",
}
# レースごとのページ（ajax_yosou.php?targetday=..&race=N）に選手コメントが載る場。PDFは記者の予想文だけなので使わない。
PER_RACE_SITES = {"09": "tsu", "13": "amagasaki"}
# URL に日付が無いが、本文の頭に日付があり、選手本人の談話の欄がある場（2026-12-14 実物で確認）。
# 徳山：PDF の頭に「12月14日（月）３日目」。その日の出走表で、談話は前日のレース後（節間成績が前日まで）。前の晩の21〜22時台に出る。
# 芦屋・唐津：ページ頭に「12/14（mon）」「12/14（月）」。ページはその日の夕方（18時台）に更新され、中身は
#   翌日（掲載日）の分の談話になる。そこで「頭の日付が掲載日」または「頭の日付が掲載日の前日で、前日18時以降に取れたもの」を掲載日の分とする。
HEADER_SITES = {"18": "tokuyama", "21": "ashiya", "23": "karatsu"}
EVENING_HOUR = 18          # 芦屋・唐津で、前日のページを掲載日の分として使える最早の時刻（JST）
EVENING_SITES = ("ashiya", "karatsu")
MATCH_MIN = 0.6            # HEADER_SITES の取り違え防止：掲載日の出走表の登録番号が、選んだ文字にこの割合以上含まれること
# 対象外（2026-10-28・2026-12-14 確認）：多摩川・住之江のPDFは記者の予想文・番組表だけ。桐生は記者評のみ。
# 江戸川・戸田：PDF に選手コメントの欄が無い。宮島：PDF の談話は画像で、文字として取れない。
# 大村：ページの日付は閲覧日で、談話が当日分を逐次追記する形。掲載日の分として締まった時刻を決められない。
PER_RACE_MIN = 12


def available(root=ROOT):
    return os.path.isfile(os.path.join(root, "manifest.jsonl"))


def _rows(root):
    out = []
    with io.open(os.path.join(root, "manifest.jsonl"), "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def _texts(root, site, pub8, rows, per_race):
    """掲載日 pub8 のファイルを (種類, 取った時刻, url, 文字のパス, レース番号) で返す。"""
    out = []
    for r in rows:
        if r.get("site") != site or r.get("status") != 200:
            continue
        url = r.get("url") or ""
        if pub8 not in re.findall(r"20\d{6}", url):
            continue
        rn = None
        if per_race:
            m = re.search(r"ajax_yosou\.php\?targetday=\d{8}&race=(\d+)&req=syussou", url)
            if not m:
                continue
            rn = int(m.group(1))
        tp = os.path.join(root, "text", site, (r.get("sha256") or "")[:16] + ".txt")
        if not os.path.isfile(tp):
            continue
        out.append((r.get("type") or "", r.get("fetchedAt") or "", url, tp, rn))
    return out


def _trim_race_page(t):
    """レースごとのページから「選手コメント」の表だけを切り出す（ページ全体は数十KBあり、書き手に渡すには大きすぎる）。"""
    best = -1
    for m in re.finditer("選手コメント", t):
        if "No." in t[m.end():m.end() + 80]:
            best = m.start()
    if best < 0:
        best = t.rfind("選手コメント")
    if best < 0:
        return ""
    end = t.find("モーターの2連対率上位", best)
    end = end if end > 0 else best + 4000
    return t[best:min(end, best + 4000)]


def _jst(at):
    try:
        return datetime.datetime.strptime((at or "")[:19], "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None


def _prev8(pub8):
    return (datetime.datetime.strptime(pub8, "%Y%m%d") - datetime.timedelta(days=1)).strftime("%Y%m%d")


def _head_date(site, t, pub8):
    """本文の頭にある日付を YYYYMMDD で返す（年は掲載日に近いものを採る）。読めなければ None。"""
    head = t[:400]
    if site == "tokuyama":
        m = re.search(r"(\d{1,2})月(\d{1,2})日", head)
    else:
        m = re.search(r"(?m)^\s*(\d{1,2})/(\d{1,2})[（(]", head)
    if not m:
        return None
    pub = datetime.datetime.strptime(pub8, "%Y%m%d").date()
    for y in (pub.year, pub.year - 1, pub.year + 1):
        try:
            d = datetime.date(y, int(m.group(1)), int(m.group(2)))
        except ValueError:
            continue
        if abs((d - pub).days) <= 2:
            return d.strftime("%Y%m%d")
    return None


def _header_texts(root, site, pub8, rows):
    """HEADER_SITES 用。本文の日付で掲載日の分を選び、(取った時刻, url, 文字のパス) を返す。"""
    out = []
    prev8 = _prev8(pub8)
    since = "%s-%s-%sT00:00" % (prev8[:4], prev8[4:6], prev8[6:])
    for r in rows:
        if r.get("site") != site or r.get("status") != 200:
            continue
        at = r.get("fetchedAt") or ""
        if at < since:
            continue
        tp = os.path.join(root, "text", site, (r.get("sha256") or "")[:16] + ".txt")
        if not os.path.isfile(tp):
            continue
        with io.open(tp, "r", encoding="utf-8", errors="replace") as f:
            t = f.read()
        h = _head_date(site, t, pub8)
        if h == pub8:
            pass
        elif h == prev8 and site in EVENING_SITES:
            dt = _jst(at)
            if dt is None or dt.strftime("%Y%m%d") != prev8 or dt.hour < EVENING_HOUR:
                continue
        else:
            continue
        out.append((at, r.get("url") or "", tp))
    return out


def _entry_tobans(jcd, pub8, root):
    """掲載日のその場の出走表の登録番号（集合）。SITENAMEJAの出走表から読む。無ければ空。"""
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (os.path.join(root, "program", pub8 + ".csv"),
                 os.path.join(here, "..", "docs", "racers", "racers_today.csv")):
        if not os.path.isfile(path):
            continue
        out = set()
        with io.open(path, "r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if (r.get("開催日") or "").strip() == pub8 and (r.get("場コード") or "").strip().zfill(2) == jcd:
                    tb = (r.get("登録番号") or "").strip()
                    if tb:
                        out.add(tb)
        if out:
            return out
    return set()


def _match_rate(jcd, pub8, text, root):
    """選んだ文字に、掲載日の出走表の登録番号がどれだけ含まれるか。出走表が読めなければ None。"""
    tobans = _entry_tobans(jcd, pub8, root)
    if not tobans:
        return None
    return sum(1 for tb in tobans if tb in text) / float(len(tobans))


def comment_for(jcd, pub8, root=ROOT, rows=None):
    """掲載日 pub8 の、その場の出走表（コメント付き）を返す。無ければ None。
    1日1ファイルの場：PDF を優先し、新しく取ったものを使う。
    レースごとの場：1Rから12Rまでそろったときだけ、各レースの新しいものを並べて返す。"""
    jcd = str(jcd).zfill(2)
    per_race = jcd in PER_RACE_SITES
    site = PER_RACE_SITES.get(jcd) or COMMENT_SITES.get(jcd) or HEADER_SITES.get(jcd)
    if not site or not available(root):
        return None
    rows = rows if rows is not None else _rows(root)
    if jcd in HEADER_SITES:
        # 取り違え防止：新しい順に見て、掲載日の出走表の登録番号が6割以上含まれる最初のものを採る
        for at, url, tp in sorted(_header_texts(root, site, pub8, rows), reverse=True):
            with io.open(tp, "r", encoding="utf-8", errors="replace") as f:
                t = f.read()
            rate = _match_rate(jcd, pub8, t, root)
            if rate is not None and rate >= MATCH_MIN:
                return {"site": site, "url": url, "fetchedAt": at, "textPath": tp}
        return None
    cands = _texts(root, site, pub8, rows, per_race)
    if not cands:
        return None
    if per_race:
        latest = {}
        for typ, at, url, tp, rn in cands:
            if rn not in latest or at > latest[rn][0]:
                latest[rn] = (at, url, tp)
        if len(latest) < PER_RACE_MIN:
            return None
        rns = sorted(latest)
        return {"site": site, "url": [latest[k][1] for k in rns], "fetchedAt": max(latest[k][0] for k in rns),
                "textPath": [latest[k][2] for k in rns], "races": rns}
    cands.sort(key=lambda c: ((1 if c[0] == "pdf" else 0), c[1]))
    typ, at, url, tp, _ = cands[-1]
    return {"site": site, "url": url, "fetchedAt": at, "textPath": tp}


def _past_cutoff(pub8, now=None):
    """掲載日の前日の22:30を過ぎたか。0時の締切を守るため、過ぎたらコメント待ちで止めない。"""
    now = now or datetime.datetime.now()
    cut = datetime.datetime.strptime(_prev8(pub8), "%Y%m%d") + datetime.timedelta(hours=22, minutes=30)
    return now >= cut


def missing(jcd, pub8, root=ROOT, rows=None, now=None):
    """書く条件として、コメント待ちにすべきなら True。
    コメント欄の無い場・置き場が無い環境では False（条件をかけない）。
    追加した場（HEADER_SITES）は、掲載日の前日22:30を過ぎても取れなければ False にして書かせ、場コードをログに残す。"""
    j = str(jcd).zfill(2)
    if (j not in COMMENT_SITES and j not in PER_RACE_SITES and j not in HEADER_SITES) or not available(root):
        return False
    if comment_for(jcd, pub8, root, rows) is not None:
        return False
    if j in HEADER_SITES and _past_cutoff(pub8, now):
        print("コメント未取得のまま執筆: 場コード%s（掲載日%s・前日22:30過ぎ）" % (j, pub8), file=sys.stderr)
        return False
    return True


def _prev_venues(pub8):
    """掲載日の前日の commentsFor（同じ形）の venues。無ければ空（前回の談話との答え合わせ用・読むだけ）。"""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "commentsFor_%s.json" % _prev8(pub8))
    if not os.path.isfile(p):
        return {}
    try:
        with io.open(p, "r", encoding="utf-8") as f:
            return json.load(f).get("venues") or {}
    except ValueError:
        return {}


def _first_day_no_comment(parts):
    """1日1ファイルのPDFで、見出しが「…初日」＝節の初日の出走表なら True（前日のレースが無く、談話欄が「－」だけ。
    記者の予想文しか無い場を venues に入れると、書き手が引用を作れず lint FAIL で書けない。2026-12-14 鳴門）。"""
    if len(parts) != 1:
        return False
    head = re.sub(r"\s+", "", parts[0][:400]).split("データ抽出期間")[0]
    return bool(re.search(r"初日$", head))


def main():
    args = sys.argv[1:]
    if not args or not re.fullmatch(r"\d{8}", args[0]):
        raise SystemExit("usage: senshuCommentIndex.py <YYYYMMDD> [--out path]")
    pub8 = args[0]
    out_path = args[args.index("--out") + 1] if "--out" in args else None
    doc = {"date": pub8, "note": "各場の出走表の文字（原文）。使ってよいのは「選手コメント」欄だけ。印・予想・記者の評・買い目は使わない。prevVenues は掲載日の前日の分（前回の談話。答え合わせにだけ使う）。",
           "venues": {}, "prevVenues": _prev_venues(pub8)}
    if available():
        rows = _rows(ROOT)
        for jcd in sorted(set(COMMENT_SITES) | set(PER_RACE_SITES) | set(HEADER_SITES)):
            c = comment_for(jcd, pub8, ROOT, rows)
            if not c:
                continue
            paths = c["textPath"] if isinstance(c["textPath"], list) else [c["textPath"]]
            parts = []
            for i, tp in enumerate(paths):
                with io.open(tp, "r", encoding="utf-8", errors="replace") as f:
                    t = f.read()
                parts.append(("【%dR】\n" % c["races"][i] + _trim_race_page(t)) if "races" in c else t)
            if _first_day_no_comment(parts):
                print("初日の出走表は談話欄が空のため渡さない: 場コード%s（掲載日%s）" % (jcd, pub8), file=sys.stderr)
                continue
            doc["venues"][jcd] = {"source": c["url"], "fetchedAt": c["fetchedAt"], "text": "\n\n".join(parts)}
    body = json.dumps(doc, ensure_ascii=False, indent=1)
    if out_path:
        with io.open(out_path, "w", encoding="utf-8") as f:
            f.write(body)
        print("wrote {} ({} venues)".format(out_path, len(doc["venues"])))
    else:
        print(body)


if __name__ == "__main__":
    main()
