# -*- coding: utf-8 -*-
"""最新の main に対してガードを通してから commit・push する（2026-12-06 Phase 1）。

`git pull --rebase -X theirs` の置き換え。-X theirs は、同時に書いた相手の変更を黙って上書きするので使わない。

手順
  1. 生成物は、あらかじめ作業ツリーの外の一時フォルダ（--stage）に置いておく
  2. git fetch origin main
  3. 作業ツリーを origin/main にそろえる（この clone の中だけの操作。履歴は書き換えない。
     タスク専用の clone か Actions の runner でだけ使う。Code の作業フォルダでは使わない）
  4. 一時フォルダの生成物を置き、writeGuard で最新の main と比べる
  5. 通ったファイルだけを名前で git add し、commit して push（force は使わない）
  6. push が断られたら（その間に誰かが push した）2 からやり直す。--tries 回で通らなければ FAIL

終了コード：0 = push した／10 = 書くものが無かった（SKIP・理由を表示）／1 = FAIL
"""
import argparse
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import writeGuard  # noqa: E402


GIT = os.environ.get("DZ_GIT", "git")  # タスクスケジューラでは PATH に git が無いことがあるので、絶対パスを渡せるようにする


def git(args, cwd, check=True):
    p = subprocess.run([GIT] + args, cwd=cwd, capture_output=True)
    out = p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")
    if check and p.returncode != 0:
        raise RuntimeError("git %s が失敗: %s" % (" ".join(args), out[-300:]))
    return p.returncode, out


def _blob(repo, ref, path):
    """ref にある path の中身（改行を変えない生のバイト列）。無ければ空。"""
    p = subprocess.run([GIT, "show", "%s:%s" % (ref, path)], cwd=repo, capture_output=True)
    return p.stdout if p.returncode == 0 else b""


def safe_push(repo, stage, paths, message, branch="main", tries=3, rules=None, log=print, appends=None):
    """(終了コード, 理由, 書いたファイル) を返す。
    appends = {パス: 足す行の文字列}：記録（health/runs/*.jsonl）のように、取り直した最新の版の末尾に足すもの。"""
    appends = appends or {}
    paths = list(paths) + [p for p in appends if p not in paths]
    for i in range(1, tries + 1):
        git(["fetch", "origin", branch], repo)
        git(["checkout", "-q", "--force", "-B", "safepush-work", "origin/" + branch], repo)
        for p, text in appends.items():
            # 土台は作業ツリーではなく、git に入っている版（blob）を使う（2026-12-20）。
            # PC は core.autocrlf=true のため、作業ツリーの jsonl は改行が CRLF に変わっている。
            # それを土台に足すと、ガード（A2 追記だけ）が「既存の行が変わった」と断り、
            # 12/18〜12/20 の dailyBfiles の記録が main に1行も載らなかった。
            base = _blob(repo, "origin/" + branch, p)
            dst = os.path.join(stage, p)
            os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
            with open(dst, "wb") as f:
                f.write(base + text.encode("utf-8"))
        res = writeGuard.check(paths, ref="origin/" + branch, new_root=stage, rules=rules, cwd=repo)
        for p, r, why in res:
            log("  %s %s: %s" % (r, p, why))
        refused = [(p, why) for p, r, why in res if r == writeGuard.REFUSE]
        if refused:
            return 1, "ガードに落ちた: " + " / ".join("%s（%s）" % x for x in refused), []
        todo = [p for p, r, _ in res if r == writeGuard.WRITE]
        if not todo:
            return 10, "書くものが無い（" + " / ".join("%s: %s" % (p, why) for p, _, why in res) + "）", []
        for p in todo:
            dst = os.path.join(repo, p)
            os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
            shutil.copyfile(os.path.join(stage, p), dst)
        git(["add", "--"] + todo, repo)
        rc, _ = git(["diff", "--cached", "--quiet"], repo, check=False)
        if rc == 0:
            return 10, "最新の main と同じ中身（変更なし）", []
        git(["commit", "-q", "-m", message], repo)
        rc, out = git(["push", "origin", "HEAD:" + branch], repo, check=False)
        if rc == 0:
            _, sha = git(["rev-parse", "--short", "HEAD"], repo)
            log("push した（%d 回目・%s）" % (i, sha.strip()))
            return 0, "push した（%d 回目）" % i, todo
        log("push が断られた（%d 回目）。最新を取り直してやり直す: %s" % (i, out.strip().splitlines()[-1] if out.strip() else ""))
    return 1, "push が %d 回とも断られた" % tries, []


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--stage", required=True)
    ap.add_argument("--message", required=True)
    ap.add_argument("--branch", default="main")
    ap.add_argument("--tries", type=int, default=3)
    ap.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)
    code, why, done = safe_push(os.path.abspath(a.repo), os.path.abspath(a.stage), a.paths, a.message, a.branch, a.tries)
    print(("OK " if code == 0 else "SKIP " if code == 10 else "FAIL ") + why)
    return code


if __name__ == "__main__":
    sys.exit(main())
