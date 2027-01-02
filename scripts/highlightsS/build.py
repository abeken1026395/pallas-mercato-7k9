# 見どころの実験場版（docs/next/highlightsS.html）を、本番の docs/highlights/index.html から作る。
#   python3 scripts/highlightsS/build.py
# 中身の処理は本番のまま。見た目は DZ-1（page.css）、本番への差し替えは patch.py、追加の処理は tail.js。
# 本番の見どころが変わったら、これを流し直す（差し替えが当たらなければ止まる）。
import re, colorsys, subprocess, sys, os
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..'))
_src=os.path.join(REPO,'docs','highlights','index.html')
t=open(_src,encoding='utf-8').read() if os.path.exists(_src) else subprocess.run(['git','-C',REPO,'show','origin/main:docs/highlights/index.html'],capture_output=True,text=True).stdout

def hexrgb(h):
    h=h.lstrip('#'); a=None
    if len(h) in (3,4): h=''.join(c*2 for c in h[:3])
    if len(h)==8: a=int(h[6:8],16)/255; h=h[:6]
    return tuple(int(h[i:i+2],16)/255 for i in (0,2,4)),a
def role(hx):
    (r,g,b),a=hexrgb(hx); hh,l,sat=colorsys.rgb_to_hls(r,g,b); hue=hh*360
    if a is not None and a<0.7: return 'var(--c-rule-2)'
    if sat>0.45 and l>0.35:
        if 160<=hue<190: return 'var(--c-ok)'
        if hue>=330 or hue<30: return 'var(--c-text)'   # 赤・朱は使わない（文字で伝える）
        return 'var(--c-text)'
    if l>=0.86: return 'var(--c-text)'
    if l>=0.6: return 'var(--c-text-2)'
    if l>=0.42: return 'var(--c-text-3)'
    if l>=0.2: return 'var(--c-rule-2)'
    if l>=0.11: return 'var(--c-panel-2)'
    if l>=0.065: return 'var(--c-panel)'
    return 'var(--c-ink)'
FS={'10':'var(--t-xs)','10.5':'var(--t-xs)','11':'var(--t-xs)','11.5':'var(--t-xs)','12':'var(--t-xs)','12.5':'var(--t-sm)','13':'var(--t-sm)','13.5':'var(--t-sm)','14':'var(--t-sm)','15':'var(--t-md)','16':'var(--t-md)','17':'var(--t-lg)','18':'var(--t-lg)','20':'var(--t-lg)','22':'var(--t-xl)','24':'var(--t-xl)','28':'var(--t-2xl)','32':'var(--t-2xl)'}

s0=t.index('<style>'); s1=t.index('</style>',s0)
css=t[s0+7:s1]
css=re.sub(r':root\s*\{[^}]*\}','',css,count=1)        # 色の名前は page.css で DZ-1 に読み替える
css=re.sub(r'^\s*\*\s*\{[^}]*\}\s*$','',css,flags=re.M)
css=re.sub(r'^\s*body\s*\{[^}]*\}\s*$','',css,flags=re.M)
css=re.sub(r'(?m)^(\s*)header(\b)',r'\1.pg-h\2',css)
css=re.sub(r'(?<![\w-])h1(?=[\s{,:.])','.pg-h h1',css)
css=re.sub(r'#[0-9a-fA-F]{8}\b|#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b',lambda m:role(m.group(0)),css)
css=re.sub(r'(border[a-z-]*:[^;}]*)var\(--c-panel-2\)',r'\1var(--c-rule)',css)
css=re.sub(r'border-radius:[^;}]+','border-radius:0',css)
css=re.sub(r'box-shadow:(?!\s*inset)[^;}]+','box-shadow:none',css)
css=re.sub(r'font-family:[^;}]+','font-family:var(--f-body)',css)
css=re.sub(r'font-size:\s*([\d.]+)px',lambda m:'font-size:'+FS.get(m.group(1),m.group(0).split(':')[1]),css)

# 本体（.wrap の中）
b0=t.index('<div class="wrap">'); b1=t.index('<script',t.index('</header>',b0))  # 見出しの中の小さな台本（説明の出し分け）は本体に含める
body=t[b0:b1]
body=re.sub(r'\s*<div class="eyebrow">[^<]*</div>','',body)
body=body.replace('<header>','<div class="pg-h">',1).replace('</header>','</div>',1)
body=body.replace('<div class="wrap">','<main class="wrap" id="main">',1)
body=body.rstrip()
assert body.endswith('</div>'); body=body[:-6]+'</main>'
# 主の台本
m0=t.index('<script>',b1); m1=t.index('</script>',m0)
main=t[m0+8:m1]
sys.path.insert(0,HERE); import patch
body,main=patch.apply(body,main)
main=main.replace("fetch('racerStatsToday.json","fetch('./highlights/racerStatsToday.json")
main=main.replace("fetch(SRC+","fetch('./highlights/'+SRC+")
assert "fetch('./highlights/'+SRC+" in main and "fetch('./highlights/racerStatsToday.json" in main
main=re.sub(r'(["\'(`=])\.\./',r'\1./',main)
body=re.sub(r'(["\'(`=])\.\./',r'\1./',body)
main=patch.strip_emoji(main); body=patch.strip_emoji(body)
tail=open(os.path.join(HERE,'tail.js'),encoding='utf-8').read()
page_css=open(os.path.join(HERE,'page.css'),encoding='utf-8').read()
pre=[s.replace('"../','"./') for s in re.findall(r'<script src="\.\./assets/(?:haranLv|oshiMotor)[^"]*"></script>',t)]
post=[s.replace('"../','"./') for s in re.findall(r'<script src="\.\./assets/(?:tsuchi|kaimeSheet)[^"]*"[^>]*></script>',t)]
# 当日の展示（本番の見どころと同じ部品と台本・12/14）
_tj=re.search(r'<script src="\.\./assets/tenjiLive\.js[^"]*"></script>\s*<script>.*?</script>',t,re.S)
if _tj: post.append(_tj.group(0).replace('../assets/','./assets/'))
html=f'''<!-- SITENAMEJA by OWNERJB https://ownerhost0.github.io/pallas-mercato-7k9/ -->
<!DOCTYPE html>
<html lang="ja">
<head>
<base href="../">
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<script src="./assets/guard.js"></script>
<title>【実験場】見どころS｜SITENAMEJA</title>
<meta name="author" content="OWNERJB（SITENAMEJA）">
<link rel="canonical" href="https://ownerhost0.github.io/pallas-mercato-7k9/highlights/">
<meta name="theme-color" content="#070b14">
<link rel="icon" href="./favicon.ico" sizes="any">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Dela+Gothic+One&family=Bebas+Neue&display=swap" media="print" onload="this.media='all'">
<!-- 見どころの実験場版（2026-12-13 けん「進めてよい」：出走表Sと同じ作り方で DZ-1 に）。
     中身の処理は本番の docs/highlights/index.html と同じ。組み立ては scripts/highlightsS/build.py -->
<link rel="stylesheet" href="./assets/dz1base.css?v=1">
<style>
{css}
/* ===== DZ-1 の載せ替え（ここから下が正） ===== */
{page_css}
</style>
<link rel="stylesheet" href="./assets/dz1ui.css?v=1">
<script src="./assets/dz1frame.js?v=1"></script>
</head>
<body class="hs">
<script>DZF.head()</script>
<p id="dzLive" class="vh" role="status"></p>
{body}
{chr(10).join(pre)}
<script>{main}
{tail}</script>
{chr(10).join(post)}
<script>DZF.foot("highlights")</script>
</body>
</html>
'''
open(os.path.join(REPO,'docs','next','highlightsS.html'),'w',encoding='utf-8').write(html)
print('html',len(html))
