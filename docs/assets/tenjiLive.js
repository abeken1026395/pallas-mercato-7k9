/* 当日の展示の表（今の出走表・見どころ用・2026-12-13 けん「展示タイムは今の見どころ、出走表にも実装しといて」）
   PC が取った展示を /live/tenji から読み（中身は edge/tenji.mjs）、横に1〜6号艇・縦に項目の表で出す。
   6艇の中の1位は地を塗り、2位は字の色を変える。生の数字と順位だけで、予想は出さない。
   使い方：DZTJ.get(開催日8桁, 場2桁) → Promise({races:{R番号:{…}}})、DZTJ.html(t, 姓6人ぶん) → 表のHTML */
(function(){
  if(window.DZTJ) return;
  var css=".dztj{margin:12px 0;padding:12px 10px 10px;border:1px solid rgba(255,255,255,.14);border-radius:8px;background:rgba(255,255,255,.03)}"
  +".dztj-h{display:flex;align-items:baseline;gap:8px;margin:0 0 8px;font-size:15px;font-weight:700}"
  +".dztj-h small{margin-left:auto;font-size:12px;font-weight:400;opacity:.7}"
  +".dztj table{width:100%;table-layout:fixed;border-collapse:collapse}"
  +".dztj th,.dztj td{padding:0;text-align:center;vertical-align:middle;border-bottom:1px solid rgba(255,255,255,.12);white-space:nowrap;line-height:1}"
  +".dztj table th.gl{width:4.9em;padding:0 0 0 2px!important;text-align:left;font-size:11px;font-weight:700;opacity:.75;white-space:normal;line-height:1.2;word-break:keep-all;background:none!important;color:inherit!important;border-left:0!important;border-right:0!important;border-top:0!important}"
  +".dztj table td{height:38px;padding:0!important;font-size:16px;font-variant-numeric:tabular-nums;font-weight:500;letter-spacing:0;background:none;border-left:0!important;border-right:0!important}"
  +".dztj td.n5{font-size:14px}"
  +".dztj table td.g1{background:#dcfa77!important;color:#171e0b!important;font-weight:800}"
  +".dztj table td.g2{color:#dcfa77!important;font-weight:800}"
  +".dztj td u{text-decoration-thickness:2px}"
  +".dztj table th.gh{height:44px;padding:0 1px!important;border:0!important;outline:0!important}.dztj .gh b{display:block;font-size:17px;line-height:1}.dztj .gh span{display:block;margin-top:2px;font-size:11px;font-weight:700;line-height:1.1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"
  +".dztj table th.gh1{background:#f4f4f4!important;color:#111!important}.dztj table th.gh2{background:#111!important;color:#fff!important;box-shadow:inset 0 0 0 1px #59647a}.dztj table th.gh3{background:#d82a33!important;color:#fff!important}.dztj table th.gh4{background:#2b6fdc!important;color:#fff!important}.dztj table th.gh5{background:#f2d02e!important;color:#111!important}.dztj table th.gh6{background:#22843d!important;color:#fff!important}"
  +".dztj-n{display:flex;flex-wrap:wrap;gap:4px 10px;margin:8px 0 0;font-size:12px;line-height:1.6;opacity:.8}"
  +".dztj-n i{display:inline-block;width:12px;height:12px;margin-right:4px;border-radius:3px;background:#dcfa77;vertical-align:-1px}.dztj-n .k2{font-weight:800;color:#dcfa77;margin-right:4px}"
  +".dztj-w{margin:0;font-size:13px;line-height:1.6;opacity:.8}"
  +".dztj .gh i.ky{display:block;margin-top:2px;font-size:10px;font-style:normal;font-weight:700;opacity:.8}.dztj table th.gh{height:auto;padding:4px 1px!important}"
  +".dztj-b{display:inline-flex;align-items:center;margin-left:6px;padding:1px 6px;border-radius:4px;background:#dcfa77;color:#171e0b;font-size:11px;font-weight:800;vertical-align:middle}";
  /* 向き（2026-12-14 オープンチャットの声「テレボートと向きが違って見にくい」→ けん：テレボートと同じ向きに）。
     既定は1行が1艇（テレボートの直前情報と同じ）。「縦横入替」で項目が行の向きに戻せる。選んだ向きはこの端末に dz_tjDir で残す */
  css+=".dztj{max-width:100%;min-width:0;box-sizing:border-box}"
  +".dztj-h{align-items:center}.dztj-h button{min-height:44px;padding:0 10px;border:1px solid rgba(255,255,255,.3);border-radius:6px;background:none;color:inherit;font:inherit;font-size:12px;font-weight:700;cursor:pointer}"
  +".dztj .dzw{max-width:100%;overflow-x:auto}"
  +".dztj table.dzv{table-layout:auto}"
  +".dztj table.dzv th.gl{width:auto;padding:4px 2px!important;text-align:center;font-size:11px;line-height:1.2}"
  +".dztj table.dzv td{height:40px;padding:0 3px!important;font-size:15px}.dztj table.dzv td.n5{font-size:14px}"
  +".dztj table.dzv th.gh{width:4.2em;height:40px;text-align:left;padding:2px 5px!important}.dztj table.dzv .gh b{display:inline;margin-right:4px;font-size:16px}.dztj table.dzv .gh span{display:inline;font-size:12px}.dztj table.dzv .gh i.ky{display:block;margin:1px 0 0}";
  function dirV(){ try{ return localStorage.getItem("dz_tjDir")!=="h"; }catch(e){ return true; } }
  var REG={};
  document.addEventListener("click",function(e){
    var b=e.target&&e.target.closest&&e.target.closest("[data-dztj-flip]"); if(!b) return;
    e.preventDefault(); e.stopPropagation();
    var v=!dirV(); try{ localStorage.setItem("dz_tjDir",v?"v":"h"); }catch(x){}
    [].forEach.call(document.querySelectorAll(".dztj[data-dzk]"),function(el){ var a=REG[el.getAttribute("data-dzk")]; if(a) el.outerHTML=html(a[0],a[1],a[2]); });
  },true);
  var st=document.createElement("style"); st.textContent=css; (document.head||document.documentElement).appendChild(st);
  var C={};
  function esc(s){ return String(s).replace(/[&<>"]/g,function(c){ return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]; }); }
  function get(h,j,force){
    var k=h+"_"+j, c=C[k];
    if(c&&!force&&Date.now()-c.t<45000) return c.p;
    if(c&&c.d&&document.hidden) return Promise.resolve(c.d);  /* 画面の裏に回っている間は取り直さない */
    var last=c&&c.d;  /* 前に読めた中身。取り直しに失敗しても、出ている表を消さない（2026-12-23） */
    var p=fetch(new URL("live/tenji?h="+h+"&j="+j,location.origin+"/").href,{cache:"no-store",credentials:"same-origin"})
      .then(function(r){ return r.ok?r.json():null; }).catch(function(){ return null; })
      .then(function(d){ if(d&&d.races){ o.d=d; return d; } o.t=0; return last||{races:{},ng:1}; });  /* ng：読めなかった印（「まだ出ていません」と区別する） */
    var o=C[k]={t:Date.now(),p:p,d:last}; return p;
  }
  function rank(a,low){
    var xs=a.map(function(x,i){ return {x:x,i:i}; }).filter(function(o){ return o.x!=null&&!(low&&o.x<0); }).sort(function(p,q){ return low?p.x-q.x:q.x-p.x; });
    var r=a.map(function(){ return null; }); xs.forEach(function(o,j){ r[o.i]=(j>0&&o.x===xs[j-1].x)?r[xs[j-1].i]:j+1; }); return r;
  }
  function html(t,names,kyu){  /* kyu：見出しに小さく出す級別（見どころだけ。6艇の比較が無いので） */
    names=(names||[]).map(function(n){ n=String(n||""); return n.length>=4?n.slice(0,2):n; });  /* 姓と名の間に空白が無い名前は先頭2字 */
    var rows=[], sB={}, sC={};
    if(t.st){ t.st.forEach(function(o,i){ sB[o.b]=o.s; sC[o.b]=i+1; });
      if(t.st.some(function(o,i){ return o.b!==i+1; })) rows.push({h:"進入",v:[1,2,3,4,5,6].map(function(l){ return sC[l]||null; }),raw:1});
      rows.push({h:"展示ST",v:[1,2,3,4,5,6].map(function(l){ var s=sB[l]; if(!s||s==="L") return null; var n=parseFloat(s.replace(/^F/,"")); return /^F/.test(s)?-n:n; }),low:1,
        fmt:function(x){ return x<0?"<u>F"+(-x).toFixed(2).replace(/^0/,"")+"</u>":x.toFixed(2).replace(/^0/,""); }}); }
    if(t.ex) rows.push({h:"展示<wbr>タイム",v:t.ex,low:1,f:2});
    if(t.wt&&t.wt.some(function(x){ return x!=null; })) rows.push({h:"体重",v:t.wt,raw:1,f:1});  /* 軽いほど展示が速く出やすい。順位の色は付けない（12/14） */
    if(t.ori) t.ori.h.forEach(function(h,j){ rows.push({h:h,v:t.ori.v[j],low:1,f:2}); });
    if(t.tl) rows.push({h:"チルト",v:t.tl,raw:1,f:1});
    var ths=[1,2,3,4,5,6].map(function(l){ return '<th class="gh gh'+l+'"><b>'+l+'</b><span>'+esc(names[l-1]||"")+'</span>'+(kyu&&kyu[l-1]?'<i class="ky">'+esc(kyu[l-1])+'</i>':'')+'</th>'; });
    function cell(rw,rk,x,i){
      var tx=x==null?"-":rw.fmt?rw.fmt(x):(typeof x==="number"?x.toFixed(rw.f||0):esc(String(x)));
      var c=rk&&x!=null?(rk[i]===1?"g1":rk[i]===2?"g2":""):"";
      if(typeof x==="number"&&x.toFixed(rw.f||0).length>=5) c+=" n5";
      return '<td class="'+c.trim()+'">'+tx+"</td>"; }
    var rks=rows.map(function(rw){ return rw.raw?null:rank(rw.v,rw.low); }), v=dirV(), tb;
    if(v) tb='<table class="dzv"><tr><th class="gl"></th>'+rows.map(function(rw){ return '<th class="gl">'+rw.h+'</th>'; }).join("")+'</tr>'
      +[1,2,3,4,5,6].map(function(l,i){ return '<tr>'+ths[i]+rows.map(function(rw,k){ return cell(rw,rks[k],rw.v[i],i); }).join("")+'</tr>'; }).join("")+'</table>';
    else tb='<table class="dzh"><tr><th class="gl"></th>'+ths.join("")+'</tr>'
      +rows.map(function(rw,k){ return '<tr><th class="gl">'+rw.h+"</th>"+rw.v.map(function(x,i){ return cell(rw,rks[k],x,i); }).join("")+"</tr>"; }).join("")+'</table>';
    var key=String(t.t||"")+"|"+names.join(",")+"|"+(kyu||[]).join(","), hk=0; for(var q=0;q<key.length;q++) hk=(hk*31+key.charCodeAt(q))|0;
    hk="k"+(hk>>>0).toString(36); REG[hk]=[t,names,kyu];
    var tm=new Date(t.t+9*3600e3).toISOString().slice(11,16);
    return '<div class="dztj" data-dzk="'+hk+'"><div class="dztj-h">展示<small>'+tm+' 取得</small><button type="button" data-dztj-flip aria-label="表の縦と横を入れ替える">縦横入替</button></div><div class="dzw">'+tb+'</div>'
      +'<div class="dztj-n"><span><i></i>黄緑の地＝1位</span><span class=\"k2\">黄緑の字＝2位</span><span>タイムは速い順。下線はフライング。出典：公式の直前情報</span></div></div>';
  }
  function wait(ng){
    if(ng) return '<div class="dztj"><div class="dztj-h">展示</div><p class="dztj-w">展示を読み込めませんでした。自動でもう一度読みにいきます。続くときは、ページを開き直してください。</p></div>';
    return '<div class="dztj"><div class="dztj-h">展示</div><p class="dztj-w">まだ出ていません。展示が終わると、締切のおよそ15分前からここに入ります。</p></div>'; }
  /* 展示の前付け（2026-12-14 けん「前付」の印・案1）：展示の進入で、順番を崩して枠より内のコースに入った艇の番号を返す。
     scripts/buildMaezuke.py と同じ決め方：進入の順に並べた艇番から順番を崩さずに残せる一番長い並びを取り、
     そこに入らない艇のうち、コースが枠より内のもの。長さが同じ並びが複数あるときは、内へ動いた艇が多くなる並びを選ぶ */
  function maezuke(t){
    var st=t&&Array.isArray(t.st)?t.st:[], bs=[];
    st.forEach(function(o){ var b=parseInt(o&&o.b,10); if(b>=1&&b<=6&&bs.indexOf(b)<0) bs.push(b); });
    if(bs.length<2||bs.length!==st.length) return [];
    var n=bs.length, srt=bs.slice().sort(function(a,b){ return a-b; }), wr={}, cr={}, best=null, bestIn=-1;
    srt.forEach(function(b,i){ wr[b]=i; }); bs.forEach(function(b,i){ cr[b]=i; });
    for(var m=1;m<(1<<n);m++){
      var keep=[], ok=true;
      for(var i=0;i<n;i++) if(m&(1<<i)){ if(keep.length&&keep[keep.length-1]>bs[i]){ ok=false; break; } keep.push(bs[i]); }
      if(!ok) continue;
      var inw=bs.filter(function(b,i){ return !(m&(1<<i))&&cr[b]<wr[b]; }).length;
      if(!best||keep.length>best.length||(keep.length===best.length&&inw>bestIn)){ best=keep; bestIn=inw; }
    }
    return bs.filter(function(b){ return best.indexOf(b)<0&&cr[b]<wr[b]; });
  }
  window.DZTJ={get:get,html:html,wait:wait,maezuke:maezuke};
})();
