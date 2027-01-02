#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 配信WF（deployCloudflare.yml）の中だけで動く。restoreNames.py でこのファイル自身の仮の文字を戻してから実行する。
import os, pathlib, re
proj = os.environ["PROJECT"]
# 作業メモ（.md）は配らない（ページからは読まれていない・リポジトリの手がかりが書いてある）
md = [p for p in pathlib.Path("/tmp/site").rglob("*.md") if p.is_file()]
for p in md:
    p.unlink()
print(f"作業メモ（.md）を外した {len(md)} 件")
old_base = "https://ownerhost0.github.io/pallas-mercato-7k9/"
new_base = "https://" + proj + ".pages.dev/"
pairs = [
    (old_base, new_base),
    ("sitehostold.pages.dev", proj + ".pages.dev"),
    ("\\.sitehostold\\.pages\\.dev", "\\." + proj + "\\.pages\\.dev"),
]
n_files = n_hits = 0
for p in pathlib.Path("/tmp/site").rglob("*"):
    if p.suffix not in (".html", ".js", ".xml", ".txt", ".webmanifest") or not p.is_file():
        continue
    s = p.read_text(encoding="utf-8", errors="surrogateescape")
    t = s
    for a, b in pairs:
        t = t.replace(a, b)
    # コピー検知の「旧URL（github.io）なら本物」の条件は、配信先では常に偽。
    # 条件ごと false にして、リポジトリの持ち主名・リポジトリ名をページに残さない（2026-10-24 けん「1塞ごう」）
    t = re.sub(r'location\.hostname\s*===\s*"ownerhost0\.github\.io"\s*&&\s*location\.pathname\.indexOf\("/pallas-mercato-7k9/"\)\s*===\s*0', "false", t)
    if p.name == "sw.js":
        t = t.replace('"pallas-mercato-7k9-v1"', '"dz-v1"')
    # 実験場の一覧は GitHub のAPIでサンプルを探す。配信先ではAPIを呼ばない（手書きの一覧はそのまま出る）
    t = re.sub(r'fetch\("https://api\.github\.com/repos/ownerhost0/pallas-mercato-7k9/[^"]*"\)', 'Promise.reject(new Error("off"))', t)
    if p.name == "404.html":
        t = re.sub(r"<script>[^<]*pallas-mercato-7k9[^<]*</script>\s*", "", t)
    if t != s:
        n_files += 1
        n_hits += sum(s.count(a) for a, _ in pairs)
        p.write_text(t, encoding="utf-8", errors="surrogateescape")
print(f"書き換え {n_files} ファイル / {n_hits} 箇所")
# 利用規約（2026-11-09 けん裁定：新URLのみ・全ページの下にリンク）。
# ページはリポジトリの scripts/kiyakuPage.html を /kiyaku/ に置き、全HTMLの最後の </body> の前にリンクを1行足す。
kd = pathlib.Path("/tmp/site/kiyaku"); kd.mkdir(exist_ok=True)
(kd / "index.html").write_bytes(pathlib.Path("scripts/kiyakuPage.html").read_bytes())
link = ('<p class="dzKiyaku" style="margin:24px 0 16px;text-align:center;font-size:12px;line-height:1.6">'
        '<a href="/kiyaku/" style="color:inherit;opacity:.75;text-decoration:underline">利用規約</a></p>\n')
n_link = 0
for p in pathlib.Path("/tmp/site").rglob("*.html"):
    if not p.is_file() or p.parent == kd:
        continue
    s = p.read_text(encoding="utf-8", errors="surrogateescape")
    i = s.lower().rfind("</body>")
    if i < 0 or 'class="dzKiyaku"' in s:
        continue
    p.write_text(s[:i] + link + s[i:], encoding="utf-8", errors="surrogateescape")
    n_link += 1
print(f"利用規約へのリンク {n_link} ページ")
if n_link < 100:
    raise SystemExit(f"::error::利用規約へのリンクが {n_link} ページにしか入らなかった")
# 門番：配るファイルに旧住所・リポジトリの手がかりが1つでも残っていたら配らない
bad = []
for p in pathlib.Path("/tmp/site").rglob("*"):
    if not p.is_file() or p.suffix not in (".html", ".js", ".json", ".csv", ".xml", ".txt", ".webmanifest", ".css"):
        continue
    s = p.read_text(encoding="utf-8", errors="ignore")
    for k in ("sitehostold", "ownerhost0", "pallas-mercato"):
        if k in s:
            bad.append(f"{p.relative_to('/tmp/site')} : {k} {s.count(k)}")
for b in bad[:30]:
    print("残った:", b)
if bad:
    raise SystemExit(f"::error::旧住所・リポジトリの手がかりが {len(bad)} 件残った")
print("旧住所・リポジトリの手がかり 0 件")
