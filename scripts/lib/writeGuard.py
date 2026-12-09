# -*- coding: utf-8 -*-
"""書き込み前のガード（2026-12-06 Phase 1・けんの裁定の A／A'／B／B'／C）。

比べる相手は「書く直前に取り直した最新の main（origin/main）の版」。作業ツリーの古い版とは比べない
（predictions の上書き31件は、古い版を取り出して「まだ無い」と判断したのが原因だったため）。

型
  A    一度書いたら書き換えない。最新の main に既にあれば書かない（SKIP・既にある）
  A2   追記だけ。最新の main の全行が、新しい版の先頭にそのまま残っていること
  B    積み上げ。前の版からの減りが閾値（%）を超えたら書かない。0件・列の組の違いも書かない
  B2   件数が決まっている。件数が1つでも変われば書かない
  C    日付ごと。同じ日付なら、キーが1つでも消えたら書かない。日付が変われば比べず、
       対象日がファイルの日付欄と一致し、0件でないことだけを見る

判定の結果
  WRITE   書いてよい
  SKIP    書かない（理由つき。A で既にあるときだけ）
  REFUSE  書かない（ガードに落ちた。記録は FAIL）
ファイルごとの型と閾値は guardRules.json（閾値の根拠は Drive・プロジェクトの claude/wfShikiichi.md）。

使い方
  python scripts/lib/writeGuard.py --ref origin/main --new-root <生成物を置いた一時フォルダ> path1 path2 ...
  終了コード：全部 WRITE なら 0、SKIP があり REFUSE が無ければ 10、REFUSE が1つでもあれば 1
"""
import argparse
import csv
import fnmatch
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RULES_PATH = os.path.join(HERE, "guardRules.json")

WRITE, SKIP, REFUSE = "WRITE", "SKIP", "REFUSE"


def load_rules(path=RULES_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)["rules"]


def rule_for(path, rules):
    p = path.replace("\\", "/")
    for r in rules:
        if fnmatch.fnmatch(p, r["path"]):
            return r
    return None


def git_show(ref, path, cwd=None):
    """最新の main の版を返す。無ければ None。git の失敗は握りつぶさずに例外にする。"""
    git_exe = os.environ.get("DZ_GIT", "git")
    exists = subprocess.run([git_exe, "cat-file", "-e", "%s:%s" % (ref, path)], cwd=cwd, capture_output=True)
    if exists.returncode != 0:
        return None
    p = subprocess.run([git_exe, "show", "%s:%s" % (ref, path)], cwd=cwd, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError("git show %s:%s が失敗: %s" % (ref, path, p.stderr.decode("utf-8", "replace")[-200:]))
    return p.stdout


# ---- 数え方 ----

def count_rows(path, data):
    """B・B2 の件数。CSV はデータ行、JSON は rule の records（無ければ「値が単純な dict」）の数。"""
    if path.endswith(".csv"):
        rows = [r for r in csv.reader(io.StringIO(data.decode("utf-8-sig"))) if r]
        return max(0, len(rows) - 1), tuple(rows[0]) if rows else ()
    obj = json.loads(data.decode("utf-8"))
    n = 0

    def walk(x):
        nonlocal n
        if isinstance(x, dict):
            if x and any(not isinstance(v, (dict, list)) for v in x.values()) and \
                    all(not isinstance(v, (dict, list)) or (isinstance(v, list) and all(not isinstance(i, (dict, list)) for i in v))
                        for v in x.values()):
                n += 1
            else:
                for v in x.values():
                    walk(v)
        elif isinstance(x, list):
            if x and all(not isinstance(i, (dict, list)) for i in x):
                n += 1
            else:
                for i in x:
                    walk(i)
    walk(obj)
    shape = tuple(sorted(obj.keys())) if isinstance(obj, dict) else ("<list>",)
    return n, shape


def dated_keys(rule, data):
    """C の (日付欄, キーの集合)。records が list なら keys の値の組、dict ならその鍵。"""
    obj = json.loads(data.decode("utf-8"))
    day = obj.get(rule.get("date", "開催日"))
    recs = obj.get(rule["records"]) if rule.get("records") else obj
    keys = set()
    if isinstance(recs, list):
        for r in recs:
            keys.add(tuple(str(r.get(k)) for k in rule["keys"]))
    elif isinstance(recs, dict):
        keys = {(str(k),) for k in recs}
    else:
        raise ValueError("records の形が分からない: %r" % type(recs).__name__)
    return (str(day) if day is not None else None), keys


# ---- 判定 ----

def judge(path, new, old, rule):
    """(結果, 理由) を返す。new・old はバイト列（old は最新の main の版。無ければ None）。"""
    if rule is None:
        return REFUSE, "ガードの型が決まっていないファイル（guardRules.json に足す）"
    t = rule["type"]
    if new is None or len(new) == 0:
        return REFUSE, "新しい版が空"
    if t == "A":
        if old is not None:
            return SKIP, "既にある（書き換えない）"
        return WRITE, "新しく作る"
    if t == "C":
        d_new, k_new = dated_keys(rule, new)
        m = re.search(r"(\d{8})", os.path.basename(path))
        if m and d_new and d_new.replace("-", "") != m.group(1):
            return REFUSE, "ファイル名の日付 %s と日付欄 %s が違う" % (m.group(1), d_new)
        if not k_new:
            return REFUSE, "0件"
        if old is None:
            return WRITE, "初回（比べる版が無い）・%d件" % len(k_new)
        d_old, k_old = dated_keys(rule, old)
        if d_old != d_new:
            return WRITE, "日付が変わった（%s → %s）・%d件" % (d_old, d_new, len(k_new))
        lost = sorted(k_old - k_new)
        if lost:
            return REFUSE, "同じ日付でキーが消えた（%d件: %s）" % (len(lost), " ".join("-".join(k) for k in lost[:8]))
        return WRITE, "%d → %d件" % (len(k_old), len(k_new))
    if old is None:
        if t in ("B", "B2") and count_rows(path, new)[0] == 0:
            return REFUSE, "0件（初回）"
        return WRITE, "初回（比べる版が無い）"
    if t == "A2":
        if not new.startswith(old):
            return REFUSE, "既存の行が変わった・消えた（追記だけのファイル）"
        return WRITE, "追記 %d バイト" % (len(new) - len(old))
    if t in ("B", "B2"):
        n_old, shape_old = count_rows(path, old)
        n_new, shape_new = count_rows(path, new)
        if n_new == 0:
            return REFUSE, "0件"
        if shape_old != shape_new:
            return REFUSE, "列の組が違う（%s → %s）" % (",".join(shape_old)[:80], ",".join(shape_new)[:80])
        if t == "B2":
            if n_new != n_old:
                return REFUSE, "件数が変わった（%d → %d）" % (n_old, n_new)
            return WRITE, "件数 %d（同じ）" % n_new
        if n_old > 0:
            drop = (n_old - n_new) / n_old * 100.0
            if drop > float(rule["maxDropPct"]):
                return REFUSE, "減りが閾値を超えた（%d → %d・%.2f%% > %s%%）" % (n_old, n_new, drop, rule["maxDropPct"])
        return WRITE, "%d → %d" % (n_old, n_new)
    return REFUSE, "知らない型: %r" % t


def check(paths, ref="origin/main", new_root=".", rules=None, cwd=None):
    rules = rules if rules is not None else load_rules()
    out = []
    for p in paths:
        full = os.path.join(new_root, p)
        new = open(full, "rb").read() if os.path.isfile(full) else None
        old = git_show(ref, p, cwd=cwd)
        res, why = judge(p, new, old, rule_for(p, rules))
        out.append((p, res, why))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="origin/main")
    ap.add_argument("--new-root", default=".")
    ap.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)
    res = check(a.paths, ref=a.ref, new_root=a.new_root)
    for p, r, why in res:
        print("%s %s: %s" % (r, p, why))
    kinds = {r for _, r, _ in res}
    if REFUSE in kinds:
        return 1
    if SKIP in kinds:
        return 10
    return 0


if __name__ == "__main__":
    sys.exit(main())
