
/* ===== 実験場（DZ-1）の追加：押せる所をキーボードと読み上げでも使えるようにし、描き直しでフォーカスを失わない ===== */
var DZ_PRESS=".watchbtn,.sortbtn,.yomibtn,.fortune-bar,.zbtn,.fortune-reset,.harvest-x,.harvest-all,.rchip[data-k],.my-row[data-k]";
function dzA11y(){
  var app=document.getElementById("app"); if(!app) return;
  Array.prototype.forEach.call(app.querySelectorAll(DZ_PRESS),function(el){
    if(/^(A|BUTTON)$/.test(el.tagName)) return;
    el.setAttribute("role","button"); if(el.tabIndex<0) el.tabIndex=0;
    if(el.classList.contains("sortbtn")||el.classList.contains("yomibtn")||el.classList.contains("zbtn")) el.setAttribute("aria-pressed",el.classList.contains("on")?"true":"false");
    if(el.classList.contains("fortune-bar")) el.setAttribute("aria-expanded",FORT_OPEN?"true":"false");
    if(!el.__dzk){ el.__dzk=1; el.addEventListener("keydown",function(e){ if(e.key==="Enter"||e.key===" "){ e.preventDefault(); el.click(); } }); }
  });
}
function dzFocusKey(el){
  if(!el||!el.closest||!el.closest("#app")) return null;
  var sel=el.tagName.toLowerCase(), cl=(el.className&&typeof el.className==="string")?el.className.split(/\s+/).filter(function(c){return c&&c!=="on";})[0]:"";
  if(el.id) return {s:"#"+el.id,i:0};
  if(cl) sel+="."+cl;
  ["data-r","data-k","data-s","data-y","data-hd","data-sign","data-go","data-toban","data-p","data-t"].forEach(function(a){ var v=el.getAttribute(a); if(v!=null) sel+='['+a+'="'+String(v).replace(/"/g,'\\"')+'"]'; });
  var all=document.querySelectorAll("#app "+sel); return {s:sel,i:Math.max(0,Array.prototype.indexOf.call(all,el))};
}
(function(){
  var base=render;
  render=function(){
    var k=dzFocusKey(document.activeElement), y=window.scrollY;
    base(); dzA11y();
    if(k){ var all=document.querySelectorAll("#app "+k.s), el=all[k.i]||all[0]; if(el&&el.focus){ el.focus({preventScroll:true}); window.scrollTo(0,y); } }
  };
  dzA11y();
})();
