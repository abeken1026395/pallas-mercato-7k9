# 出走表の実験場版（docs/next/racersS.html）を、本番のひな形 scripts/template_racers.html から作る。
#   python3 scripts/racersS/build.py
# 中身の処理はひな形のまま。見た目は DZ-1（page.css）、ひな形への差し替えは patch.py、追加の処理は tail.js。
# 数字はページを開いたときに本番の ./racers/index.html の埋め込みデータを読む（生成の仕組みには触らない）。
# ひな形が変わったら、これを流し直す（差し替えが当たらなければ止まる）。
import re, colorsys, subprocess, sys, os
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..'))
_tp=os.path.join(REPO,'scripts','template_racers.html')
t=open(_tp,encoding='utf-8').read() if os.path.exists(_tp) else subprocess.run(['git','-C',REPO,'show','origin/main:scripts/template_racers.html'],capture_output=True,text=True).stdout
lines=t.split('\n')
# 元の CSS（最初の <style>…</style>）
s0=t.index('<style>'); s1=t.index('</style>',s0)
orig_css=t[s0+7:s1]
# --- 色を DZ-1 の役割へ ---
def hexrgb(h):
    h=h.lstrip('#')
    if len(h) in (3,4): h=''.join(c*2 for c in h[:3]); a=None
    a=None
    if len(h)==8: a=int(h[6:8],16)/255; h=h[:6]
    return tuple(int(h[i:i+2],16)/255 for i in (0,2,4)),a
def role(hx):
    (r,g,b),a=hexrgb(hx)
    hh,l,sat=colorsys.rgb_to_hls(r,g,b); hue=hh*360
    if a is not None and a<0.7: return 'var(--c-rule-2)'
    if sat>0.45 and l>0.35:
        if 190<=hue<=230: return 'var(--c-text)'          # 青＝押せる → 文字
        if 30<=hue<=55: return 'var(--c-text)'            # 琥珀（荒れ）→ 文字（色に頼らない）
        if 160<=hue<190: return 'var(--c-ok)'
        if hue>=330 or hue<12: return 'var(--c-warn)'
        if 300<=hue<330 or (hue<20 and l>0.75): return 'var(--g-lady)'
        if 12<=hue<30: return 'var(--c-warn)'
    if l>=0.86: return 'var(--c-text)'
    if l>=0.6: return 'var(--c-text-2)'
    if l>=0.42: return 'var(--c-text-3)'
    if l>=0.2: return 'var(--c-rule-2)'
    if l>=0.11: return 'var(--c-panel-2)'
    if l>=0.065: return 'var(--c-panel)'
    return 'var(--c-ink)'
css=re.sub(r'#[0-9a-fA-F]{8}\b|#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b',lambda m:role(m.group(0)),orig_css)
css=re.sub(r'rgba\(\s*127\s*,\s*180\s*,\s*255[^)]*\)','var(--c-panel-2)',css)
css=re.sub(r'border-radius:[^;}]+','border-radius:0',css)
css=re.sub(r'box-shadow:(?!\s*inset)[^;}]+','box-shadow:none',css)
css=re.sub(r"font-family:[^;}]+",'font-family:var(--f-body)',css)
FS={'11':'var(--t-xs)','12':'var(--t-xs)','13':'var(--t-sm)','14':'var(--t-sm)','15':'var(--t-md)','16':'var(--t-md)','17':'var(--t-lg)','18':'var(--t-lg)','20':'var(--t-lg)','22':'var(--t-xl)','24':'var(--t-xl)','28':'var(--t-2xl)','32':'var(--t-2xl)'}
css=re.sub(r'font-size:\s*(\d+)px',lambda m:'font-size:'+FS.get(m.group(1),m.group(0).split(':')[1]),css)
css=css.replace('* { margin:0; padding:0; box-sizing:border-box; }','')
css=re.sub(r'(border[a-z-]*:[^;}]*)var\(--c-panel-2\)',r'\1var(--c-rule)',css)

# --- 組み立て ---
css=css.split('\n')
css=[l for l in css if not l.startswith('body {') and not l.startswith('header ')]
css='\n'.join(css)
s2=t.index('<script>',t.index('</head>'))                 # 本体の台本の始まり（haranLv などの後）
e2=t.index('</script>',s2)
main=t[s2+8:e2]
main=main.replace('var RAW = __DATA_PLACEHOLDER__;','var RAW = window.__RAW;',1)
sys.path.insert(0,HERE); import patch as racersS_patch; main=racersS_patch.apply(main); main=racersS_patch.strip_emoji(main); main+=open(os.path.join(HERE,'tail.js'),encoding='utf-8').read()
# ページは <base href="../"> で docs/ を基準に読むので、相対の ../ を ./ に直す
main=re.sub(r'(["\'(])\.\./',r'\1./',main)
pre_scripts=re.findall(r'<script src="\.\./assets/[^"]+"[^>]*></script>',t[t.index('<body>'):s2])
pre_scripts=[p.replace('"../','"./') for p in pre_scripts]
page_css=open(os.path.join(HERE,'page.css'),encoding='utf-8').read()
html=f'''<!-- SITENAMEJA by OWNERJB https://ownerhost0.github.io/pallas-mercato-7k9/ -->
<!DOCTYPE html>
<html lang="ja">
<head>
<base href="../">
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<script src="./assets/guard.js"></script>
<title>【実験場】出走表S｜SITENAMEJA</title>
<meta name="author" content="OWNERJB（SITENAMEJA）">
<link rel="canonical" href="https://ownerhost0.github.io/pallas-mercato-7k9/racers/">
<link rel="manifest" href="./manifest.json?v=2">
<link rel="apple-touch-icon" href="./icon180.png">
<meta name="theme-color" content="#070b14">
<link rel="icon" href="./favicon.ico" sizes="any">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Dela+Gothic+One&family=Bebas+Neue&display=swap" media="print" onload="this.media='all'">
<!-- 出走表の実験場版（2026-12-12 けん裁定：トップのように作り直す・級別の色は DZ-1 にそろえる）。
     中身の処理は本番のひな形 scripts/template_racers.html と同じ。数字は ./racers/index.html の埋め込みデータを読む。
     見た目だけ DZ-1（docs/assets/dz1base.css・dz1ui.css）に載せ替えた。 -->
<link rel="stylesheet" href="./assets/dz1base.css?v=1">
<style>
{css}
/* ===== DZ-1 の載せ替え（ここから下が正） ===== */
{page_css}
</style>
<link rel="stylesheet" href="./assets/dz1ui.css?v=1">
<script src="./assets/dz1frame.js?v=1"></script>
</head>
<body class="rs">
<script>DZF.head()</script>
<main class="wrap" id="main">
<div class="pg-h">
  <h1>出走表</h1>
  <p class="sub" id="updated"></p>
</div>
<div class="crumb" id="crumb"></div>
<p id="dzLive" class="vh" role="status"></p>
<div id="app"><div class="empty">読み込み中…</div></div>
</main>
{chr(10).join(pre_scripts)}
<script type="text/plain" id="rsMain">{main}</script>
<script>
/* 本番の出走表に埋め込まれた数字を読んでから、本番と同じ処理を動かす */
(function(){{
  function run(raw){{
    window.__RAW=raw;
    var s=document.createElement("script"); s.text=document.getElementById("rsMain").textContent;
    document.body.appendChild(s);
  }}
  function fail(){{ document.getElementById("app").innerHTML='<div class="empty">出走表の数字を読めませんでした。通信の良いところで開き直してください。</div>'; }}
  fetch("./racers/index.html",{{cache:"no-cache"}}).then(function(r){{ if(!r.ok) throw 0; return r.text(); }}).then(function(tx){{
    var i=tx.indexOf("var RAW = "); if(i<0) throw 0;
    var j=tx.indexOf("\\n",i); var line=tx.slice(i+10,j).replace(/;\\s*$/,"");
    run(JSON.parse(line));
  }}).catch(fail);
}})();
</script>
<script>DZF.foot("racers")</script>
</body>
</html>
'''
open(os.path.join(REPO,'docs','next','racersS.html'),'w',encoding='utf-8').write(html)
# 場名をキルゴUで描くための字形（選手カードの docs/players/card/kgOutline.json から24場名と数字だけ切り出す。12/13 けん「キルゴは使いたい」）
import json
_kp=os.path.join(REPO,'docs','players','card','kgOutline.json')
_k=json.load(open(_kp,encoding='utf-8')) if os.path.exists(_kp) else json.loads(subprocess.run(['git','-C',REPO,'show','origin/main:docs/players/card/kgOutline.json'],capture_output=True,text=True).stdout)
_need='桐生戸田江戸川平和島多摩川浜名湖蒲郡常滑津三国びわこ住之江尼崎鳴門丸亀児島宮島徳山下関若松芦屋福岡唐津大村0123456789'
_sub={'g':{c:_k['g'][c] for c in dict.fromkeys(_need) if c in _k['g'] and _k['g'][c][1]}}
open(os.path.join(REPO,'docs','assets','kgVenue.json'),'w',encoding='utf-8').write(json.dumps(_sub,ensure_ascii=False,separators=(',',':')))
print('html',len(html))
