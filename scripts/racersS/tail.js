
/* ===== 実験場（DZ-1）の追加：押せる所をキーボードと読み上げでも使えるようにし、描き直しでフォーカスを失わない ===== */
var DZ_PRESS=".watchbtn,.sortbtn,.yomibtn,.fortune-bar,.zbtn,.fortune-reset,.harvest-x,.harvest-all,.rchip[data-k],.my-row[data-k]";
function dzA11y(){
  var app=document.getElementById("app"); if(!app) return;
  var rt=app.querySelector(".race-head .rt"); if(rt){ rt.setAttribute("role","heading"); rt.setAttribute("aria-level","2"); rt.tabIndex=-1; }
  Array.prototype.forEach.call(app.querySelectorAll("[aria-selected]"),function(b){ if(b.getAttribute("role")) return; b.setAttribute("aria-pressed",b.getAttribute("aria-selected")); b.removeAttribute("aria-selected"); });
  Array.prototype.forEach.call(app.querySelectorAll(".cd"),function(c){ c.setAttribute("aria-live","off"); });
  Array.prototype.forEach.call(app.querySelectorAll(DZ_PRESS),function(el){
    if(/^(A|BUTTON)$/.test(el.tagName)) return;
    el.setAttribute("role","button"); if(el.tabIndex<0) el.tabIndex=0;
    if(el.classList.contains("sortbtn")||el.classList.contains("yomibtn")||el.classList.contains("zbtn")) el.setAttribute("aria-pressed",el.classList.contains("on")?"true":"false");
    if(el.classList.contains("fortune-bar")) el.setAttribute("aria-expanded",FORT_OPEN?"true":"false");
    if(!el.__dzk){ el.__dzk=1;
      el.addEventListener("keydown",function(e){ if(e.key==="Enter"){ e.preventDefault(); el.click(); } else if(e.key===" ") e.preventDefault(); });
      el.addEventListener("keyup",function(e){ if(e.key===" "){ e.preventDefault(); el.click(); } }); }
  });
}
function dzFocusKey(el){
  if(!el||!el.closest||!el.closest("#app")) return null;
  var sel=el.tagName.toLowerCase(), cl=(el.className&&typeof el.className==="string")?el.className.split(/\s+/).filter(function(c){return c&&c!=="on";})[0]:"";
  if(el.id) return {s:"#"+el.id,i:0,top:el.getBoundingClientRect().top};
  if(cl) sel+="."+cl;
  ["data-r","data-k","data-s","data-y","data-hd","data-sign","data-go","data-toban","data-p","data-t"].forEach(function(a){ var v=el.getAttribute(a); if(v!=null) sel+='['+a+'="'+String(v).replace(/"/g,'\\"')+'"]'; });
  var all=document.querySelectorAll("#app "+sel); return {s:sel,i:Math.max(0,Array.prototype.indexOf.call(all,el)),top:el.getBoundingClientRect().top};
}
(function(){
  var base=render;
  render=function(){
    var k=dzFocusKey(document.activeElement), y=window.scrollY, sg=view.page+"|"+(view.key||"")+"|"+(view.rno||"");
    base(); dzA11y();
    if(k&&sg===(view.page+"|"+(view.key||"")+"|"+(view.rno||""))){ var all=document.querySelectorAll("#app "+k.s), el=all[k.i]||all[0]; if(el&&el.focus){
      el.focus({preventScroll:true}); window.scrollTo(0,y);
      /* 押した所が画面の同じ位置に残るように、描き直しで動いた分を戻す（次の描画のあとにもう一度） */
      var keep=function(){ var t=el.getBoundingClientRect().top; if(Math.abs(t-k.top)>1) window.scrollBy(0,t-k.top); };
      keep(); requestAnimationFrame(function(){ keep(); requestAnimationFrame(keep); });
    } }
  };
  dzA11y();
})();

/* --- 文字の整え（本番の siteFrame.js・kata.js と同じ：全角英数字を半角に、絵文字・飾りの矢印・「──」を外す） --- */
var DZ_EMO=/(?:\p{Extended_Pictographic}|[\u{1F1E6}-\u{1F1FF}])️?|️|‍/gu;
var DZ_FIX=/[０-９Ａ-Ｚａ-ｚ\u{1F1E6}-\u{1F1FF}‍️→›»—―─]|\p{Extended_Pictographic}/u;
var DZ_KEEP="📍©®★☆▶◀▲▼△▽◆◇■□●○◎✓✔✕✖";
function dzText(root){
  if(!root) return;
  var tw=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,null),n,list=[];
  while((n=tw.nextNode())) list.push(n);
  list.forEach(function(t){
    var v=t.nodeValue; if(!DZ_FIX.test(v)) return;
    var p=t.parentElement; if(!p||p.closest("script,style,textarea,svg,code,pre,footer,input")) return;
    var nv=v.replace(/[０-９Ａ-Ｚａ-ｚ]/g,function(c){ return String.fromCharCode(c.charCodeAt(0)-0xFEE0); })
      .replace(/⭐️?/g,"★").replace(DZ_EMO,function(s){ var c=Array.from(s)[0]; return DZ_KEEP.indexOf(c)>=0?c:""; });
    if(p.closest("a,button,[role=button]")) nv=nv.replace(/\s*(?:→|›|»)\s*$/,"").replace(/^\s*(?:→|›)\s*/,"");
    nv=nv.replace(/[—―─]{2}\s*(?=[」』）)]|$)/g,"").replace(/([。、！？」』])\s*[—―─]{2}\s*/g,"$1").replace(/\s*[—―─]{2}\s*/g,"。");
    if(nv===v) return;
    var host=p.closest("a,button,[role=button],label");
    if(!nv.trim()&&host&&host.textContent.replace(v,"").trim()===""&&!host.getAttribute("aria-label")) return;
    t.nodeValue=nv.replace(/^\s+(?=\S)/,"");
  });
}

/* --- 保存の帯：選ぶ前は控えめ・案内は読み上げ用だけ・押したら短く知らせる --- */
(function(){
  var base=kbBar;
  kbBar=function(){
    base();
    if(!KB_BAR) return;
    var n=(view.page==="race"&&KB_CUR)?kbCur().length:0, bp=document.getElementById("kbBarP");
    KB_BAR.classList.toggle("kb-empty",!n);
    if(bp&&!bp.__dzMsg) bp.classList.toggle("vh",!n);
    var sb=document.getElementById("kbBarSave");
    if(sb&&!sb.__dz){ sb.__dz=1; sb.addEventListener("click",function(){
      if(kbCur().length) return;
      bp.textContent="艇番を選んでください"; bp.hidden=false; bp.classList.remove("vh"); bp.__dzMsg=1;
      setTimeout(function(){ bp.__dzMsg=0; kbBar(); },2400);
    }); }
    dzText(KB_BAR);
  };
})();

/* --- 画面を移ったら見出しへフォーカスを移す・日付のタブは押すボタンに・凡例 --- */
var DZ_SIG=null;
function dzSig(){ return view.page+"|"+(view.key||"")+"|"+(view.rno||""); }
function dzAfter(){
  var app=document.getElementById("app");
  var tl=app.querySelector(".date-tabs"); if(tl) tl.removeAttribute("role");
  Array.prototype.forEach.call(app.querySelectorAll(".date-tab"),function(b){ b.removeAttribute("role"); b.removeAttribute("aria-selected"); b.setAttribute("aria-pressed",b.classList.contains("on")?"true":"false"); });
  var rt=app.querySelector(".race-head .rt"); if(rt){ rt.setAttribute("role","heading"); rt.setAttribute("aria-level","2"); rt.tabIndex=-1; }
  if(view.page==="venues"&&app.querySelector(".venue-card")&&!app.querySelector(".dz-lg")){
    var lg=document.createElement("p"); lg.className="legend-note dz-lg";
    lg.textContent="右の大きな数字は次のレースと締切。上の線：細い灰＝締切15分以内、太い黄緑＝5分以内";
    var first=app.querySelector(".venue-card"); first.parentNode.insertBefore(lg,first);
  }
  dzText(app); dzText(document.getElementById("updated"));
}
(function(){
  var base=render;
  render=function(){
    var prev=DZ_SIG;
    base(); dzAfter();
    DZ_SIG=dzSig();
    if(prev!==null&&prev!==DZ_SIG){
      var t=view.page==="race"?document.querySelector(".race-head .rt"):view.page==="races"?document.getElementById("crumb"):document.querySelector(".pg-h h1");
      if(t){ if(t.tabIndex<0) t.tabIndex=-1; t.focus({preventScroll:true}); }
      var lv=document.getElementById("dzLive"), v=venues[view.key];
      if(lv) lv.textContent=view.page==="race"&&v?(v.name+" "+view.rno+"R を開きました"):view.page==="races"&&v?(v.name+"のレース一覧"):"場の一覧";
    }
  };
  dzAfter(); DZ_SIG=dzSig(); dzText(document.querySelector(".pg-h"));
})();

/* --- #の後ろだけが変わったとき（ブックマーク・共有リンク・アドレス欄）も、そのレースを開く --- */
window.addEventListener("hashchange",function(){
  var m=/^#v(\d{2})(?:r(\d{1,2}))?$/.exec(location.hash||""); if(!m) return;
  var ks=Object.keys(venues).filter(function(k){ return venues[k].jcd===m[1]; }).sort(); if(!ks.length) return;
  var k=ks.filter(function(x){ return venues[x].hd===VDATE; })[0]||ks[0], r=m[2]?parseInt(m[2],10):0;
  var nv=(r&&venues[k].races[r])?{page:"race",key:k,rno:r,sort:view.sort||"枠"}:{page:"races",key:k,rno:null,sort:view.sort||"枠"};
  if(nv.page===view.page&&nv.key===view.key&&(nv.rno||null)===(view.rno||null)) return;
  view=nv; try{ history.replaceState({rv:{page:nv.page,key:nv.key,rno:nv.rno||null}},""); }catch(e){}
  render(); window.scrollTo(0,0);
});

/* --- 場名をキルゴUで描く（選手カードと同じ字形の輪郭。色はやわらかい白。12/13 けん「キルゴは使いたい」「赤はやめよう」） --- */
var DZ_KG=null;
function dzKgSvg(s,px){
  if(!DZ_KG) return null; var x=0,ps="";
  for(var i=0;i<s.length;i++){ var g=DZ_KG.g[s.charAt(i)]; if(!g) return null; ps+='<path transform="translate('+x+',0)" d="'+g[1]+'"/>'; x+=g[0]-10; }
  return '<svg class="kg" viewBox="0 40 '+(x+10)+' 940" height="'+px+'" width="'+(px*(x+10)/940).toFixed(1)+'" aria-hidden="true" focusable="false">'+ps+'</svg>';
}
function dzKgApply(){
  if(!DZ_KG) return;
  Array.prototype.forEach.call(document.querySelectorAll("#app .vr .venue-name"),function(e){
    if(e.__kg) return; var pin=e.querySelector(".pin-mk"), t=e.textContent.replace(/📍/g,"").trim(), svg=dzKgSvg(t,26); if(!svg) return;
    e.__kg=1; e.innerHTML=(pin?pin.outerHTML:"")+svg+'<span class="vh">'+t+'</span>';
  });
  var rt=document.querySelector("#app .race-head .rt");
  if(rt&&!rt.__kg){ var m=/^(\S+)\s+(\d+)R$/.exec(rt.textContent.trim()); if(m){ var svg=dzKgSvg(m[1],34); if(svg){ rt.__kg=1; rt.innerHTML=svg+'<span class="vh">'+m[1]+'</span><span class="rt-r"> '+m[2]+'<small>R</small></span>'; } } }
}
(function(){
  var base=render; render=function(){ base(); dzKgApply(); };
  fetch("./assets/kgVenue.json").then(function(r){ return r.ok?r.json():null; }).then(function(k){ if(k){ DZ_KG=k; dzKgApply(); } }).catch(function(){});
})();

/* --- 当日の展示（2026-12-13 けん「ボートレース日和に勝たなきゃ意味がない」「展示取る方法は既にあるだろ」） ---
   PC が取った展示を /live/tenji から読む（edge/tenji.mjs）。6艇の比較のすぐ上に、展示タイム・スタート展示・チルト・オリジナル展示を順位つきで。
   自前の採点で、回収まで上げた項目は展示だけ（外すと的中−0.94pt・回収−1.50pt）。だから一番上の表にする。生の数字と順位だけで、予想は出さない */
var DZ_TJ={}, DZ_TJ_T=null;
function dzTjGet(v,force){
  var k=v.hd+"_"+v.jcd, c=DZ_TJ[k];
  if(c&&!force&&Date.now()-c.t<45000) return Promise.resolve(c.d);
  return fetch("./live/tenji?h="+v.hd+"&j="+v.jcd,{cache:"no-store"}).then(function(r){ return r.ok?r.json():null; })
    .then(function(d){ d=d&&d.races?d:{races:{}}; DZ_TJ[k]={t:Date.now(),d:d}; return d; }).catch(function(){ return {races:{}}; });
}
function dzTjRank(a,lowBest){
  var xs=a.map(function(x,i){ return {x:x,i:i}; }).filter(function(o){ return o.x!=null&&!(lowBest&&o.x<0); }).sort(function(p,q){ return lowBest?p.x-q.x:q.x-p.x; });
  var r=a.map(function(){ return null; }); xs.forEach(function(o,j){ r[o.i]=(j>0&&o.x===xs[j-1].x)?r[xs[j-1].i]:j+1; }); return r;
}
/* --- 艇ごとの縦の列で見せる表（12/13 けん「日和のように分かりやすくかつ見やすく」）
   新聞・日和と同じ並び：横に1〜6号艇（枠の色の見出し）、縦に項目。6艇の中の1位は黄緑の地、2位は薄い黄緑の地。
   スマホの幅に横送りなしで収まる。rows：{h:見出し, v:[6艇の値], low:小さいほど上なら true, f:小数桁, raw:順位を付けない, fmt:表示を作る関数} */
function dzGrid(cls,title,side,boats,rows,note){
  var by={}; (boats||[]).forEach(function(r){ by[parseInt(g(r,"枠"),10)]=r; });
  var head='<tr><th class="gl"></th>'+[1,2,3,4,5,6].map(function(l){ var r=by[l], nm=r?g(r,"氏名").split(/[　\s]+/)[0]:"";
    return '<th class="gh gh'+l+'"><b>'+l+'</b><span>'+esc(nm)+'</span></th>'; }).join("")+'</tr>';
  var body=rows.map(function(rw){
    var rk=rw.raw?null:dzTjRank(rw.rv||rw.v,rw.low);  /* rv：順位を付けるときだけ使う値（走行数が少ない人を外すなど） */
    return '<tr><th class="gl">'+rw.h+'</th>'+rw.v.map(function(x,i){
      var t=x==null?'-':rw.fmt?rw.fmt(x,i):(typeof x==="number"?x.toFixed(rw.f||0):esc(String(x)));
      var c=rk&&x!=null?(rk[i]===1?' g1':rk[i]===2?' g2':''):'';
      if(typeof x==="number"&&x.toFixed(rw.f||0).length>=5) c+=' n5';  /* 36.73 のような5桁は少し小さく */
      return '<td class="'+c.trim()+'">'+t+'</td>'; }).join("")+'</tr>';
  }).join("");
  return '<div class="ns dzg '+cls+'"><div class="ns-body">'+(title?'<div class="cmp-h">'+title+(side?'<span class="tj-t">'+side+'</span>':'')+'</div>':'')+'<table>'+head+body+'</table>'
    +'<div class="cmp-note"><span class="lg1">黄緑の地＝1位</span><span class="lg2">黄緑の字＝2位</span>'+note+'</div></div></div>';
}
function dzTjHtml(v,rc,t){
  if(!t){
    var pre=raceStatus(v.hd,rc.deadline)==="pre";
    return pre?'<div class="ns dzg tj6 wait"><div class="ns-body"><div class="cmp-h">展示</div><p class="tj-wait">まだ出ていません。展示が終わると、締切のおよそ15分前からここに入ります（1分ごとに見直します）。</p></div></div>':'';
  }
  var rows=[], stB={}, stC={};
  if(t.st){ t.st.forEach(function(o,i){ stB[o.b]=o.s; stC[o.b]=i+1; });
    if(t.st.some(function(o,i){ return o.b!==i+1; })) rows.push({h:"進入",v:[1,2,3,4,5,6].map(function(l){ return stC[l]||null; }),raw:true});
    rows.push({h:"展示ST",v:[1,2,3,4,5,6].map(function(l){ var s=stB[l]; if(!s||s==="L") return null; var n=parseFloat(s.replace(/^F/,"")); return /^F/.test(s)?-n:n; }),low:true,
      fmt:function(x){ return x<0?'<u>F'+(-x).toFixed(2).replace(/^0/,"")+'</u>':x.toFixed(2).replace(/^0/,""); }}); }
  if(t.ex) rows.push({h:"展示",v:t.ex,low:true,f:2});
  if(t.wt&&t.wt.some(function(x){ return x!=null; })) rows.push({h:"体重",v:t.wt,raw:true,f:1});  /* 軽いほど展示が速く出やすい。順位の色は付けない（12/14） */
  if(t.ori) t.ori.h.forEach(function(h,j){ rows.push({h:h,v:t.ori.v[j],low:true,f:2}); });
  if(t.tl) rows.push({h:"チルト",v:t.tl,raw:true,f:1});
  var tm=new Date(t.t+9*3600e3).toISOString().slice(11,16);
  return dzGrid("tj6","展示",tm+" 取得",rc.boats,rows,'タイムは速い順。下線はフライング。'+(t.ori?'オリ展の項目は場によって違います。':'')+'出典：公式の直前情報・BOATCAST');
}
function dzTjApply(force){
  clearTimeout(DZ_TJ_T);
  if(view.page!=="race") return;
  var v=venues[view.key], rc=v&&v.races[view.rno]; if(!v||!rc) return;
  var key=view.key, rno=view.rno;
  dzTjGet(v,force).then(function(d){
    if(view.page!=="race"||view.key!==key||view.rno!==rno) return;
    var t=d.races[String(rno)]||null, html=dzTjHtml(v,rc,t), old=document.querySelector("#app .tj6");
    if(old){ if(old.outerHTML!==html){ if(html){ old.insertAdjacentHTML("afterend",html); old.remove(); } else old.remove(); } }
    else if(html){ var at=document.querySelector("#app .cmp6"); if(at) at.insertAdjacentHTML("beforebegin",html); }
    if(raceStatus(v.hd,rc.deadline)==="pre") DZ_TJ_T=setTimeout(function(){ dzTjApply(true); },60000);
  });
}
(function(){ var base=render; render=function(){ base(); dzTjApply(false); }; dzTjApply(false); })();

/* 6艇の比較も同じ縦の列の形に（並びは常に1〜6号艇。並び替えは下の選手の札に効く） */
cmp6Table=function(boats){
  if(!boats||!boats.length) return "";
  var by={}; boats.forEach(function(r){ by[parseInt(g(r,"枠"),10)]=r; });
  var col=function(k){ return [1,2,3,4,5,6].map(function(l){ var x=by[l]?parseFloat(g(by[l],k)):NaN; return isNaN(x)?null:x; }); };
  var rows=[
    {h:"級別",v:[1,2,3,4,5,6].map(function(l){ return by[l]?g(by[l],"級別"):null; }),raw:true,fmt:function(x){ return '<span class="kyu kyu-'+esc(x)+'">'+esc(x)+'</span>'; }},
    {h:"平均<wbr>ST",v:col("平均ST"),low:true,f:2,fmt:function(x){ return x.toFixed(2).replace(/^0/,""); }},
    {h:"全国<wbr>勝率",v:col("全国勝率"),f:2},
    {h:"当地<wbr>勝率",v:col("当地勝率"),f:2},
    {h:"機2連",v:col("モーター2連率"),f:1},
    {h:"機3連",v:col("モーター3連率"),f:1}
  ];
  return dzGrid("cmp6","6艇の比較","",boats,rows,"平均STは早い順。機2連・機3連はモーターの2連対率・3連対率（%）");
};

/* 枠別成績も縦の列の形に（12/14）。横に1〜6号艇、縦に走行・1着・2連対・3連対。
   各％の下に、同じ枠の全選手平均との差を小さく出す（+は平均より上）。走行20未満は薄い字で、順位の色を付けない */
wakuStatsTable=function(boats){
  if(!WS||!WS.cells||!WS.base||!WS.meta) return "";
  var ps=WS.meta.periods||[], i=ps.indexOf(PSEL.ws);
  if(i<0){ i=ps.indexOf("1y"); if(i<0) i=ps.length-1; PSEL.ws=ps[i]; }
  var by={}; boats.forEach(function(r){ by[parseInt(g(r,"枠"),10)]=r; });
  var C=[1,2,3,4,5,6].map(function(l){ var r=by[l]; if(!r) return null; var a=WS.cells[g(r,"登録番号")]&&WS.cells[g(r,"登録番号")][String(l)]; return (a&&a[i])||[0,0,0,0]; });
  var B=[1,2,3,4,5,6].map(function(l){ return (WS.base[i]&&WS.base[i][String(l)])||[0,0,0,0]; });
  function rate(k){ return C.map(function(c){ return c&&c[0]?c[k]/c[0]*100:null; }); }
  function rv(k){ return C.map(function(c){ return c&&c[0]>=20?c[k]/c[0]*100:null; }); }
  function fmt(k){ return function(x,j){ var c=C[j], b=B[j], d=b[0]?x-b[k]/b[0]*100:null;
    return '<span class="'+(c[0]<20?'wz-thin':'')+'">'+Math.round(x)+'<small class="wz-pc">%</small></span>'+(d==null?'':'<small class="wz-d '+(d>=0?'up':'dn')+(c[0]<20?' wz-thin':'')+'">'+(d>=0?'+':'')+Math.round(d)+'</small>'); }; }
  var rows=[
    {h:"走行",v:C.map(function(c){ return c?c[0]:null; }),raw:true},
    {h:"1着",v:rate(1),rv:rv(1),fmt:fmt(1)},
    {h:"2連対",v:rate(2),rv:rv(2),fmt:fmt(2)},
    {h:"3連対",v:rate(3),rv:rv(3),fmt:fmt(3)}
  ];
  var grid=dzGrid("wz","","",boats,rows,"小さい数字は同じ枠の全選手平均との差（ポイント）。走行20未満は薄い字で、順位の色を付けない");
  return '<details class="ns" data-dk="waku" open><summary>'
    +'<span class="ns-badge">枠別成績</span><span class="ns-sum">その枠に入ったとき、どれだけ来ていたか</span><span class="ns-caret"></span></summary>'
    +'<div class="ns-body">'+periodTabs("ws", ps, PSEL.ws)+grid
    +'<details class="ns-help" data-dk="waku-help"><summary>表の読み方</summary><dl>'
    +'<dt>この表は何か</dt><dd>その選手がその枠で走ったとき、1着・2着以内・3着以内に入った割合。進入が変わった分も枠番のまま数えている。</dd>'
    +'<dt>小さい数字</dt><dd>同じ期間・同じ枠の全選手平均との差。+5なら平均より5ポイント上。</dd>'
    +'<dt>「-」のセル</dt><dd>その期間にその枠で1走もしていない。0%ではない。</dd>'
    +'<dt>薄い字</dt><dd>走行数が20未満。1回の増減で大きく動くので、順位の色も付けていない。</dd>'
    +'<dt>出典</dt><dd>公式競走成績。補正はかけていない実数そのまま。</dd>'
    +'</dl></details></div></details>';
};

/* 選手ごとの札は、見出し（艇番・級別・名前）だけにたたむ（座組み整理 案2・12/14）。見出しを押すと開く。「6人とも開く」もある。
   締切前に見るのは上の展示と6艇の比較。詳しく調べたいときだけ開く。開いた状態はこの画面にいる間だけ覚える */
var DZ_BT_OPEN={};
function dzBtApply(){
  if(view.page!=="race") return;
  var bs=[].slice.call(document.querySelectorAll("#app .boat[id^=bt]")); if(!bs.length) return;
  var key=view.key+"_"+view.rno, st=DZ_BT_OPEN[key]||(DZ_BT_OPEN[key]={});
  bs.forEach(function(b){
    var l=b.id.slice(2), top=b.querySelector(".boat-top"); if(!top) return;
    /* 名前を押すと選手のページへ移ってしまい、開こうとした人が迷う（12/14 点検）。名前は開閉に使い、選手のページへは「詳細」だけで行く */
    var pa=top.querySelector("a.pname");
    if(pa){ var det=pa.querySelector(".badge-detail"), sp=document.createElement("span"); sp.className="pname"; sp.textContent=pa.textContent.replace(/詳細$/,"");
      var a2=document.createElement("a"); a2.className="pdet"; a2.href=pa.getAttribute("href"); a2.textContent="詳細"; a2.setAttribute("aria-label",sp.textContent+"の選手のページへ");
      pa.replaceWith(sp); sp.after(a2); }
    b.classList.toggle("bt-closed",!st[l]);
    top.setAttribute("role","button"); top.setAttribute("tabindex","0"); top.setAttribute("aria-expanded",st[l]?"true":"false");
    if(!top.__bt){ top.__bt=1;
      var tg=function(e){ if(e.target.closest("a,button")) return; if(e.type==="keydown"&&e.key!=="Enter"&&e.key!==" ") return; if(e.type==="keydown") e.preventDefault();
        st[l]=!st[l]; b.classList.toggle("bt-closed",!st[l]); top.setAttribute("aria-expanded",st[l]?"true":"false"); dzBtAll(); };
      top.addEventListener("click",tg); top.addEventListener("keydown",tg); }
  });
  var bar=document.getElementById("dzBtBar");
  if(!bar){ bar=document.createElement("div"); bar.id="dzBtBar"; bar.className="bt-bar"; bar.innerHTML='<span>選手ごとの詳しい成績</span><button type="button" id="dzBtAllBtn"></button>'; bs[0].parentNode.insertBefore(bar,bs[0]);
    /* 並べ替えは選手の札にだけ効くので、札のすぐ上へ移す（表の上にあると、表が並び替わると思われる・12/14 点検） */
    var sb=document.querySelector("#app .sortbar"); if(sb) bar.after(sb);
    bar.querySelector("button").addEventListener("click",function(){ var all=bs.every(function(b){ return !b.classList.contains("bt-closed"); });
      document.querySelectorAll("#app .boat[id^=bt]").forEach(function(b){ st[b.id.slice(2)]=!all; }); dzBtApply(); }); }
  dzBtAll();
  function dzBtAll(){ var btn=document.getElementById("dzBtAllBtn"); if(!btn) return; var all=[].slice.call(document.querySelectorAll("#app .boat[id^=bt]")).every(function(b){ return !b.classList.contains("bt-closed"); }); btn.textContent=all?"6人ともたたむ":"6人とも開く"; }
}
(function(){ var base=render; render=function(){ base(); dzBtApply(); }; dzBtApply(); })();
