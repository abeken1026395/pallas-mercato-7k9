
/* ===== 実験場（DZ-1）の追加 ===== */
/* --- 文字の整え（本番の siteFrame.js・kata.js と同じ） --- */
var DZ_EMO=/(?:\p{Extended_Pictographic}|[\u{1F1E6}-\u{1F1FF}])️?|️|‍/gu;
var DZ_FIX=/[０-９Ａ-Ｚａ-ｚ\u{1F1E6}-\u{1F1FF}‍️→›»—―─]|\p{Extended_Pictographic}/u;
var DZ_KEEP="📍©®★☆▶◀▲▼△▽◆◇■□●○◎✓✔✕✖①②③④⑤⑥";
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
    t.nodeValue=nv.replace(/^\s+(?=\S)/,"");
  });
}

/* --- 押せる span をキーボードでも（Enter は押したとき、Space は離したとき） --- */
var DZ_PRESS=".nstab-b,.tjs-t,.ksk-btn,.ksk-chip,.oshi-follow,.oshi-clear,.vhead,.kz-open,.ksk-link";
function dzA11y(root){
  Array.prototype.forEach.call((root||document).querySelectorAll(DZ_PRESS),function(el){
    if(/^(A|BUTTON|SUMMARY)$/.test(el.tagName)) return;
    if(!el.getAttribute("role")) el.setAttribute("role","button"); if(el.tabIndex<0) el.tabIndex=0;
    if(!el.__dzk){ el.__dzk=1;
      el.addEventListener("keydown",function(e){ if(e.key==="Enter"){ e.preventDefault(); el.click(); } else if(e.key===" ") e.preventDefault(); });
      el.addEventListener("keyup",function(e){ if(e.key===" "){ e.preventDefault(); el.click(); } }); }
  });
  Array.prototype.forEach.call(document.querySelectorAll(".dsw-btn"),function(b){ b.setAttribute("aria-pressed",b.classList.contains("on")?"true":"false"); });
}

/* --- 使い勝手：締切の線（15分以内は細い灰・5分以内は太い橙）と、締切済みを下にたたむ --- */
var DZ_PAST_OPEN=false;
function dzDeadline(){
  var isToday=(SRC==='highlights.json' && !ISNEXT), nm=nowMinJST();
  Array.prototype.forEach.call(document.querySelectorAll("#list .race[data-dl]"),function(el){
    var dl=+el.dataset.dl, rem=dl-nm, ok=isToday&&dl<99999&&rem>=0;
    el.classList.toggle("t5",ok&&rem<=5); el.classList.toggle("t15",ok&&rem>5&&rem<=15);
    var h=el.querySelector(".rhead"); if(h&&!h.__lb){ h.__lb=1; }
  });
}
function dzLegend(){
  var list=document.getElementById("list"); if(!list||(VIEW!=="hot"&&VIEW!=="firm")||!(SRC==='highlights.json'&&!ISNEXT)) return;
  if(list.querySelector(".dz-lg")||!list.querySelector(".race")) return;
  var p=document.createElement("p"); p.className="dz-lg"; p.textContent="札の上の線：細い灰＝締切15分以内、太い橙＝5分以内。締切を過ぎたレースは一番下にたためてあります。";
  list.insertBefore(p,list.firstChild);
}
function dzFoldPast(){
  var list=document.getElementById("list"); if(!list||(VIEW!=="hot"&&VIEW!=="firm")) return;
  var past=Array.prototype.filter.call(list.children,function(c){ return c.classList&&c.classList.contains("race")&&c.classList.contains("past"); });
  var old=list.querySelector(".pastfold"); if(old) old.remove();
  if(!past.length) return;
  var d=document.createElement("details"); d.className="pastfold"; if(DZ_PAST_OPEN) d.open=true;
  d.innerHTML='<summary>締切済み '+past.length+'レース</summary><div class="pastfold-in"></div>';
  d.addEventListener("toggle",function(){ DZ_PAST_OPEN=d.open; });
  var box=d.querySelector(".pastfold-in"); past.forEach(function(p){ box.appendChild(p); });
  list.appendChild(d);
  if(!list.querySelector(":scope > .race")){ var e=document.createElement("div"); e.className="empty pastfold-empty"; e.textContent="この先の締切はありません。締切済みのレースは下にたたんであります。"; list.insertBefore(e,d); }
}
(function(){
  var base=render;
  render=function(){
    var a=document.activeElement, uid=a&&a.closest&&a.closest(".race")?a.closest(".race").dataset.uid:null, top=uid?a.getBoundingClientRect().top:0;
    base(); dzFoldPast(); dzLegend(); dzDeadline(); dzA11y(document.getElementById("list")); dzText(document.getElementById("list"));
    if(uid){ var r=document.querySelector('.race[data-uid="'+CSS.escape(uid)+'"] > .rhead'); if(r){ r.focus({preventScroll:true}); var d=r.getBoundingClientRect().top-top; if(Math.abs(d)>1) window.scrollBy(0,d); } }
  };
  var rd=refreshDeadlineState; refreshDeadlineState=function(){ rd(); dzDeadline(); };
  dzA11y(document); dzText(document.querySelector(".pg-h")); dzText(document.querySelector(".tabs")); dzText(document.getElementById("oshibar"));
  var kb=document.getElementById("kskAllBar"); if(kb) dzText(kb);
})();

/* --- 使い勝手：下へ送るときは上の帯を隠し、荒れ・堅め・場別の帯を一番上に張り付ける。上へ戻すと帯を出す --- */
(function(){
  var lastY=window.scrollY, ticking=false, bar=document.querySelector("header.bar");
  function hh(){ return bar?bar.getBoundingClientRect().height:0; }
  function upd(){
    ticking=false; var y=window.scrollY, dy=y-lastY;
    if(Math.abs(dy)<6) return;
    var hide=dy>0&&y>240 && !document.documentElement.classList.contains("vs-open");
    document.body.classList.toggle("hdr-up",hide);
    document.documentElement.style.setProperty("--hdr-h",(hide?0:hh())+"px");
    lastY=y;
  }
  document.documentElement.style.setProperty("--hdr-h",hh()+"px");
  window.addEventListener("scroll",function(){ if(!ticking){ ticking=true; requestAnimationFrame(upd); } },{passive:true});
  window.addEventListener("resize",function(){ if(!document.body.classList.contains("hdr-up")) document.documentElement.style.setProperty("--hdr-h",hh()+"px"); });
})();
