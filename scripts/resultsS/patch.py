# 本番の結果のページに当てる差し替え。各差し替えはちょうど1回当たることを確かめる。
def P(src,old,new,label):
    n=src.count(old); assert n==1,(label,n); return src.replace(old,new)

def apply(body,main):
    # 使い勝手：開催日を前後に1日ずつ送れるように
    body=P(body,'<select id="dsel"></select>','<button type="button" class="dnav" id="dPrev" aria-label="前の開催日">‹ 前</button><select id="dsel"></select><button type="button" class="dnav" id="dNext" aria-label="次の開催日">次 ›</button>','dnav')
    # 場の一覧のすぐ上に「場へ移動」の帯を置く場所
    body=P(body,'<div id="out"></div>','<nav class="vjump" id="vjump" aria-label="場へ移動" hidden></nav>\n<div id="out"></div>','vjump')
    return body,main

EMOJI=['📘 ','📝 ','⭐ ']
def strip_emoji(s):
    for e in EMOJI: s=s.replace(e,'')
    return s
