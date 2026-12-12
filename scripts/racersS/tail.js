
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
