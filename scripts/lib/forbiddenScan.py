# -*- coding: utf-8 -*-
"""失敗を隠す書き方を数える（2026-12-06 Phase 1・事故3・4）。

対象：.github/workflows/*.yml と scripts/ の .py・.ps1・.sh。コメント行は数えない。
パターン：continue-on-error: true ／ || true・|| : ／ 2>/dev/null ／ -ErrorAction SilentlyContinue ／
          except の次の行が pass・continue ／ set +e ／ rebase -X theirs ／ datetime.date.<today 以外>()
Phase 3 で WF ごとに直していく。直し終えるまでは --baseline（今の行の一覧）に無い「新しく増えた行」だけを FAIL にする。
終了コード：増えた行が無ければ 0、あれば 1
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
LINE_PATTERNS = [
    ("continue-on-error", re.compile(r"^\s*continue-on-error:\s*true\b")),
    ("|| true", re.compile(r"\|\|\s*(true|:)\s*($|[;#)])")),
    ("2>/dev/null", re.compile(r"2>\s*/dev/null")),
    ("SilentlyContinue", re.compile(r"-ErrorAction\s+SilentlyContinue", re.I)),
    ("set +e", re.compile(r"^\s*set \+e\b")),
    ("rebase -X theirs", re.compile(r"rebase\b.*-X\s*theirs|-X\s*theirs.*rebase")),
    ("壊れた日付関数", re.compile(r"datetime\.date\.(?!today\b)[a-z_]+\(\)")),
]
EXCEPT = re.compile(r"^\s*except\b.*:\s*$")
PASS = re.compile(r"^\s*(pass|continue)\s*$")


def is_comment(path, line):
    s = line.strip()
    if path.endswith((".py", ".sh", ".yml", ".yaml", ".ps1")) and s.startswith("#"):
        return True
    return False


def scan_file(path, rel):
    hits = []
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    for i, line in enumerate(lines):
        if is_comment(path, line):
            continue
        for name, rx in LINE_PATTERNS:
            if rx.search(line):
                hits.append({"file": rel, "line": i + 1, "kind": name, "text": line.strip()[:160]})
        if path.endswith(".py") and EXCEPT.match(line) and i + 1 < len(lines) and PASS.match(lines[i + 1]):
            hits.append({"file": rel, "line": i + 1, "kind": "except→pass/continue", "text": line.strip()[:160]})
    return hits


def scan(root=ROOT):
    out = []
    targets = [(".github/workflows", (".yml", ".yaml")), ("scripts", (".py", ".ps1", ".sh"))]
    for sub, exts in targets:
        base = os.path.join(root, sub)
        for d, _, files in os.walk(base):
            for fn in sorted(files):
                if fn.endswith(exts):
                    p = os.path.join(d, fn)
                    if os.path.abspath(p) == os.path.abspath(__file__):
                        continue
                    out += scan_file(p, os.path.relpath(p, root).replace("\\", "/"))
    return out


def key(h):
    return "%s|%s|%s" % (h["file"], h["kind"], h["text"])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", help="今ある行の一覧（JSON）。これに無い行だけを FAIL にする")
    ap.add_argument("--write-baseline", help="今の一覧をこのファイルに書く")
    a = ap.parse_args(argv)
    hits = scan()
    kinds = {}
    for h in hits:
        kinds[h["kind"]] = kinds.get(h["kind"], 0) + 1
    print("禁止パターン 計 %d 行: %s" % (len(hits), " ／ ".join("%s %d" % kv for kv in sorted(kinds.items()))))
    if a.write_baseline:
        with open(a.write_baseline, "w", encoding="utf-8") as f:
            json.dump(sorted({key(h) for h in hits}), f, ensure_ascii=False, indent=0)
        return 0
    base = set()
    if a.baseline:
        with open(a.baseline, encoding="utf-8") as f:
            base = set(json.load(f))
    new = [h for h in hits if key(h) not in base]
    for h in new:
        print("FAIL 新しく増えた: %s:%d [%s] %s" % (h["file"], h["line"], h["kind"], h["text"]))
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
