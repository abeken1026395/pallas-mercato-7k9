#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""restoreNames.py — リポジトリの中の仮の文字を、配る直前に本来の表記へ戻す（ランナーの中だけ）。

リポジトリには表記そのものを書かない。対応表と画像の鍵は、配信先のアカウントの設定
（<配信先の名前>-cfg の環境変数 DZ_NAMES）にだけある。

使い方: python3 scripts/lib/restoreNames.py <対象のフォルダかファイル> ...
        --images を付けると scripts/siteImages.enc を docs/ に展開する
        --check  仮の文字が残っていたら非0で終わる ／ --audit  本来の表記のまま書かれたファイルを警告する
必要な環境変数: CLOUDFLARE_API_TOKEN / CLOUDFLARE_ACCOUNT_ID / PROJECT
1つでも欠けたら非0で終わる（戻し切れていないものを配らない）。対応表の中身はログに出さない。
"""
import base64
import io
import json
import os
import pathlib
import subprocess
import sys
import tarfile
import time
import urllib.request

EXT = {".html", ".js", ".mjs", ".json", ".csv", ".xml", ".txt", ".webmanifest", ".css", ".svg", ".jsx"}
ENC = "scripts/siteImages.enc"


def load_conf():
    local = os.environ.get("DZ_NAMES_FILE")  # 手元の試験用
    if local:
        return json.loads(pathlib.Path(local).read_text(encoding="utf-8"))
    for k in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID", "PROJECT"):
        if not os.environ.get(k):
            raise SystemExit("::error::%s が無い" % k)
    url = ("https://api.cloudflare.com/client/v4/accounts/%s/pages/projects/%s-cfg"
           % (os.environ["CLOUDFLARE_ACCOUNT_ID"], os.environ["PROJECT"]))
    err = ""
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ["CLOUDFLARE_API_TOKEN"]})
            with urllib.request.urlopen(req, timeout=30) as r:
                res = json.load(r)["result"]
            raw = res["deployment_configs"]["production"]["env_vars"]["DZ_NAMES"]["value"]
            return json.loads(base64.b64decode(raw).decode("utf-8"))
        except Exception as e:  # 通信の失敗は3回までやり直し、だめなら下で止める
            err = type(e).__name__
            time.sleep(5 * (i + 1))
    raise SystemExit("::error::対応表を読めない（%s）" % err)


def files(targets):
    for t in targets:
        p = pathlib.Path(t)
        if p.is_file():
            yield p
        elif p.is_dir():
            for q in p.rglob("*"):
                if q.is_file() and q.suffix in EXT:
                    yield q
        else:
            raise SystemExit("::error::対象が無い: %s" % t)


def main(argv):
    images = "--images" in argv
    targets = [a for a in argv if not a.startswith("--")]
    conf = load_conf()
    if "--audit" in argv:  # 新しく書かれた本来の表記が残っていないか（止めずに警告だけ出す・語そのものは出さない）
        skip = set(conf.get("auditSkip", []))
        bad = {}
        for i, (a, b) in enumerate(conf["names"]):
            if a in skip:
                continue
            r = subprocess.run(["git", "grep", "-l", "-F", "-e", b], capture_output=True, text=True, encoding="utf-8")
            for f in r.stdout.splitlines():
                bad.setdefault(f, []).append(a)
        for f in sorted(bad)[:20]:
            print("::warning file=%s::仮の文字（%s）で書くべき所がある" % (f, "・".join(bad[f])))
        print("仮の文字にしていないファイル %d 件" % len(bad))
        return
    pairs = [(a.encode("utf-8"), b.encode("utf-8")) for a, b in conf["names"]]
    if len(pairs) < 5 or not all(a and b for a, b in pairs):
        raise SystemExit("::error::対応表が空か足りない")
    if "--check" in argv:  # 仮の文字が1つでも残っていたら配らない
        left = ["%s : %s" % (p, a.decode()) for p in files(targets) for a, _ in pairs if a in p.read_bytes()]
        for x in left[:30]:
            print("残った:", x)
        if left:
            raise SystemExit("::error::仮の文字が %d 件残った" % len(left))
        print("仮の文字 0 件")
        return
    n_files = n_hits = 0
    for p in files(targets):
        s = p.read_bytes()
        t = s
        for a, b in pairs:
            n_hits += t.count(a)
            t = t.replace(a, b)
        if t != s:
            p.write_bytes(t)
            n_files += 1
    print("表記を戻した %d ファイル / %d 箇所" % (n_files, n_hits))
    if images:
        env = dict(os.environ, DZ_IMG_KEY=conf["imageKey"])
        r = subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "200000",
                            "-in", ENC, "-pass", "env:DZ_IMG_KEY"], capture_output=True, env=env)
        if r.returncode != 0:
            raise SystemExit("::error::画像を開けない")
        n = 0
        with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tf:
            for m in tf.getmembers():
                if not m.isfile() or not m.name.startswith("docs/") or ".." in m.name:
                    raise SystemExit("::error::画像の置き場が想定と違う")
                q = pathlib.Path(m.name)
                if q.exists():  # 後から置き直した画像があれば、そちらを優先する
                    continue
                q.parent.mkdir(parents=True, exist_ok=True)
                q.write_bytes(tf.extractfile(m).read())
                n += 1
        print("画像を足した %d 枚" % n)


if __name__ == "__main__":
    main(sys.argv[1:])
