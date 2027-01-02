"""next/index.html を本番（docs/torisetsu/）用に整えて書き出す。"""
import os, re, shutil
CF_TAG = '<!-- Cloudflare Web Analytics --><script type=\'module\' src=\'https://static.cloudflareinsights.com/beacon.min.js\' data-cf-beacon=\'{"token": "beacontoken0"}\'></script><!-- End Cloudflare Web Analytics --><script src=/assets/raihou.js defer></script>'

SRC = "/home/claude/next"
REPO = "/home/claude/pallas-mercato-7k9"
DST = REPO + "/docs/torisetsu"
URL = "https://ownerhost0.github.io/pallas-mercato-7k9/torisetsu/"
DESC = ("SITENAMEJAの取扱説明書です。はじめの3分の使い方、記号の意味、"
        "おかしく見えるときの読み方、12の画面の見かたを、図と番号で引けます。")

os.makedirs(DST + "/img", exist_ok=True)
s = open(SRC + "/index.html", encoding="utf-8").read()

used = sorted(set(re.findall(r'src="img/(fig[A-Za-z]+\.jpg)"', s)))
for f in used:
    shutil.copy(SRC + "/img/" + f, DST + "/img/" + f)
shutil.copy(SRC + "/delaSub.woff2", DST + "/delaSub.woff2")
shutil.copy(SRC + "/fonts/fontsource-dela-gothic-one-5.3.0/package/LICENSE", DST + "/delaOFL.txt")

head = (
    '<!-- SITENAMEJA by OWNERJB https://ownerhost0.github.io/pallas-mercato-7k9/ -->\n'
    '<!DOCTYPE html>\n<html lang="ja">\n<head>\n'
    '<meta charset="UTF-8">\n'
    '<meta name="robots" content="noindex, nofollow">\n'
    '<meta name="author" content="OWNERJB（SITENAMEJA）">\n'
    '<link rel="canonical" href="' + URL + '">\n'
    '<meta name="description" content="' + DESC + '">\n'
    '<meta property="og:type" content="article">\n'
    '<meta property="og:title" content="SITENAMEJA トリセツ">\n'
    '<meta property="og:description" content="' + DESC + '">\n'
    '<meta property="og:image" content="https://ownerhost0.github.io/pallas-mercato-7k9/ogp.png?v=3a8bd874">\n'
    '<meta property="og:image:width" content="1200">\n'
    '<meta property="og:image:height" content="630">\n'
    '<meta property="og:image:alt" content="SITENAMEJAのロゴ（競艇のボートと選手）、SITENAMEEN の文字、枠番の6色の帯">\n'
    '<meta property="og:url" content="' + URL + '">\n'
    '<meta property="og:site_name" content="SITENAMEJA">\n'
    '<meta name="twitter:card" content="summary_large_image">\n'
    '<meta name="twitter:image:alt" content="SITENAMEJAのロゴ（競艇のボートと選手）、SITENAMEEN の文字、枠番の6色の帯">\n'
    '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
    '<title>トリセツ | SITENAMEJA</title>\n'
)
i = s.index('<meta name="description"')
j = s.index("\n", i) + 1
s = head + s[j:]

font = (
    '<link rel="preload" href="delaSub.woff2" as="font" type="font/woff2" crossorigin>\n'
    '<style>@font-face{font-family:\'Dela Gothic One\';font-weight:400;font-display:swap;'
    'src:url(delaSub.woff2) format(\'woff2\')}</style>'
)
assert '<link rel="stylesheet" href="fonts/local.css">' in s
s = s.replace('<link rel="stylesheet" href="fonts/local.css">', font)

# 版の表示は試作の道具。本番では出さない
s = re.sub(r"var VER='[a-z]+';document\.getElementById\('ver'\)\.textContent='版 '\+VER;\n?", "", s)
s = s.replace('<span id="ver"></span>', "")
assert "版 '" not in s and 'id="ver"' not in s

s = s.replace("</body>", '<script src="../assets/guard.js" defer></script>\n</body>')
# サイト全ページ共通の計測タグ（#633）
s = s.replace("</body>", CF_TAG + "\n</body>")
open(DST + "/index.html", "w", encoding="utf-8").write(s)

print("html:", len(s.encode()), "バイト  画像:", len(used), "枚  書体:",
      os.path.getsize(DST + "/delaSub.woff2"), "バイト")
print("img参照:", len(re.findall(r'src="img/', s)), " guard:", s.count("assets/guard.js"),
      " noindex:", s.count("noindex"), " 外部フォント:", s.count("fonts.googleapis"))
