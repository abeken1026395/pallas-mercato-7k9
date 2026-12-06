# -*- coding: utf-8 -*-
"""起動前チェック（2026-12-06 Phase 1・事故1・事故15）。

- Secret：名前だけを受け取り、環境変数が空なら FAIL。値はどこにも出さない（長さも出さない）
- 認証などの確認コマンド：--cmd で渡したコマンドが 0 以外で終わったら FAIL（出力は末尾だけ・Secret は渡さない）
終了コード：全部通れば 0、1つでも落ちれば 1
"""
import argparse
import os
import shlex
import subprocess
import sys


def missing_secrets(names, env=None):
    env = os.environ if env is None else env
    return [n for n in names if not (env.get(n) or "").strip()]


def run_cmd(cmd, timeout=120):
    p = subprocess.run(shlex.split(cmd), capture_output=True, timeout=timeout)
    tail = (p.stdout + p.stderr).decode("utf-8", "replace").strip().splitlines()[-1:] or [""]
    return p.returncode, tail[0][:200]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--secret", action="append", default=[], help="中身が要る環境変数の名前（値は渡さない）")
    ap.add_argument("--cmd", action="append", default=[], help="通らなければならない確認コマンド")
    a = ap.parse_args(argv)
    bad = []
    for n in missing_secrets(a.secret):
        bad.append("Secret %s が空" % n)
    for c in a.cmd:
        rc, tail = run_cmd(c)
        if rc != 0:
            bad.append("確認コマンドが失敗（rc=%d）: %s ／ %s" % (rc, c.split()[0], tail))
    if bad:
        for b in bad:
            print("FAIL " + b)
        return 1
    print("OK 起動前チェック（Secret %d 個・コマンド %d 本）" % (len(a.secret), len(a.cmd)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
