#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lintKansenki.py — 観戦記の事実照合・語彙・禁止表現・構造リント

記事(articles/YYYYMMDD-{jcd}.json)の全数値が同日 source(source/YYYYMMDD.json)の
対応venueに存在する（or 素材2値からの四則演算で到達可能）かを機械照合し、
ハルシネーションを人力査読から機械検査に移す。あわせて他競技語彙・禁止表現・構造を検査。

使い方:
  python scripts/lintKansenki.py                     # 全 articles/*.json を内容検査
  python scripts/lintKansenki.py docs/data/kansenki/articles/20260710-02.json
  python scripts/lintKansenki.py --coverage 20260711 # 網羅性: sourceの全場に記事があるか
  python scripts/lintKansenki.py --coverage          # 全source日付の網羅性を一括検査
1件でもFAILなら非ゼロ終了（執筆フロー最終段で必須実行し、合格までcommitしない）。
網羅性チェックは source(N場)と記事(M場)の乖離＝欠場を機械検知する（07-11のカード欠落の
再発防止。sourceはcronで場が増えて再生成されうるが記事は自動追随しないため）。
前日が非開催（中止・順延）の場は前日成績が永久に空で執筆不能のため、欠場から除外する。

方針: 「数値と語彙の網」に徹する。小整数（レース番号/コース/着/日目/本数等の構造値）は
過剰検知を避けるため広めに許容。率(X.XX/XX.XX)・円・組番など捏造ベクトルを厳格照合。
"""

import io
import os
import re
import csv
import sys
import json
import glob
import datetime
import unicodedata

ART_DIR = "docs/data/kansenki/articles"
SRC_DIR = "docs/data/kansenki/source"
RESULTS_DIR = "results"

# --- 検査2: 他競技・他ギャンブル語彙（競艇語=舟券/万舟/節/水面）---
OTHER_SPORT = ["馬券", "万馬券", "車券", "レコード勝ち", "レコード", "枠連", "馬連", "馬単"]
# 「単勝」は競艇にもある券種で、角度（単勝高配当の1着）の値として素材に入るため許容する（2026-09-22）。
# ゴールは競艇でも使い得るため除外（誤検知回避）。

# --- 検査3: 禁止表現 ---
NAISHIN = ["勝ちたい", "負けられない", "譲れない", "気合", "意地", "焦り", "自信",
           "慎重になる", "慎重に行く", "狙いを定め", "悔し", "執念", "闘志"]
SHIME_KANYOKU = ["答えは水面の上に", "目が離せない", "注目したい", "期待がかか",
                 "どんなドラマ", "勝負の行方"]
BANNED_HIYU = ["目盛り", "物差し"]
AORI = ["激アツ", "大チャンス", "狙い目", "妙味"]

# --- 検査6: 答え合わせの自己評価語（watchPoint導入日以降の記事のみ）---
JIKO_HYOKA = ["的中", "読み通り", "予想通り"]
WATCHPOINT_FROM = "20260812"  # この日付以降の記事に watchPoint 必須

# --- 検査7: 見出し・終止・注目選手・万舟の勝者名（2026-09-22 規則改訂。この日付以降の記事のみ）---
RULES2_FROM = "20260923"
TITLE_MAX = 20
TITLE_HEAD = 4               # 見出しの書き出しの重複判定に使う先頭の字数
TITLE_LOOKBACK = 7           # 同じ場の直近何日と比べるか
DAY_WORD = re.compile(r"^(初日|[0-9０-９]+日目|最終日|準優)")
FOCUS_MIN = 3                # 注目選手（focusRacers）から最低何人を書くか（素材がそれ未満なら全員）
NORACE_WRITE_FROM = "20260922"
TITLE_LEAD_FROM = "20261031"  # この日以降、見出しと本文の1文目が同じ（句読点を除いて一致・1文目が見出しで始まる）なら FAIL  # この日以降、中止明け（前日と日目が同じ場）は網羅の除外にしない
DUP_FROM = "20260922"        # この日以降、同日の他場と「数字と名前を除くと同じ形の文」を共有したら FAIL
DUP_MIN = 12                 # 照合する文の最小字数（短い定型「決まり手は逃げ。」などは除く）
COVERAGE_DUE = (7, 30)       # 網羅の期限＝掲載日のこの時刻(JST)。前夜の夕方便から書き足すため、期限前の未執筆は持ち越し（2026-10-02）
RACERS_CSV = "docs/racers/racers_today.csv"


def load(path):
    with io.open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# 素材からの許容数値集合
# ---------------------------------------------------------------------------
def _fmt(x):
    """floatを比較キー化（6.8と6.80を同一視）。"""
    return round(float(x), 3)


def collect_source_numbers(venue):
    """venue（dict）を再帰走査し、許容数値集合と組番集合を作る。"""
    floats = set()   # 比較用に丸めたfloat
    combos = set()   # 'X-X-X'
    ints = set()     # 整数（大きめの実数：配当・n・登番等）

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, (int, float)) and not isinstance(o, bool):
            floats.add(_fmt(o))
            if float(o).is_integer():
                ints.add(int(o))
        elif isinstance(o, str):
            # 組番
            for m in re.findall(r"\d+-\d+-\d+", o):
                combos.add(m)
            # 文字列中の数値（localRacers summary の "6.80"/"49.33" 等）
            for m in re.findall(r"\d+\.\d+", o):
                floats.add(_fmt(m))
            for m in re.findall(r"\d+", o):
                ints.add(int(m))

    walk(venue)
    # 構造由来: レース数（results長）も許容
    try:
        ints.add(len(venue.get("results", []) or []))
    except Exception:
        pass
    return floats, ints, combos


def derive_pct(v, ints):
    """整数%が素材の整数2値の比率(a/b*100)で到達可能か。
    例: 1/11→9%。任意の積・商は許さない（偽陰性防止のため比率のみ）。"""
    for a in ints:
        for b in ints:
            if b > 0 and a <= b and round(100.0 * a / b) == v:
                return True
    return False


def derive_intsum(v, ints):
    """整数が素材整数2値の和・差で到達可能か（例: 8+4=12）。"""
    for a in ints:
        for b in ints:
            if a + b == v or a - b == v:
                return True
    return False


# ---------------------------------------------------------------------------
# 検査1: 数値照合
# ---------------------------------------------------------------------------
def check_numbers(body, venue):
    floats, ints, combos = collect_source_numbers(venue)
    fails = []

    # (1) 組番 X-X-X
    for m in re.findall(r"\d+-\d+-\d+", body):
        if m not in combos:
            fails.append(("組番", m))

    # (2) 円 配当（"11,850円" / "13170円" / "4万円"）: 素材の配当(int)に直値一致。
    #     3桁区切り（2026-11-13〜）は区切りを外した値で照合する。区切りなしの古い記事もそのまま通す。
    for m in re.findall(r"(\d+)\s*万円", body):
        val = int(m) * 10000
        # "4万円超" 等の概数は素材配当を万位で丸めた表現→[val, val+9999]に実配当があれば許容
        near = any(val <= p <= val + 9999 for p in ints)
        if val not in ints and not near:
            fails.append(("円(万)", m + "万円"))
    for m in re.findall(r"(?<![\d,万])(\d{1,3}(?:,\d{3})+)\s*円", body):
        val = int(m.replace(",", ""))
        if val not in ints:
            fails.append(("円", m + "円"))
    for m in re.findall(r"(?<![\d,万])(\d{3,7})\s*円", body):
        val = int(m)
        if val not in ints:
            fails.append(("円", m + "円"))

    # (3) 小数（率/ST）: X.XX, XX.XX, .XX ── 素材の直値のみ許容（率/STは全て素材に直在するため
    #     任意の四則派生は認めない。これにより捏造率を確実に捕捉する）。
    for m in re.findall(r"(?<![\d-])(\d+\.\d+|\.\d+)", body):
        v = float(m if not m.startswith(".") else "0" + m)
        if _fmt(v) not in floats:
            fails.append(("小数", m))

    # (4) 整数%（"9%"等）: 素材直値 or 素材整数2値の比率(a/b*100)で許容。
    for m in re.findall(r"(?<![\d.])(\d+)\s*%", body):
        v = int(m)
        if _fmt(float(v)) in floats or v in ints or derive_pct(v, ints):
            continue
        fails.append(("整数%", m + "%"))

    # 大整数（>=100）: 素材直値 or 整数2値の和差。年間n(2171等)は ints に直在。
    for m in re.findall(r"(?<![\d.\-,])(\d{1,3}(?:,\d{3})+|\d{3,})(?![\d.\-%,])(?!\s*円)", body):
        v = int(m.replace(",", ""))
        if v in ints or derive_intsum(v, ints):
            continue
        fails.append(("大整数", m))

    return fails


def check_vocab(body):
    return [("他競技語", w) for w in OTHER_SPORT if w in body]


def check_banned(body):
    out = []
    out += [("内心語", w) for w in NAISHIN if w in body]
    out += [("締め常套句", w) for w in SHIME_KANYOKU if w in body]
    out += [("禁止比喩", w) for w in BANNED_HIYU if w in body]
    out += [("煽り", w) for w in AORI if w in body]
    return out


def check_structure(art, venue):
    fails = []
    # racersMentioned の toban が source に存在するか
    src_tobans = set()
    for f in venue.get("focusRacers", []) or []:
        if f.get("toban"):
            src_tobans.add(str(f["toban"]))
    for l in venue.get("localRacers", []) or []:
        if l.get("toban"):
            src_tobans.add(str(l["toban"]))
    sr = venue.get("scoreRank")
    if sr:
        for t in sr.get("top", []) or []:
            if t.get("toban"):
                src_tobans.add(str(t["toban"]))
    # 第2部の出走者も素材内の実在選手（優勝戦の6艇はここにしか出てこない）
    for r in (venue.get("todayProgram") or {}).get("races", []) or []:
        for b in r.get("boats", []) or []:
            if b.get("toban"):
                src_tobans.add(str(b["toban"]))
    ang = venue.get("angles") or {}
    for r in ang.get("races", []) or []:
        if r.get("winnerToban"):
            src_tobans.add(str(r["winnerToban"]))
    for d in ang.get("doubleWinners", []) or []:
        if d.get("toban"):
            src_tobans.add(str(d["toban"]))
    for x in venue.get("setsuStreaks", []) or []:
        if x.get("toban"):
            src_tobans.add(str(x["toban"]))
    for rm in art.get("racersMentioned", []) or []:
        tb = str(rm.get("toban", ""))
        if tb and tb not in src_tobans:
            fails.append(("racer未在", "%s(%s)" % (rm.get("name"), tb)))

    # styleType が styleHistory直近3と重複していないか（初日=展望型は例外）
    st = art.get("styleType")
    hist = venue.get("styleHistory", []) or []
    day1 = (venue.get("dayNum") == 1)
    if st in hist[:3] and not (day1 and st == "展望型"):
        fails.append(("型連続", "%s ∈ styleHistory%s" % (st, hist[:3])))
    return fails


def check_watchpoint(art, venue, ymd):
    """観察点フィールドと自己評価語の検査（WATCHPOINT_FROM 以降の記事のみ）。"""
    fails = []
    if ymd < WATCHPOINT_FROM:
        return fails
    wp = art.get("watchPoint")
    if not isinstance(wp, str) or not wp.strip():
        fails.append(("watchPoint欠", "文字列で必須（観察点1文）"))
        return fails
    if len(wp) > 80:
        fails.append(("watchPoint長", "%d字 > 80字" % len(wp)))
    fails += check_numbers(wp, venue)
    fails += check_vocab(wp)
    fails += check_banned(wp)
    for w in JIKO_HYOKA:
        if w in (art.get("body", "") + wp):
            fails.append(("自己評価語", w))
    return fails


def _sentences(body):
    return [x for x in re.split(r"(?<=。)", (body or "").replace("\n", "")) if x.strip()]


def check_rules2(art, venue, ymd, jcd):
    """2026-09-22 改訂分。見出し・同じ終止の3連続・注目選手の人数・万舟の勝者名。"""
    fails = []
    if ymd < RULES2_FROM:
        return fails
    title = (art.get("title") or "").strip()
    vname = venue.get("venue") or ""
    if len(title) > TITLE_MAX:
        fails.append(("見出し長", "%d字 > %d字" % (len(title), TITLE_MAX)))
    if vname and title.startswith(vname):
        fails.append(("見出し頭", "場名で始まる: %s" % title))
    if DAY_WORD.match(title):
        fails.append(("見出し頭", "日目で始まる: %s" % title))
    head = title[:TITLE_HEAD]
    if len(head) == TITLE_HEAD:
        others = []
        for p in glob.glob(os.path.join(ART_DIR, "%s-*.json" % ymd)):
            if os.path.basename(p) != "%s-%s.json" % (ymd, jcd):
                others.append(p)
        d = datetime.datetime.strptime(ymd, "%Y%m%d")
        for k in range(1, TITLE_LOOKBACK + 1):
            pd = (d - datetime.timedelta(days=k)).strftime("%Y%m%d")
            p = os.path.join(ART_DIR, "%s-%s.json" % (pd, jcd))
            if os.path.exists(p):
                others.append(p)
        for p in others:
            try:
                t = (load(p).get("title") or "").strip()
            except Exception:
                continue
            if t[:TITLE_HEAD] == head:
                fails.append(("見出し被り", "%s と先頭%d字が同じ（%s）" % (os.path.basename(p), TITLE_HEAD, head)))
    ends = [x.rstrip("。」）")[-2:] for x in _sentences(art.get("body", ""))]
    run = 1
    for i in range(1, len(ends)):
        run = run + 1 if ends[i] == ends[i - 1] else 1
        if run == 3:
            fails.append(("終止3連続", "「%s。」が3文続く" % ends[i]))
    focus = [str(f.get("toban")) for f in (venue.get("focusRacers") or []) if f.get("toban")]
    # 前日の万舟で1着だった選手は名前を書けない（runbook 手順3）。人数の勘定から外す（2026-09-23）。
    manshu = set()
    for r in (venue.get("angles") or {}).get("races", []) or []:
        if any(t.get("type") == "万舟" for t in (r.get("tags") or [])) and r.get("winnerToban"):
            manshu.add(str(r["winnerToban"]))
    writable_focus = [t for t in focus if t not in manshu]
    need = min(FOCUS_MIN, len(writable_focus))
    got = {str(rm.get("toban")) for rm in (art.get("racersMentioned") or [])} & set(writable_focus)
    if len(got) < need:
        fails.append(("注目選手不足", "名前を書ける focusRacers から %d人 < %d人" % (len(got), need)))
    body = art.get("body", "")
    mentioned = {str(rm.get("toban")) for rm in (art.get("racersMentioned") or [])}
    for r in (venue.get("angles") or {}).get("races", []) or []:
        if any(t.get("type") == "万舟" for t in (r.get("tags") or [])):
            nm = re.sub(r"[\s　]", "", r.get("winner") or "")
            if (nm and nm in body.replace("　", "")) or str(r.get("winnerToban")) in mentioned:
                fails.append(("万舟の勝者名", "%sR の1着 %s" % (r.get("rno"), nm)))
    if ymd >= TITLE_LEAD_FROM and title:
        norm = lambda x: re.sub(r"[\s　、。，．,.・「」『』（）()!！?？]", "", x)
        first = next((x for x in body.split("\n") if x.strip() and not x.strip().startswith("■")), "")
        first = re.split(r"(?<=。)", first)[0]
        if norm(title) and norm(first).startswith(norm(title)):
            fails.append(("見出しと1文目", "1文目が見出しの繰り返し: %s" % first[:30]))
    # きょうの注目レース（§4.9・2026-10-30 けん裁定）：最後の■小見出しと watchPoint に、きょうのレース番号を入れる
    rnos = {int(r.get("rno")) for r in ((venue.get("todayProgram") or {}).get("races") or []) if str(r.get("rno", "")).isdigit()}
    if ymd >= TITLE_LEAD_FROM and rnos:
        def has_rno(s):
            return any(int(x) in rnos for x in re.findall(r"(?<!\d)(\d{1,2})R", s or ""))
        heads = [x.strip() for x in body.split("\n") if x.strip().startswith("■")]
        if not heads or not has_rno(heads[-1]):
            fails.append(("注目レース", "最後の■小見出しにきょうのレース番号がない: %s" % (heads[-1][:20] if heads else "■なし")))
        if not has_rno(art.get("watchPoint")):
            fails.append(("注目レース", "watchPoint にきょうのレース番号がない"))
    return fails


DUP_PREFS = ("北海道", "青森", "岩手", "宮城", "秋田", "山形", "福島", "茨城", "栃木", "群馬", "埼玉", "千葉",
             "東京", "神奈川", "新潟", "富山", "石川", "福井", "山梨", "長野", "岐阜", "静岡", "愛知", "三重",
             "滋賀", "京都", "大阪", "兵庫", "奈良", "和歌山", "鳥取", "島根", "岡山", "広島", "山口", "徳島",
             "香川", "愛媛", "高知", "福岡", "佐賀", "長崎", "熊本", "大分", "宮崎", "鹿児島", "沖縄")


def _dup_norm(sent, names):
    """数字と選手名・場名・都道府県名（支部）・級別を記号に置き換えた、文の形（2026-09-22 県と級を追加）。"""
    x = sent
    for n in sorted(names, key=len, reverse=True):
        if n:
            x = x.replace(n, "〈名〉")
    for p in sorted(DUP_PREFS, key=len, reverse=True):
        x = x.replace(p, "〈県〉")
    x = re.sub(r"[ABＡＢ][12１２]", "〈級〉", x)
    x = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", x)   # 3桁区切りの有無で形が変わらないように
    return re.sub(r"[0-9０-９.．]+", "〈数〉", x)


def _dup_shapes(art):
    names = set()
    for rm in art.get("racersMentioned", []) or []:
        nm = rm.get("name") or ""
        names.add(nm)
        names.add(re.sub(r"[\s　]", "", nm))
    names.add(art.get("venue") or "")
    out = set()
    for x in re.split(r"(?<=。)", (art.get("body") or "").replace("\n", "")):
        x = x.strip()
        if len(x) >= DUP_MIN:
            out.add(_dup_norm(x, names))
    return out


def check_dup(art, ymd, jcd):
    """同日の他場の記事と、数字と名前を除くと同じ形の文を共有していないか（2026-09-22）。"""
    fails = []
    if ymd < DUP_FROM:
        return fails
    mine = _dup_shapes(art)
    for p in sorted(glob.glob(os.path.join(ART_DIR, "%s-*.json" % ymd))):
        if os.path.basename(p) == "%s-%s.json" % (ymd, jcd):
            continue
        try:
            other = load(p)
        except Exception:
            continue
        for shp in sorted(mine & _dup_shapes(other)):
            fails.append(("場間同型文", "%s と同じ形: %s" % (os.path.basename(p), shp[:40])))
    return fails


def _comments_for(ymd):
    """scripts/logs/commentsFor_<掲載日>.json を読む。無い・壊れていれば None（その環境では談話の検査をしない）。"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "commentsFor_%s.json" % ymd)
    if not os.path.isfile(path):
        return None
    try:
        d = load(path)
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def _norm_quote(s):
    """空白と全角半角の差（NFKC）を除いた比較用の文字列。"""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s or ""))


def check_quote_source(art, ymd, jcd):
    """検査8b: 「談話の引用」が、渡した原文（venues / prevVenues の text）に無ければ FAIL（2026-12-14）。
    談話の引用＝同じ文の中に「（<場名>の出走表より）」が付いた「」『』の中身。commentsFor が無い環境では何もしない。"""
    cf = _comments_for(ymd)
    if cf is None:
        return []
    name = art.get("venue") or ""
    if not name:
        return []
    texts = []
    for key in ("venues", "prevVenues"):
        v = (cf.get(key) or {}).get(jcd)
        if isinstance(v, dict):
            texts.append(_norm_quote(v.get("text")))
    mark = re.compile(r"[（(]" + re.escape(name) + r"の出走表より[）)]")
    fails = []
    for sent in re.split(r"[。\n]", art.get("body", "")):
        if not mark.search(sent):
            continue
        for q in re.findall(r"「([^「」]*)」|『([^『』]*)』", sent):
            quote = q[0] or q[1]
            nq = _norm_quote(quote)
            if nq and not any(nq in t for t in texts):
                fails.append(("原文に無い引用", "「%s」は渡した談話（%s）の原文に無い（記者の文・書き手の言葉の可能性。kansenkiRules §5.10）" % (quote, jcd)))
    return fails


def warn_kaiawase(art, ymd, jcd):
    """WARN: prevVenues にその場があり、記事に出る選手の名前が前回の談話に含まれるのに、答え合わせの段落（「<数字>日のレース後」）が無い。
    FAIL にはしない。commentsFor が無い環境では何も出さない。"""
    cf = _comments_for(ymd)
    if cf is None:
        return []
    pv = (cf.get("prevVenues") or {}).get(jcd)
    if not isinstance(pv, dict):
        return []
    text = _norm_quote(pv.get("text"))
    hit = False
    for rm in art.get("racersMentioned", []) or []:
        n = _norm_quote(rm.get("name"))
        if n and n in text:
            hit = True
            break
    if not hit:
        return []
    if re.search(r"[0-9０-９]+日のレース後", art.get("body", "")):
        return []
    return [("答え合わせなし", "前回の談話（prevVenues）に名前が出る選手を記事に出しているのに、「<日>日のレース後に…」の答え合わせの段落が無い（kansenkiRules §5.10）")]


def check_comment_use(art, ymd, jcd):
    """検査8: 選手コメントを渡した場の記事に、引用（「（<場名>の出走表より）」）が1つも無ければ FAIL（2026-12-14）。
    渡した記録は scripts/logs/commentsFor_<掲載日>.json（PC の外には無い）。無い環境（Actions 等）では何もしない。"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "commentsFor_%s.json" % ymd)
    if not os.path.isfile(path):
        return []
    try:
        venues = load(path).get("venues") or {}
    except ValueError:
        return []
    if jcd not in venues:
        return []
    name = art.get("venue") or ""
    body = art.get("body", "")
    if name and re.search(r"[（(]" + re.escape(name) + r"の出走表より[）)]", body):
        return []
    return [("コメント引用なし", "選手コメントを渡した場（%s）なのに「（%sの出走表より）」の引用が1つも無い（kansenkiRules §5.10）" % (jcd, name))]


def lint_article(art_path):
    fn = os.path.basename(art_path)
    m = re.match(r"(\d{8})-(\d{2})\.json$", fn)
    if not m:
        return None
    ymd, jcd = m.group(1), m.group(2)
    art = load(art_path)
    src_path = os.path.join(SRC_DIR, ymd + ".json")
    if not os.path.exists(src_path):
        return (fn, [("素材欠", "source/%s.json なし" % ymd)])
    src = load(src_path)
    venue = next((v for v in src.get("venues", []) if v.get("jcd") == jcd), None)
    if venue is None:
        return (fn, [("素材欠", "source に jcd=%s なし" % jcd)])
    body = art.get("body", "")
    fails = []
    fails += check_numbers(body, venue)
    fails += check_vocab(body)
    fails += check_banned(body)
    fails += check_structure(art, venue)
    fails += check_watchpoint(art, venue, ymd)
    fails += check_rules2(art, venue, ymd, jcd)
    fails += check_dup(art, ymd, jcd)
    fails += check_comment_use(art, ymd, jcd)
    fails += check_quote_source(art, ymd, jcd)
    return (fn, fails)


def prev_day8(ymd):
    """YYYYMMDD の前日を YYYYMMDD で返す。"""
    d = datetime.datetime.strptime(ymd, "%Y%m%d") - datetime.timedelta(days=1)
    return d.strftime("%Y%m%d")


def prev_day_race_count(ymd, jcd):
    """前日 results/YYYYMMDD.json に入っている当該場のレース数。
    ファイル自体が無ければ None（＝判定不能）。中止と取得漏れを区別できないため、
    ファイル不在のときは除外の根拠にしない。"""
    path = os.path.join(RESULTS_DIR, prev_day8(ymd) + ".json")
    if not os.path.exists(path):
        return None
    data = load(path)
    lst = data.get("結果") if isinstance(data, dict) else data
    n = 0
    for r in lst or []:
        if (r.get("場コード") or r.get("レース場コード")) == jcd:
            n += 1
    return n


def postponed(ymd, jcd, day_num):
    """前日の素材でこの場の dayNum が今日と同じなら、前日は中止・順延（2026-09-22）。"""
    p = os.path.join(SRC_DIR, prev_day8(ymd) + ".json")
    if not day_num or not os.path.exists(p):
        return False
    for pv in load(p).get("venues", []) or []:
        if pv.get("jcd") == jcd:
            return pv.get("dayNum") == day_num
    return False


def coverage_now():
    """網羅の期限判定に使う現在時刻（JST・naive）。KANSENKI_NOW（YYYYMMDDHHMM）で上書きできる。"""
    ov = os.environ.get("KANSENKI_NOW")
    if ov:
        return datetime.datetime.strptime(ov, "%Y%m%d%H%M")
    return datetime.datetime.utcnow() + datetime.timedelta(hours=9)


def before_due(ymd, now=None):
    """掲載日 ymd の網羅の期限（COVERAGE_DUE）より前か。"""
    due = datetime.datetime(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]), *COVERAGE_DUE)
    return (now or coverage_now()) < due


def csv_venues(ymd):
    """出走表CSVにある掲載日 ymd の場コード（CSVがその日の行を持たなければ空）。"""
    out = set()
    if not os.path.exists(RACERS_CSV):
        return out
    with io.open(RACERS_CSV, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if (row.get("開催日") or "").strip() == ymd and row.get("場コード"):
                out.add(str(row.get("場コード")).strip().zfill(2))
    return out


def check_coverage(ymd):
    """網羅性チェック: source/YYYYMMDD.json の全venueに記事があるか。
    源泉(source)は cron で場が増えて再生成されうる（不完全CSV時点の暫定sourceが後で
    完全CSVに差し替わる）。記事は人が書く自動追随しない生成物なので、source(N場)と
    記事(M場)が乖離するとカードに穴が開く。それを機械検知する（欠場=FAIL）。

    ただし前日が非開催（中止・順延）の場は除外する。buildKansenkiSource.py は前日を
    カレンダー前日固定で引くため、前日非開催の場は results が空のまま埋まらず、
    kansenki_pubplan.py の writable()（results非空 or 初日）が恒久的に False になる
    ＝執筆不能。これは「一部書いて一部欠けた」乖離ではなく構造上の欠なので FAIL に
    しない（実例: 20260812-03 江戸川。8/11が非開催で results/20260811.json に0件）。
    判定は「初日でない」かつ「前日 results が存在し当該場のレースが0件」のときのみ。

    戻り値: 記事0本の日は None、それ以外は {"miss": [...], "excused": [...], "venues": n}
    """
    src_path = os.path.join(SRC_DIR, ymd + ".json")
    if not os.path.exists(src_path):
        return {"miss": [("素材欠", "source/%s.json なし" % ymd)],
                "excused": [], "venues": 0}
    src = load(src_path)
    venues = src.get("venues", []) or []
    present, miss, excused = [], [], []
    for v in venues:
        jcd = v.get("jcd")
        name = v.get("venue", "")
        if os.path.exists(os.path.join(ART_DIR, "%s-%s.json" % (ymd, jcd))):
            present.append(jcd)
            continue
        day1 = (v.get("dayNum") == 1) or (v.get("dayLabel") == "初日")
        if (not day1) and prev_day_race_count(ymd, jcd) == 0 and not (
                ymd >= NORACE_WRITE_FROM and postponed(ymd, jcd, v.get("dayNum"))):
            excused.append("%s-%s(%s) 前日%sが非開催＝前日成績なしで執筆不能"
                           % (ymd, jcd, name, prev_day8(ymd)))
            continue
        miss.append(("記事欠", "%s-%s(%s) の記事が無い" % (ymd, jcd, name)))
    # 出走表にあるのに素材に入っていない場（夕方便は結果がそろった場だけを素材に入れ、
    # 残りは夜の便が足す。足されないまま朝になった場をここで捕える。2026-10-02）。
    have = {str(v.get("jcd")) for v in venues}
    for jcd in sorted(csv_venues(ymd) - have):
        miss.append(("素材欠", "%s-%s 出走表にあるのに素材に無い" % (ymd, jcd)))
    # その日の記事が1本も無ければ「観戦記非運用日」としてスキップ（欠場検知の対象外）。
    # 「一部書いたのに一部欠けている」乖離だけを捕える設計。0本は執筆自体の未着手で別問題。
    if not present:
        return None
    # 期限（掲載日 07:30 JST）より前の欠けは、後の便で書き足す途中なので持ち越し扱い（2026-10-02）。
    pending = []
    if miss and before_due(ymd):
        pending, miss = miss, []
    return {"miss": miss, "excused": excused, "venues": len(venues), "pending": pending}


def run_coverage(ymds):
    """指定日（複数可）の網羅性チェック。1日でも欠場があれば非ゼロ終了。
    記事0本の日はSKIP（非運用日）。日付省略時は全source日付を対象にする。"""
    if not ymds:
        ymds = sorted(re.match(r"(\d{8})\.json$", os.path.basename(p)).group(1)
                      for p in glob.glob(os.path.join(SRC_DIR, "*.json"))
                      if re.match(r"\d{8}\.json$", os.path.basename(p)))
    total_fail = checked = 0
    for ymd in ymds:
        res = check_coverage(ymd)
        if res is None:
            print("SKIP 網羅 %s（当日記事0本＝観戦記非運用日）" % ymd)
            continue
        checked += 1
        if res["miss"]:
            total_fail += 1
            print("FAIL 網羅 %s" % ymd)
            for cat, tok in res["miss"]:
                print("   [%s] %s" % (cat, tok))
        elif res.get("pending"):
            print("PASS 網羅 %s（期限前：未執筆 %d件は後の便へ持ち越し）"
                  % (ymd, len(res["pending"])))
            for cat, tok in res["pending"]:
                print("   [持ち越し・%s] %s" % (cat, tok))
        elif res["excused"]:
            print("PASS 網羅 %s（source全%d場中 %d場は執筆不能で除外）"
                  % (ymd, res["venues"], len(res["excused"])))
        else:
            print("PASS 網羅 %s（source全%d場に記事あり）" % (ymd, res["venues"]))
        for tok in res["excused"]:
            print("   [除外] %s" % tok)
    print("---")
    print("網羅結果: 検査%d日 / FAIL %d 日" % (checked, total_fail))
    sys.exit(1 if total_fail else 0)


def main():
    args = sys.argv[1:]
    if args and args[0] == "--coverage":
        run_coverage(args[1:])
        return
    if args:
        paths = args
    else:
        paths = sorted(glob.glob(os.path.join(ART_DIR, "*.json")))
    total_fail = 0
    for p in paths:
        r = lint_article(p)
        if r is None:
            continue
        fn, fails = r
        if fails:
            total_fail += 1
            print("FAIL %s" % fn)
            for cat, tok in fails:
                print("   [%s] %s" % (cat, tok))
        else:
            print("PASS %s" % fn)
        mm = re.match(r"(\d{8})-(\d{2})\.json$", fn)
        if mm:
            for cat, tok in warn_kaiawase(load(p), mm.group(1), mm.group(2)):
                print("WARN %s [%s] %s" % (fn, cat, tok))
    print("---")
    print("結果: %d/%d PASS / FAIL %d" % (len(paths) - total_fail, len(paths), total_fail))
    sys.exit(1 if total_fail else 0)


if __name__ == "__main__":
    main()
