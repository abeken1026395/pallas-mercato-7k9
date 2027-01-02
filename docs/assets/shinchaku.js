/* 下部タブの小さな丸と連続来訪の記録（再訪設計書 izonSekkei 段階1・2・2026-11-10）
   見どころ：今日（JST）まだ見どころを開いていなければ丸を付ける
   結果　　：この端末で保存した買い目のレースが締切から15分過ぎ、そのあと結果を開いていなければ丸を付ける
   色はアクセントの1色だけ（赤は使わない）。点滅・音はなし。保存先は dz_seen（/hikae/ の対象） */
(function(){
  function jd(t){ return new Date((t||Date.now())+9*3600e3).toISOString().slice(0,10).replace(/-/g,""); }
  function obj(k){ try{ var v=JSON.parse(localStorage.getItem(k)||"{}"); return (v&&typeof v==="object"&&!Array.isArray(v))?v:{}; }catch(e){ return {}; } }
  var S=obj("dz_seen");
  function put(){ try{ localStorage.setItem("dz_seen",JSON.stringify(S)); }catch(e){} }
  /* 連続来訪（izonSekkei 段階2・2026-11-10）。日本時間の日付で区切り、前日に来ていなければ1日目に戻す。自己ベストは残す。保存先 dz_visit */
  (function(){
    var V=obj("dz_visit"), td=jd(), y=jd(Date.now()-864e5), n=function(x){ x=+x; return isFinite(x)&&x>0&&x<100000?Math.floor(x):0; };
    if(V.last===td) return;
    var s=(V.last===y&&n(V.streak))?n(V.streak)+1:1;
    var W={last:td,streak:s,best:Math.max(n(V.best),s)};
    try{ localStorage.setItem("dz_visit",JSON.stringify(W)); }catch(e){}
  })();
  var p=location.pathname;
  if(/\/highlights\/(index\.html)?$/.test(p)){ S.hl=jd(); put(); }
  if(/\/results\/(index\.html)?$/.test(p)){ S.rs=Date.now(); put(); }

  var now=Date.now(), rsNew=false, B=obj("dz_bets");
  Object.keys(B).forEach(function(k){
    var m=/^\d{2}_(\d{4})(\d{2})(\d{2})_\d{1,2}$/.exec(k), e=B[k], d=e&&typeof e.d==="string"?/^(\d{1,2}):(\d{2})$/.exec(e.d):null;
    if(!m||!d||!e||!Array.isArray(e.b)||!e.b.some(function(x){ return x&&typeof x==="object"; })) return;
    var t=Date.UTC(+m[1],+m[2]-1,+m[3],+d[1]-9,+d[2])+15*60e3;
    if(t<=now&&now-t<2*864e5&&(+S.rs||0)<t) rsNew=true;
  });
  var hlNew=S.hl!==jd();
  /* 新しい項目の知らせ（2027-01-03 けん「下部メニューに点・メニュー内のスリット盤へNEWを1週間」）。
     2027-01-09（JST）まで。メニューの緑の点はメニューを一度開いたら消える（dz_seen.mn）。NEW は期間中ずっと出す */
  var NEW_TO=Date.UTC(2027,0,9,15,0), NEW_KEY="slitban", newOn=now<NEW_TO, mnNew=newOn&&S.mn!==NEW_KEY;
  function seenMenu(){ if(S.mn===NEW_KEY) return; S.mn=NEW_KEY; put(); mnNew=false;
    Array.prototype.forEach.call(document.querySelectorAll(".dz-dot.dz-g"),function(d){ var b=d.parentNode; d.remove(); if(b&&b.dataset.dzLabel){ b.setAttribute("aria-label",b.dataset.dzLabel); } }); }
  function markMenu(){
    ["dzfMore","moreBtn"].forEach(function(id){ var b=document.getElementById(id); if(!b||!mnNew||b.querySelector(".dz-dot")) return;
      var s=document.createElement("span"); s.className="dz-dot dz-g"; s.setAttribute("aria-hidden","true"); b.appendChild(s);
      b.dataset.dzLabel=b.getAttribute("aria-label")||""; if(!b.dataset.dzLabel) b.removeAttribute("data-dz-label");
      b.setAttribute("aria-label","メニュー（新しい項目あり）"); });
    ["dzfMore","moreBtn","menuTop","dzfMenuTop"].forEach(function(id){ var b=document.getElementById(id); if(b&&!b.dataset.dzSeen){ b.dataset.dzSeen="1"; b.addEventListener("click",seenMenu); } });
    if(!newOn) return;
    Array.prototype.forEach.call(document.querySelectorAll('#dzfSheet a[href$="slitban/"] b, #sheet a[href$="slitban/"] b'),function(t){
      if(t.querySelector(".dz-new")) return; var i=document.createElement("i"); i.className="dz-new"; i.textContent="NEW"; t.appendChild(i); });
  }

  function mark(){
    var navs=document.querySelectorAll("nav.dzf-tb, nav.tb");
    if(!navs.length) return false;
    Array.prototype.forEach.call(navs,function(nav){
      Array.prototype.forEach.call(nav.querySelectorAll("a[href]"),function(a){
        var h=a.getAttribute("href")||"", on=/highlights\/$/.test(h)?hlNew:/results\/$/.test(h)?rsNew:null;
        if(on===null||a.getAttribute("aria-current")==="page"||a.classList.contains("on")) return;
        if(on&&!a.querySelector(".dz-dot")){
          var s=document.createElement("span"); s.className="dz-dot"; s.setAttribute("aria-hidden","true"); a.appendChild(s);
          a.setAttribute("aria-label",a.textContent.trim()+"（新しい内容あり）");
        }
      });
    });
    markMenu();
    return true;
  }
  var st=document.createElement("style");
  st.textContent="nav.dzf-tb a,nav.tb a,#dzfMore,#moreBtn{position:relative}.dz-dot{position:absolute;top:8px;left:calc(50% + 8px);width:8px;height:8px;border-radius:50%;background:#7fb4ff;box-shadow:0 0 0 2px #0e1d30;pointer-events:none}.dz-dot.dz-g{background:#3fd18a}.dz-new{display:inline-block;font-style:normal;font-size:12px;font-weight:800;line-height:1.5;padding:0 5px;margin-left:6px;color:#062015;background:#3fd18a;vertical-align:1px;letter-spacing:.02em}";
  document.head.appendChild(st);
  if(!mark()) document.addEventListener("DOMContentLoaded",mark);
})();
