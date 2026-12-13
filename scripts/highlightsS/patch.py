# 本番の見どころに当てる差し替え。各差し替えはちょうど1回当たることを確かめる。
def P(src,old,new,label):
    n=src.count(old); assert n==1,(label,n); return src.replace(old,new)

def apply(body,main):
    import re
    # 使い勝手：「このページの見方・記号」は読み物なので、一覧の下へ移す（一覧が画面の上の方から始まるように）
    m=re.search(r'\s*<details class="howto">.*?</details>',body,re.S); assert m,'howto'
    how=m.group(0); body=body[:m.start()]+body[m.end():]
    body=P(body,'<div class="note" id="note"></div>','<div class="note" id="note"></div>'+how,'howtoMove')
    # 荒れ・堅め・場別：押せる div をボタンに（押した状態は aria-pressed）
    body=P(body,'''  <div class="tab on" data-v="hot" onclick="sw('hot')">荒れ</div>
  <div class="tab firm" data-v="firm" onclick="sw('firm')">堅め</div>
  <div class="tab" data-v="all" onclick="sw('all')">場別</div>''','''  <button type="button" class="tab on" data-v="hot" aria-pressed="true" onclick="sw('hot')">荒れ</button>
  <button type="button" class="tab firm" data-v="firm" aria-pressed="false" onclick="sw('firm')">堅め</button>
  <button type="button" class="tab" data-v="all" aria-pressed="false" onclick="sw('all')">場別</button>''','tabs')
    main=P(main,"function sw(v){VIEW=v;document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('on',t.dataset.v===v));render();}",
       "function sw(v){VIEW=v;document.querySelectorAll('.tab').forEach(t=>{t.classList.toggle('on',t.dataset.v===v);t.setAttribute('aria-pressed',t.dataset.v===v?'true':'false');});render();}",'sw')
    body=P(body,'<span class="oshi-btn" id="oshiBtn" role="button" tabindex="0" aria-pressed="false" onclick="toggleOshiOnly()">','<button type="button" class="oshi-btn" id="oshiBtn" aria-pressed="false" onclick="toggleOshiOnly()">','oshi1')
    body=P(body,'推しのみ</span><span style="opacity:.6">','推しのみ</button><span class="oshi-sub">','oshi2')
    # 使い勝手：開いたレースから、そのレースの出走表（実験場の出走表S）へすぐ行けるように
    main=P(main,'''    <div class="rbody" id="rb-${esc(uid)}"${open?'':' hidden'}>''','''    <div class="rbody" id="rb-${esc(uid)}"${open?'':' hidden'}>
      <a class="go-racers" href="./next/racersS.html#v${esc(r['場コード'])}r${esc(String(r['レース']).replace('R',''))}">${esc(r['場名'])} ${esc(r['レース'])}の出走表へ</a>''','gorac')
    main=P(main,'''${r['締切時刻']?`<span class="deadline">締切 ${esc(r['締切時刻'])}</span>`:''}<span class="rchev" aria-hidden="true">▼</span></div>''',
       '''<span class="rt-end">${r['締切時刻']?`<span class="deadline">締切 ${esc(r['締切時刻'])}</span>`:''}<span class="rchev" aria-hidden="true">▼</span></span></div>''','rtend')
    main=P(main,"var NSLANE={1:['#ffffff','#111111'],2:['#15181c','#ffffff'],3:['#e63946','#ffffff'],4:['#1d6fd6','#ffffff'],5:['#f2c94c','#111111'],6:['#27ae60','#ffffff']};",
       "var NSLANE={1:['#f4f4f4','#111111'],2:['#111111','#ffffff'],3:['#d82a33','#ffffff'],4:['#2b6fdc','#ffffff'],5:['#f2d02e','#111111'],6:['#22843d','#ffffff']}; /* DZ-1 の枠番6色 */",'nslane')
    body=P(body,'<span class="mtr-leg-title">機バッジの枠色</span>','<span class="mtr-leg-title">機の印</span>','mtrleg')
    # 速さ（uxKenkyu 6・2026-12-13）：閉じたレースの中身は作らず、開いたときに作る。
    #   88レース全部の中身（選手6人・展開・成績表）を先に作ると5万要素を超え、荒れ↔堅めの切り替えが遅い（4倍遅い端末で1.3秒）
    main=P(main,"""    <div class="rbody" id="rb-${esc(uid)}"${open?'':' hidden'}>""","""    <div class="rbody" id="rb-${esc(uid)}"${open?'':' hidden data-lazy="1"'}>${open?'':'</div>'}${(RBODY[uid]=()=>`""",'lazy1')
    main=P(main,"""      ${motorNote(r)}
    </div>
  </div>`;""","""      ${motorNote(r)}`, open?RBODY[uid]()+'</div>':'')}
  </div>`;""",'lazy2')
    main=P(main,"""  if(body){ if(open) body.removeAttribute('hidden'); else body.setAttribute('hidden',''); }""","""  if(body&&open&&body.dataset.lazy&&RBODY[el.dataset.uid]){ body.innerHTML=RBODY[el.dataset.uid](); delete body.dataset.lazy; if(typeof bindNsTabs==='function') bindNsTabs(); if(typeof bindTjsTabs==='function') bindTjsTabs(); }
  if(body){ if(open) body.removeAttribute('hidden'); else body.setAttribute('hidden',''); }""",'lazy3')
    main=P(main,"let OPEN_RACES=new Set();","let OPEN_RACES=new Set();\nconst RBODY={};  // 閉じたレースの中身を作る関数（開いたときに使う）",'lazy4')
    return body,main

EMOJI=['📝 ','⭐ ','🏁 ','🔮 ','📖 ','✅ ','🔖 ','⚡']
def strip_emoji(s):
    for e in EMOJI: s=s.replace(e,'')
    return s
