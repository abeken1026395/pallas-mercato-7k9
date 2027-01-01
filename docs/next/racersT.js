/* 実験場 出走表T：出走表S の描いた画面に、あとから手を入れるだけ。数字は画面にある物をそのまま使い、新しく計算しない */
(function(){
  var app=document.getElementById("app"), pick=0, race="", q=false;
  var WK=["","#f4f4f4","#111111","#d82a33","#2b6fdc","#f2d02e","#22843d"], TX=["","#111","#fff","#fff","#fff","#111","#fff"];
  function el(t,c,x){ var e=document.createElement(t); if(c) e.className=c; if(x!=null) e.textContent=x; return e; }
  function head(){
    var h=app.querySelector(".race-head"); if(!h) return;
    if(!h.classList.contains("t-h")){
      h.classList.add("t-h");
      var sp=h.querySelectorAll(".dl > span:not(.cd)"), kk=h.querySelector(".kikaku");
      if(sp[0]) sp[0].classList.add("t-dl");
      if(sp[1]){ sp[1].classList.add("t-nm"); if(kk) sp[1].textContent=kk.textContent+"　"+sp[1].textContent; }
      for(var i=2;i<sp.length;i++) sp[i].classList.add("t-full");
    }
    day(h);
  }
  /* 1日の線。コマ＝レース、縦の線＝今（締切と締切の間は時刻で割って置く） */
  function day(h){
    var v=venues[view.key]; if(!v) return;
    var rs=Object.keys(v.races).map(Number).sort(function(a,b){return a-b;}); if(!rs.length) return;
    var n=rs.length, ms=rs.map(function(r){ return minsToClose(v.hd,v.races[r].deadline); });
    if(ms.some(function(m){ return m===null||m===undefined; })) return;
    var k=ms.findIndex(function(m){ return m>=0; }), pos=null, t;
    if(k<0) t="全レース締切済み";
    else if(Math.abs(ms[k])>=9999) return;
    else { t="いま 次は"+rs[k]+"R"; if(k>0){ var w=ms[k]-ms[k-1]; pos=(k+(w>0?-ms[k-1]/w:0))/n; } else { pos=0; t="1Rはこれから"; } }
    var key=[view.key,view.rno,k,pos===null?"":pos.toFixed(3)].join("|"), o=h.querySelector(".t-day");
    if(o&&o.dataset.k===key) return;
    var d=el("div","t-day"); d.dataset.k=key;
    var ln=el("div","t-ln"); ln.setAttribute("aria-hidden","true");
    rs.forEach(function(r,i){ ln.appendChild(el("i",r===view.rno?"me":(k<0||i<k?"d":""))); });
    if(pos!==null){ var b=el("b"); b.style.left=(pos*100)+"%"; ln.appendChild(b); }
    var lb=el("div","t-lb"); lb.appendChild(el("span",0,rs[0]+"R "+v.races[rs[0]].deadline)); lb.appendChild(el("span",0,t)); lb.appendChild(el("span",0,rs[n-1]+"R "+v.races[rs[n-1]].deadline));
    d.appendChild(ln); d.appendChild(lb);
    if(o) o.replaceWith(d); else h.appendChild(d);
  }
  function tables(){
    [].forEach.call(app.querySelectorAll(".dzg table"),function(t){
      if(t.classList.contains("t-tb")||t.querySelectorAll("th.gh").length!==6) return;
      t.classList.add("t-tb");
      [].forEach.call(t.querySelectorAll("th.gh"),function(h,i){
        var nm=h.querySelector("span"), b=el("button","t-pk"); b.type="button"; b.dataset.b=i+1;
        b.setAttribute("aria-label",(i+1)+"号艇 "+(nm?nm.textContent:"")+"だけ明るくする");
        while(h.firstChild) b.appendChild(h.firstChild); h.appendChild(b);
      });
      if(t.closest(".cmp6")) [].forEach.call(t.rows,function(r){
        var g=r.querySelector("th.gl"); if(!g||!g.textContent.trim()) return;
        var vs=[].map.call(r.cells,function(c){ return parseFloat(c.textContent); }).slice(1);
        if(vs.filter(function(x){ return !isNaN(x); }).length<2) return;
        var s=g.textContent, b=el("button","t-rw"), sp=el("span"); b.type="button"; b.setAttribute("aria-haspopup","dialog"); b.setAttribute("aria-label",s+"の6艇の差を見る");
        while(g.firstChild) sp.appendChild(g.firstChild); b.appendChild(sp); g.appendChild(b);
      });
    });
    [].forEach.call(app.querySelectorAll(".lg1"),function(e){ if(e.textContent!=="黄緑＝1位") e.textContent="黄緑＝1位"; });
    [].forEach.call(app.querySelectorAll(".lg2"),function(e){ if(e.textContent!=="白い下線＝2位") e.textContent="白い下線＝2位"; });
    var tw=app.querySelector(".tj6.wait .tj-wait"); if(tw&&!tw.dataset.t&&/^まだ出ていません/.test(tw.textContent)){ tw.dataset.t=1; tw.textContent="まだ。締切のおよそ15分前からここに入ります"; }
    var n=app.querySelector(".cmp6 .cmp-note"); if(n&&!n.dataset.t){ n.dataset.t=1; n.appendChild(el("span",0,"艇番を押すとその艇だけ明るく、左の項目名を押すと6艇の差が出ます。")); }
  }
  function paint(){
    [].forEach.call(app.querySelectorAll(".t-tb"),function(t){ [].forEach.call(t.rows,function(r){ [].forEach.call(r.cells,function(c,i){ if(i) c.classList.toggle("t-off",!!pick&&i!==pick); }); }); });
    [].forEach.call(app.querySelectorAll(".t-pk"),function(b){ b.setAttribute("aria-pressed",String(+b.dataset.b===pick)); });
    [].forEach.call(app.querySelectorAll(".boat"),function(b){ var l=b.querySelector(".lane-num"); b.classList.toggle("t-off",!!pick&&!!l&&parseInt(l.textContent,10)!==pick); });
  }
  function run(){
    q=false; var on=view.page==="race"; document.body.classList.toggle("t-race",on);
    var id=on?view.key+"|"+view.rno:""; if(id!==race){ race=id; pick=0; }
    if(!on) return;
    head(); tables(); paint();
    var u=document.getElementById("updated"); if(u&&!app.querySelector(".t-upd")) app.appendChild(el("p","t-upd",u.textContent));
  }
  function ask(){ if(!q){ q=true; requestAnimationFrame(run); } }
  function sheet(btn){
    var tr=btn.closest("tr"), t=btn.closest("table"), s=btn.textContent, low=/ST/.test(s);
    var it=[].slice.call(tr.cells,1).map(function(c,i){ var nm=t.querySelectorAll(".t-pk span")[i]; return {i:i+1,n:nm?nm.textContent:"",s:c.textContent.trim(),v:parseFloat(c.textContent),g:c.classList.contains("g1")?"g1":c.classList.contains("g2")?"g2":""}; });
    var ok=it.filter(function(x){ return !isNaN(x.v); }); ok.sort(function(a,b){ return (low?a.v-b.v:b.v-a.v)||a.i-b.i; });
    var mn=Math.min.apply(0,ok.map(function(x){return x.v;})), mx=Math.max.apply(0,ok.map(function(x){return x.v;}));
    var lo=ok[ok.length-1].s, hi=ok[0].s;
    var w=el("div"), bd=el("div","t-bd"), sh=el("div","t-sh"), hd=el("header"), h=el("h2",0,s), x=el("button",0,"閉じる"), ax=el("div","t-ax"), sc=el("span"), ol=el("ol");
    sh.setAttribute("role","dialog"); sh.setAttribute("aria-modal","true"); sh.setAttribute("aria-label",s+"の6艇の差"); sh.tabIndex=-1; x.type="button";
    sc.appendChild(el("i",0,lo)); sc.appendChild(el("i",0,hi)); [].forEach.call(sc.children,function(e){ e.style.fontStyle="normal"; });
    ax.appendChild(el("span")); ax.appendChild(sc); ax.appendChild(el("span"));
    var dots=[];
    ok.concat(it.filter(function(o){ return isNaN(o.v); })).forEach(function(o){
      var li=el("li",o.g), n=el("span","n"), b=el("b",0,o.i), g=el("span","t-gg"); b.style.background=WK[o.i]; b.style.color=TX[o.i]; if(o.i===2) b.style.boxShadow="inset 0 0 0 1px #59647a";
      n.appendChild(b); n.appendChild(document.createTextNode(o.n)); g.setAttribute("aria-hidden","true");
      if(!isNaN(o.v)){ var d=el("i"), p=mx>mn?(o.v-mn)/(mx-mn):1; if(low&&mx>mn) p=1-p; d.style.left="0%"; dots.push([d,p]); g.appendChild(d); }
      li.appendChild(n); li.appendChild(g); li.appendChild(el("span","v",o.s||"-")); ol.appendChild(li);
    });
    hd.appendChild(h); hd.appendChild(x); sh.appendChild(hd); sh.appendChild(ax); sh.appendChild(ol);
    sh.appendChild(el("p",0,(low?"右ほど早い。":"右ほど高い。")+"目盛りはこの6艇の中の一番低い数字から一番高い数字まで（ゼロからではない）。".replace("一番低い数字から一番高い数字",low?"一番遅い数字から一番早い数字":"一番低い数字から一番高い数字")));
    w.appendChild(bd); w.appendChild(sh);
    var back=[].filter.call(document.body.children,function(e){ return !e.inert&&!/^(SCRIPT|STYLE)$/.test(e.tagName); });
    document.body.appendChild(w); back.forEach(function(e){ e.inert=true; }); document.documentElement.style.overflow="hidden";
    void sh.offsetHeight; w.classList.add("t-in"); sh.focus({preventScroll:true});
    setTimeout(function(){ dots.forEach(function(d){ d[0].style.left=(d[1]*100)+"%"; }); },120);
    var done=false;
    function close(){ if(done) return; done=true; w.classList.remove("t-in"); back.forEach(function(e){ e.inert=false; }); document.documentElement.style.overflow="";
      document.removeEventListener("keydown",key); window.removeEventListener("popstate",close);
      var r=btn.isConnected?btn:[].filter.call(app.querySelectorAll(".t-rw"),function(b){ return b.textContent===s; })[0]; if(r) r.focus({preventScroll:true});
      setTimeout(function(){ w.remove(); },500); }
    function key(e){ if(e.key==="Escape") close(); else if(e.key==="Tab"){ e.preventDefault(); x.focus(); } }
    bd.onclick=close; x.onclick=close; document.addEventListener("keydown",key); window.addEventListener("popstate",close);
  }
  app.addEventListener("click",function(e){
    var p=e.target.closest(".t-pk"), r=e.target.closest(".t-rw");
    if(p){ var n=+p.dataset.b; pick=pick===n?0:n; paint(); } else if(r) sheet(r);
  });
  new MutationObserver(ask).observe(app,{childList:true,subtree:true,characterData:true});
  run();
})();
