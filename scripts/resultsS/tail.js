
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

/* --- 使い勝手：下へ送るときは上の帯を隠し、開いている場の見出しを一番上に張り付ける。上へ戻すと帯を出す --- */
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

/* --- 使い勝手：開催日を前後に1日ずつ送る --- */
function dzDayNav(){
  var sel=document.getElementById("dsel"), p=document.getElementById("dPrev"), n=document.getElementById("dNext"); if(!sel||!p||!n) return;
  var i=sel.selectedIndex, last=sel.options.length-1;
  /* 選択肢は新しい日が上。前＝古い日（下の選択肢）、次＝新しい日（上の選択肢） */
  p.disabled=(i<0||i>=last); n.disabled=(i<=0);
}
(function(){
  var sel=document.getElementById("dsel");
  function go(d){ var i=sel.selectedIndex+d; if(i<0||i>=sel.options.length) return; sel.selectedIndex=i; sel.dispatchEvent(new Event("change")); dzDayNav(); }
  document.getElementById("dPrev").addEventListener("click",function(){ go(1); });
  document.getElementById("dNext").addEventListener("click",function(){ go(-1); });
  sel.addEventListener("change",dzDayNav);
})();

/* --- 使い勝手：場へ移動の帯・場の見出しの張り付き・最新日の自動更新（開いた所とフォーカスを保つ） --- */
var DZ_DAY=null;
function dzJumpBar(day){
  var nav=document.getElementById("vjump"); if(!nav) return;
  var vs=(day&&day["場"])||[];
  if(vs.length<2){ nav.hidden=true; nav.innerHTML=""; return; }
  nav.innerHTML=vs.map(function(v){ return '<button type="button" class="vj" data-jcd="'+hfEsc(v["場コード"])+'">'+hfEsc(v["場名"])+'</button>'; }).join("");
  nav.hidden=false;
  dzText(nav);
}
document.addEventListener("click",function(e){
  var b=e.target.closest&&e.target.closest("#vjump .vj"); if(!b) return;
  var v=document.querySelector('#out details.venue[data-jcd="'+CSS.escape(b.dataset.jcd)+'"]'); if(!v) return;
  v.open=true;
  var bar=document.querySelector("header.bar"); v.style.scrollMarginTop=((bar?bar.offsetHeight:0)+8)+"px";
  v.scrollIntoView({block:"start"});
  var s=v.querySelector("summary"); if(s) s.focus({preventScroll:true});
});
function dzState(){
  var st={v:{},r:{}}, a=document.activeElement;
  Array.prototype.forEach.call(document.querySelectorAll("#out details.venue"),function(v){ st.v[v.dataset.jcd]=v.open;
    Array.prototype.forEach.call(v.querySelectorAll("details.race"),function(r){ if(r.open) st.r[v.dataset.jcd+"-"+r.dataset.r]=1; }); });
  if(a&&a.closest&&a.closest("#out")){ var v=a.closest("details.venue"), r=a.closest("details.race");
    st.f={jcd:v?v.dataset.jcd:null, r:r?r.dataset.r:null, top:a.getBoundingClientRect().top, race:!!(r&&a.parentElement===r)||a.tagName==="SUMMARY"}; }
  return st;
}
function dzRestore(st){
  Array.prototype.forEach.call(document.querySelectorAll("#out details.venue"),function(v){ if(v.dataset.jcd in st.v) v.open=st.v[v.dataset.jcd];
    Array.prototype.forEach.call(v.querySelectorAll("details.race"),function(r){ if(st.r[v.dataset.jcd+"-"+r.dataset.r]) r.open=true; }); });
  if(st.f){ var v=document.querySelector('#out details.venue[data-jcd="'+CSS.escape(st.f.jcd||"")+'"]'), el=null;
    if(v&&st.f.r){ var r=v.querySelector('details.race[data-r="'+CSS.escape(st.f.r)+'"]'); el=r&&r.querySelector("summary"); } else if(v) el=v.querySelector("summary");
    if(el){ el.focus({preventScroll:true}); var d=el.getBoundingClientRect().top-st.f.top; if(Math.abs(d)>1) window.scrollBy(0,d); } }
}
(function(){
  var base=renderDay;
  renderDay=function(day){
    DZ_DAY=day; base(day); dzJumpBar(day); dzDayNav(); dzText(document.getElementById("out")); dzText(document.getElementById("dmeta"));
    var lv=document.getElementById("dzLive"); if(lv&&day&&day["開催日"]) lv.textContent=fmtDate(day["開催日"])+"の結果（"+(day["場数"]||0)+"場）";
  };
  /* 一番新しい開催日を見ているときは、60秒ごとに読み直す（画面が隠れている間は止める） */
  setInterval(function(){
    var sel=document.getElementById("dsel"); if(!sel||document.hidden||sel.selectedIndex!==0||!DZ_DAY) return;
    var hd=sel.value;
    fetch("./results/data/"+hd+".json",{cache:"no-cache"}).then(function(r){ return r.ok?r.json():null; }).then(function(day){
      if(!day||sel.value!==hd) return;
      if(JSON.stringify(day)===JSON.stringify(DZ_DAY)) return;
      var st=dzState(), y=window.scrollY; renderDay(day); dzRestore(st); if(!st.f) window.scrollTo(0,y);
    }).catch(function(){});
  },60000);
  dzText(document.querySelector(".pg-h")); dzDayNav();
})();
