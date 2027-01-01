/* 実験場 トップ案T：夜の日本地図。線の上の光は「ひとつ前の締切」から「次の締切」までの実際の時刻で進む */
(function(){
"use strict";var T={};
var $=function(i){return document.getElementById("m-"+i);}, RAD=Math.PI/180, RM=matchMedia("(prefers-reduced-motion: reduce)").matches;
/* 場の位置（scripts/fetch_weather.py と同じ・数kmの精度） */
var V={"01":["桐生",36.4205,139.332],"02":["戸田",35.8108,139.689],"03":["江戸川",35.694,139.873],"04":["平和島",35.579,139.746],"05":["多摩川",35.662,139.509],"06":["浜名湖",34.713,137.608],"07":["蒲郡",34.82,137.22],"08":["常滑",34.883,136.833],"09":["津",34.733,136.523],"10":["三国",36.221,136.149],"11":["びわこ",35.048,135.902],"12":["住之江",34.61,135.479],"13":["尼崎",34.711,135.408],"14":["鳴門",34.172,134.61],"15":["丸亀",34.294,133.79],"16":["児島",34.462,133.79],"17":["宮島",34.303,132.311],"18":["徳山",34.051,131.809],"19":["下関",33.961,130.93],"20":["若松",33.908,130.81],"21":["芦屋",33.912,130.662],"22":["福岡",33.601,130.401],"23":["唐津",33.452,129.972],"24":["大村",32.921,129.961]};
var WK=["","#f4f4f4","#111111","#d82a33","#2b6fdc","#f2d02e","#22843d"], TX=["","#111","#fff","#fff","#fff","#111","#fff"];
var COL=[["平均ST",-1,2,"平均ST"],["全国勝率",1,2,"全国勝率"],["当地勝率",1,2,"当地勝率"],["モーター2連率",1,1,"機2連"]];
function han(s){return String(s||"").replace(/[０-９Ａ-Ｚａ-ｚ]/g,function(c){return String.fromCharCode(c.charCodeAt(0)-0xFEE0);});}
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e;}
/* 時刻。?t=1312 で試せる（実験場だけ） */
var OFF=0;(function(){var q=location.search.match(/[?&]t=(\d\d):?(\d\d)/);if(!q)return;var d=new Date(Date.now()+9*36e5);OFF=((+q[1]*60+ +q[2])-(d.getUTCHours()*60+d.getUTCMinutes()))*6e4-d.getUTCSeconds()*1e3;})();
function now(){return Date.now()+OFF;}
function ymd(){return new Date(now()+9*36e5).toISOString().slice(0,10).replace(/-/g,"");}

/* ---------- 地図 ---------- */
/* 色は topT.css の配色から読む */
var C={};function colors(){var g=getComputedStyle(document.documentElement);["land1","land2","dot","far","coast","g1","g2","edge","ledR"].forEach(function(k){C[k]=g.getPropertyValue("--m-"+k).trim();});C.led=g.getPropertyValue("--c-led").trim();landKey="";}
var box=$("mp"), cL=$("land"), cV=$("live"), gL=cL.getContext("2d"), gV=cV.getContext("2d"), W=0,H=0,DP=1, geo=null;
var cam={lo:135.2,la:34.9,s:1900,t:38}, landKey="";
function prep(a,step){var n=a.length/2,o=new Float32Array(n*3);for(var i=0;i<n;i++){var lo=a[i*2]/step*RAD,la=a[i*2+1]/step*RAD,c=Math.cos(la);o[i*3]=c*Math.sin(lo);o[i*3+1]=c*Math.cos(lo);o[i*3+2]=Math.sin(la);}return o;}
var M={};
function setM(){var l=cam.lo*RAD,p=cam.la*RAD,t=cam.t*RAD;M={sl:Math.sin(l),cl:Math.cos(l),sp:Math.sin(p),cp:Math.cos(p),st:Math.sin(t),ct:Math.cos(t),D:1500/cam.s,S:cam.s,cx:W/2,cy:H*.66};M.C2=-M.D*M.st;M.C3=1+M.D*M.ct;}
var P=[0,0,0];
/* 球の上の点を画面へ。h は地面からの高さ（半径を1とした値）。見えない裏側は false */
function pj(a,b,c,h){var x=a*M.cl-b*M.sl,f=a*M.sl+b*M.cl,y=M.cp*c-M.sp*f,z=M.sp*c+M.cp*f;
  if(y*M.C2+z*M.C3<1)return false; var k=1+(h||0);x*=k;y*=k;z=z*k-1;var d=y*M.st-z*M.ct,p=M.D/(M.D+d);if(M.D+d<.01)return false;
  P[0]=M.cx+M.S*x*p;P[1]=M.cy-M.S*(y*M.ct+z*M.st)*p;P[2]=p;return true;}
function vec(lo,la){var c=Math.cos(la*RAD);return [c*Math.sin(lo*RAD),c*Math.cos(lo*RAD),Math.sin(la*RAD)];}
Object.keys(V).forEach(function(k){V[k].v=vec(V[k][2],V[k][1]);});
function dots(a,col,r){gL.fillStyle=col;for(var i=0,n=fly||mov?6:3;i<a.length;i+=n)if(pj(a[i],a[i+1],a[i+2])){var x=P[0],y=P[1];if(x>-4&&x<W+4&&y>-4&&y<H+4){var q=Math.max(.7,r*P[2]);gL.fillRect(x-q/2,y-q/2,q,q*.8);}}}
function drawLand(){
  var k=[cam.lo.toFixed(4),cam.la.toFixed(4),cam.s.toFixed(1),cam.t.toFixed(2),W,H,!!geo,!!(fly||mov)].join();if(k===landKey)return;landKey=k;setM();
  var dp=fly||mov?1:DP;if(cL.width!==Math.round(W*dp)){cL.width=Math.round(W*dp);cL.height=Math.round(H*dp);}gL.setTransform(dp,0,0,dp,0,0);gL.clearRect(0,0,W,H);
  /* 地平線 */
  gL.beginPath();var st=false,hz=Math.acos(Math.min(1,1/Math.hypot(M.C2,M.C3)))*.997,cc=Math.atan2(-M.C2,M.C3);
  for(var i=-60;i<=60;i++){var az=i*RAD*1.4,sh=Math.sin(hz),ch=Math.cos(hz),lx=sh*Math.sin(az),ly0=sh*Math.cos(az),ly=ly0*Math.cos(cc)-ch*Math.sin(cc),lz=ly0*Math.sin(cc)+ch*Math.cos(cc);
    var u=lz-1,d=ly*M.st-u*M.ct,p=M.D/(M.D+d);if(M.D+d<.01)continue;var X=M.cx+M.S*lx*p,Y=M.cy-M.S*(ly*M.ct+u*M.st)*p;st?gL.lineTo(X,Y):gL.moveTo(X,Y);st=true;}
  gL.lineWidth=7;gL.strokeStyle=C.g2;gL.stroke();gL.lineWidth=1.2;gL.strokeStyle="rgba(196,207,203,.55)";gL.stroke();
  if(!geo)return;
  dots(geo.far,C.far,1.7);
  /* 陸の面 → 点 → 海岸線（にじみ＋細線） */
  gL.beginPath();geo.coast.forEach(function(a){var on=false;for(var i=0;i<a.length;i+=3){if(pj(a[i],a[i+1],a[i+2])){on?gL.lineTo(P[0],P[1]):gL.moveTo(P[0],P[1]);on=true;}else on=false;}});
  var lg=gL.createLinearGradient(0,H*.15,0,H);lg.addColorStop(0,C.land1);lg.addColorStop(1,C.land2);gL.fillStyle=lg;gL.fill();
  gL.lineJoin="round";var path=function(c,w){gL.strokeStyle=c;gL.lineWidth=w;gL.stroke();};if(!fly&&!mov)path(C.g1,11);if(!fly&&!mov)path(C.g2,5);
  gL.save();dots(geo.dots,C.dot,Math.min(2.6,1.2*Math.sqrt(cam.s/1900)));gL.restore();path(C.coast,1);
}
/* ---------- レース ---------- */
var R=[],cur=-1,sel=-1,follow=true,boats=null,KG=null,metric=0;
function nextI(){var t=now();for(var i=0;i<R.length;i++)if(R[i].t>t)return i;return -1;}
function prog(i){if(i<0)return 0;var b=R[i].t,a=i>0?R[i-1].t:b-30*6e4;if(a>=b)a=b-6e4;return Math.max(0,Math.min(1,(now()-a)/(b-a)));}
function soon(j){var t=now();for(var i=0;i<R.length;i++)if(R[i].j===j&&R[i].t>t)return R[i];return null;}
function arcPt(a,b,f){var d=Math.acos(Math.min(1,a[0]*b[0]+a[1]*b[1]+a[2]*b[2]));if(d<1e-5)return [a[0],a[1],a[2],0];var s=Math.sin(d),u=Math.sin((1-f)*d)/s,w=Math.sin(f*d)/s;return [a[0]*u+b[0]*w,a[1]*u+b[1]*w,a[2]*u+b[2]*w,Math.sin(Math.PI*f)*d*(.3-Math.min(.14,d))];}
function arc(a,b,f0,f1,col,w,dash){gV.beginPath();var on=false,n=40;for(var i=0;i<=n;i++){var q=arcPt(a,b,f0+(f1-f0)*i/n);if(pj(q[0],q[1],q[2],q[3])){on?gV.lineTo(P[0],P[1]):gV.moveTo(P[0],P[1]);on=true;}else on=false;}gV.setLineDash(dash||[]);gV.strokeStyle=col;gV.lineWidth=w;gV.stroke();gV.setLineDash([]);}
var hit=[],rise=1;
function drawLive(ts){
  setM();gV.setTransform(DP,0,0,DP,0,0);gV.clearRect(0,0,W,H);hit=[];if(!R.length)return;
  var t=now(),i=sel,rc=R[i],pr=i>0?R[i-1]:null,lab=[];
  /* この先3つの締切への薄い線 */
  for(var k=i+1;k<Math.min(R.length,i+4);k++)if(R[k].j!==R[k-1].j)arc(V[R[k-1].j].v,V[R[k].j].v,0,1,"rgba(196,207,203,"+(.34-.09*(k-i-1))+")",1,[2,5]);
  Object.keys(V).forEach(function(j){var o=V[j].v,s=soon(j),op=!!T[j];if(!pj(o[0],o[1],o[2]))return;var x=P[0],y=P[1],q=P[2];
    if(!op){gV.fillStyle="#cfe3dc";gV.fillRect(x-1.5,y-1.5,3,3);return;}
    var me=rc&&rc.j===j,m=s?(s.t-t)/6e4:1e3,h=s?(12+66*Math.max(0,1-m/60))*rise:0;
    hit.push([j,x,y,y-h-14]);if(h>0){var g=gV.createLinearGradient(0,y-h,0,y),c=me?C.ledR:"241,244,238";g.addColorStop(0,"rgba("+c+",.95)");g.addColorStop(1,"rgba("+c+",.12)");gV.fillStyle=g;gV.fillRect(x-(me?1.5:1),y-h,me?3:2,h);}
    gV.fillStyle=me?C.led:s?"#f1f4ee":"#cfe3dc";gV.beginPath();gV.ellipse(x,y,me?5:3,(me?5:3)*.62,0,0,7);gV.fill();
    lab.push([j,x,y-h,me?0:(R[i+1]&&R[i+1].j===j)?1:pr&&pr.j===j?2:3+m/1e3,!!s]);
  });
  if(rc){var b=V[rc.j].v;
    if(!RM&&i===cur&&pj(b[0],b[1],b[2])){var f=(ts%2200)/2200;gV.strokeStyle="rgba("+C.ledR+","+(.7*(1-f))+")";gV.lineWidth=1.5;gV.beginPath();gV.ellipse(P[0],P[1],6+26*f,(6+26*f)*.62,0,0,7);gV.stroke();}
    if(pr&&pr.j!==rc.j){var a=V[pr.j].v,g2=i===cur?prog(i):i<cur||cur<0?1:0;arc(a,b,0,1,"rgba(241,244,238,.5)",1.25);if(g2>0){arc(a,b,0,g2,"rgba("+C.ledR+",.34)",6);arc(a,b,0,g2,C.led,2);}
      if(i===cur){var q=arcPt(a,b,g2);if(pj(q[0],q[1],q[2],q[3])){gV.fillStyle="rgba("+C.ledR+",.3)";gV.beginPath();gV.arc(P[0],P[1],11,0,7);gV.fill();gV.fillStyle="#fbfff0";gV.beginPath();gV.arc(P[0],P[1],4,0,7);gV.fill();}}}}
  /* 場の名前：大事な順に、重ならない物だけ */
  lab.sort(function(a,b){return a[3]-b[3];});var used=[];
  lab.forEach(function(l){var me=l[3]===0,z=me?15:12,n=V[l[0]][0];gV.font=(me?"900 ":"700 ")+z+'px "Noto Sans JP","Hiragino Sans",sans-serif';var w=gV.measureText(n).width,y=l[2]-5,sp=[[l[1]-w/2,y],[l[1]+7,y+8],[l[1]-w-7,y+8]];
    for(var k=0;k<3;k++){var x=sp[k][0],yy=sp[k][1],r=[x-3,yy-z,x+w+3,yy+4];if(r[0]<4||r[2]>W-4||r[1]<70||r[3]>H-26&&!me)continue;if(used.some(function(u){return r[0]<u[2]&&r[2]>u[0]&&r[1]<u[3]&&r[3]>u[1];}))continue;used.push(r);gV.lineWidth=3;gV.strokeStyle=C.edge;gV.strokeText(n,x,yy);gV.fillStyle=me?C.led:l[4]?"#f1f4ee":"#dbeae4";gV.fillText(n,x,yy);break;}});
}
/* ---------- カメラ ---------- */
var fly=null,free=false,mov=false;
function aim(i){var r=R[i],b=V[r.j],a=i>0?V[R[i-1].j]:b,dx=(a[2]-b[2])*Math.cos(35*RAD),dy=a[1]-b[1],sp=Math.max(Math.abs(dx),Math.abs(dy)*1.25,.55)*RAD;
  return {lo:(a[2]+b[2])/2,la:(a[1]+b[1])/2-.02,s:Math.max(1750,Math.min(4300,W*.56/sp)),t:54};}
function goCam(to,ms){if(RM||!ms){cam=to;fly=null;return;}var d=Math.hypot(to.lo-cam.lo,to.la-cam.la);fly={a:cam,b:to,t0:performance.now(),ms:ms,dip:Math.min(.55,d*.05)};}
function step(ts){if(!fly)return;var k=Math.min(1,Math.max(0,(ts-fly.t0)/fly.ms)),e=k<.5?4*k*k*k:1-Math.pow(-2*k+2,3)/2,a=fly.a,b=fly.b;
  cam={lo:a.lo+(b.lo-a.lo)*e,la:a.la+(b.la-a.la)*e,t:a.t+(b.t-a.t)*e,s:Math.exp(Math.log(a.s)+(Math.log(b.s)-Math.log(a.s))*e-fly.dip*Math.sin(Math.PI*e))};if(k>=1){cam=b;fly=null;}}
/* ---------- 文字の側 ---------- */
function kg(n){if(!KG)return null;var x=0,s="";for(var i=0;i<n.length;i++){var g=KG.g[n[i]];if(!g)return null;s+='<path transform="translate('+x+',0)" d="'+g[1]+'"/>';x+=g[0]-10;}return '<svg viewBox="0 40 '+x+' 940" aria-hidden="true">'+s+'</svg>';}
function hm(r){return r.d;}
function head(){var r=R[sel];if(!r)return;var v=$("hV"),n=V[r.j][0],k=kg(n);v.textContent="";if(k){var s=el("span");s.innerHTML=k;v.appendChild(s);v.appendChild(el("span","vh",n));}else v.appendChild(el("span",0,n));
  var b=el("b",0,r.r);b.appendChild(el("small",0,"R"));v.appendChild(b);
  $("hN").textContent=han(r.k)+"　"+han(r.day);$("hD").textContent="締切 "+r.d;
  var p=sel>0?R[sel-1]:null,A=$("lA"),B=$("lB");A.textContent=p?V[p.j][0]+" "+p.r+"R":"今日の最初のレース";if(p)A.appendChild(el("b",0,p.d));B.textContent=V[r.j][0]+" "+r.r+"R";B.appendChild(el("b",0,r.d));
  $("pv").disabled=sel<=0;$("nx").disabled=sel>=R.length-1;$("go").href="./racers/#v"+r.j+"r"+r.r+"d"+r.hd;$("go").textContent=V[r.j][0]+r.r+"Rの出走表で全部の数字を見る";}
var lastT="";
function tick(){var r=R[sel];if(!r)return;var ms=r.t-now(),e=$("hT"),x,w=false;if(ms<=0){x="締切済み";w=true;}else{var s=Math.ceil(ms/1e3),h=Math.floor(s/3600),m=Math.floor(s/60)%60;x=(h?h+":"+("0"+m).slice(-2):m)+":"+("0"+s%60).slice(-2);}
  if(x!==lastT){lastT=x;e.textContent=x;e.classList.toggle("m-w",w);e.classList.toggle("m-near",!w&&ms<=3e5);e.setAttribute("aria-label",w?x:"締切まで"+x);}
  var g=sel===cur?prog(sel):ms<=0?1:0;$("lF").style.transform="scaleX("+g+")";$("lP").style.transform="translateX("+g*100+"%)";
  $("hK").textContent=sel===cur?"次の締切":ms<=0?"終わったレース":"このあとの締切";$("now").hidden=cur<0||(sel===cur&&!free);}
/* 水面：選んだ数字の高い順ではなく、数字の差をそのまま前後の位置にする */
var HULL='<svg viewBox="0 0 46 22" aria-hidden="true"><path d="M1 5h27c8 0 14 3 17 6-3 3-9 6-17 6H1z" fill="F" stroke="S"/><path d="M8 8h15c3 0 5 1 7 3-2 2-4 3-7 3H8z" fill="#0c1112" opacity=".55"/><circle cx="15" cy="11" r="3.4" fill="#f1f4ee"/><path d="M0 8h-3v6h3z" fill="#aab7b3"/></svg>';
function water(anim){var L=$("ln"),r=R[sel],bs=r&&boats&&boats[r.j+"_"+r.r],c=COL[metric];
  if(!L.children.length)for(var i=1;i<=6;i++){var li=el("li"),nm=el("div","m-nm"),b=el("b",0,i);b.style.background=WK[i];b.style.color=TX[i];if(i===2)b.style.boxShadow="inset 0 0 0 1px #59647a";nm.appendChild(b);nm.appendChild(el("span"));nm.appendChild(el("small"));li.appendChild(nm);var s=el("div","m-sea"),bt=el("div","m-bt");bt.innerHTML=HULL.replace('"F"','"'+WK[i]+'"').replace('"S"',i===2?'"#8d9a97"':'"none"')+"<i></i>";s.appendChild(bt);li.appendChild(s);li.appendChild(el("div","m-vl"));L.appendChild(li);}
  var xs=[1,2,3,4,5,6].map(function(i){var b=bs&&bs[i];return b?parseFloat(b[c[0]]):NaN;}),ok=xs.filter(function(x){return !isNaN(x);}),lo=Math.min.apply(0,ok),hi=Math.max.apply(0,ok),u=ok.filter(function(x,i){return ok.indexOf(x)===i;}).sort(function(a,b){return c[1]<0?a-b:b-a;});
  L.classList.toggle("m-cold",!anim);
  [].forEach.call(L.children,function(li,i){var b=bs&&bs[i+1],x=xs[i],sea=li.children[1],w=Math.max(0,sea.clientWidth-50),f=isNaN(x)?0:hi>lo?(x-lo)/(hi-lo):.5;if(!isNaN(x)&&c[1]<0&&hi>lo)f=1-f;
    li.children[0].children[1].textContent=b?b["氏名"].split(/[　\s]+/)[0]:"";li.children[0].children[2].textContent=b?b["級別"]:"";
    li.children[2].textContent=isNaN(x)?(bs?"-":""):x.toFixed(c[2]).replace(/^0/,"");li.className=x===u[0]?"m-r1":x===u[1]?"m-r2":"";sea.firstChild.style.visibility=bs&&!isNaN(x)?"":"hidden";sea.firstChild.style.transform="translateX("+(8+f*(w-8)).toFixed(1)+"px)";});
  $("wN").textContent=!r?"":boats===false?"出走表の数字を読めませんでした。下のボタンから開けます。":!boats?"出走表の数字を読み込んでいます。":!bs?"このレースの数字はまだありません。":"右にいる艇ほど、"+c[3].replace("機2連","モーターの2連対率")+(c[1]<0?"が早い。":"が高い。")+"6艇の中の一番下から一番上までの幅に広げた図で、着順の予想ではありません。";}
var full=false;
function list(){var L=$("nL"),s=cur<0?[]:R.slice(cur,full?R.length:cur+8);L.textContent="";var f=document.createDocumentFragment();
  s.forEach(function(r){var i=R.indexOf(r),b=el("button","m-nr");b.type="button";b.dataset.i=i;if(i===sel)b.setAttribute("aria-current","true");b.appendChild(el("b",0,V[r.j][0]));b.appendChild(el("i",0,r.r+"R"));b.appendChild(el("span",0,han(r.k)));var e=el("em",0,r.d),m=Math.ceil((r.t-now())/6e4);if(m<600)e.appendChild(el("small",0,"あと"+(m>=60?Math.floor(m/60)+"時間"+m%60+"分":m+"分")));b.appendChild(e);f.appendChild(b);});
  L.appendChild(f);if(cur<0)L.appendChild(el("p","wt-n","今日の締切はすべて終わりました。"));var n=cur<0?0:R.length-cur-8;$("nM").hidden=full||n<=0;$("nM").textContent="残り"+n+"レースも見る";}
function pick(i,ms){if(i<0||i>=R.length)return;sel=i;head();tick();water(true);[].forEach.call($("nL").querySelectorAll(".m-nr"),function(b){if(+b.dataset.i===sel)b.setAttribute("aria-current","true");else b.removeAttribute("aria-current");});if(ms!==-1){free=false;mov=false;coast=0;goCam(aim(i),ms);}kick();}
/* ---------- 回す ---------- */
var raf=0,vis=true,lastD=0,lastS=0;
function loop(ts){raf=0;if(document.hidden||!vis||!on)return;
  if(ts-lastS>240){lastS=ts;var n=nextI();if(n!==cur){cur=n;if(follow&&n>=0)pick(n,free?-1:1500);list();}tick();}
  step(ts);glide(ts);if(fly||mov||rise<1||ts-lastD>33){lastD=ts;if(rise<1)rise=Math.min(1,rise+.03);drawLand();drawLive(ts);}
  raf=requestAnimationFrame(loop);}
function kick(){if(on&&!raf)raf=requestAnimationFrame(loop);}
function size(){W=box.clientWidth;H=box.clientHeight;if(!W||!H)return;DP=Math.min(2,window.devicePixelRatio||1);[cL,cV].forEach(function(c){c.width=W*DP;c.height=H*DP;});landKey="";if(R.length&&sel>=0&&!fly&&!free)cam=aim(sel);water(false);kick();}
new ResizeObserver(size).observe(box);
if("IntersectionObserver" in window)new IntersectionObserver(function(e){vis=e[0].isIntersecting;if(vis)kick();}).observe(box);
document.addEventListener("visibilitychange",kick);
/* 画面の外では地図を止めるので、時計だけ1秒ごとに動かす */
setInterval(function(){if(on&&!raf&&!document.hidden&&R.length){var n=nextI();if(n!==cur){cur=n;if(follow&&n>=0)pick(n,free?-1:0);list();}tick();}},1000);
setInterval(function(){if(on&&!document.hidden&&R.length)list2();},30000);
function list2(){var a=document.activeElement;if(a&&a.closest&&a.closest("#m-nL"))return;list();}
/* ---------- 操作 ---------- */
$("pv").onclick=function(){follow=false;pick(sel-1,800);};$("nx").onclick=function(){follow=false;pick(sel+1,800);};
$("now").onclick=function(){follow=true;pick(cur,1000);$("nx").focus({preventScroll:true});};
$("nL").onclick=function(e){var b=e.target.closest(".m-nr");if(!b)return;follow=false;pick(+b.dataset.i,900);scrollTo({top:0,behavior:RM?"auto":"smooth"});};
$("nM").onclick=function(){full=true;list();};
COL.forEach(function(c,i){var b=el("button",0,c[3]);b.type="button";b.setAttribute("aria-pressed",String(i===0));b.onclick=function(){metric=i;[].forEach.call($("ch").children,function(x,k){x.setAttribute("aria-pressed",String(k===i));});water(true);};$("ch").appendChild(b);});
/* 地図：触れている間はどの向きでも地図だけが動き、ページは動かない（2027-01-02 けん）。横向きの低い画面だけは、縦でページが動く。2本指で大きさを変える。離すと少し流れて止まる */
var low=matchMedia("(max-height:500px)"),pt={},np=0,mv=null,pin=0,coast=0;
function clampCam(){/* 24場の並び（大村から桐生）から離れすぎない。何もない海に迷い込ませない */cam.lo=Math.max(129.4,Math.min(140.4,cam.lo));var m=33+(cam.lo-129.4)*.28;cam.la=Math.max(m-1.6,Math.min(m+2.2,cam.la));cam.s=Math.max(1300,Math.min(12000,cam.s));}
function pan(dx,dy){cam={lo:cam.lo-dx/(cam.s*Math.cos(cam.la*RAD))/RAD,la:cam.la+dy/(cam.s*Math.cos(cam.t*RAD))/RAD*.8,s:cam.s,t:cam.t};clampCam();}
function gap(){var k=Object.keys(pt);return Math.hypot(pt[k[0]].x-pt[k[1]].x,pt[k[0]].y-pt[k[1]].y);}
function grab(){fly=null;coast=0;mov=true;if(!free){free=true;tick();}}
box.addEventListener("pointerdown",function(e){if(e.target.closest("button"))return;coast=0;pt[e.pointerId]={x:e.clientX,y:e.clientY};np=Object.keys(pt).length;if(np===1)mv={x0:e.clientX,y0:e.clientY,t:performance.now(),vx:0,vy:0,drag:false};else if(np===2&&R.length){pin=gap();mv=null;grab();}});
box.addEventListener("pointermove",function(e){var q=pt[e.pointerId];if(!q||!R.length)return;var dx=e.clientX-q.x,dy=e.clientY-q.y;
  if(np===2){q.x=e.clientX;q.y=e.clientY;var g=gap();if(pin>0&&g>0){cam={lo:cam.lo,la:cam.la,s:cam.s*g/pin,t:cam.t};pin=g;pan(dx/2,dy/2);}kick();return;}
  if(!mv)return;if(!mv.drag){var ax=Math.abs(e.clientX-mv.x0),ay=Math.abs(e.clientY-mv.y0);if(Math.max(ax,ay)<7||(low.matches&&e.pointerType!=="mouse"&&ay>ax))return;mv.drag=true;grab();try{box.setPointerCapture(e.pointerId);}catch(x){}}
  var t=performance.now(),dt=Math.max(1,t-mv.t);mv.vx=mv.vx*.6+dx/dt*.4;mv.vy=mv.vy*.6+dy/dt*.4;mv.t=t;q.x=e.clientX;q.y=e.clientY;pan(dx,dy);kick();});
function up(e,cancel){var q=pt[e.pointerId];if(!q)return;delete pt[e.pointerId];np=Object.keys(pt).length;if(np)return;pin=0;var m=mv;mv=null;
  if(!m||m.drag){if(m&&!cancel&&!RM&&performance.now()-m.t<80&&Math.hypot(m.vx,m.vy)>.05)coast={vx:m.vx,vy:m.vy,t:performance.now()};else mov=false;kick();return;}
  if(cancel||!R.length)return;var b0=box.getBoundingClientRect(),x=e.clientX-b0.left,y=e.clientY-b0.top,b=null,bd=34;
  hit.forEach(function(h){var d=Math.hypot(h[1]-x,y>h[2]?y-h[2]:y<h[3]?h[3]-y:0);if(d<bd){bd=d;b=h[0];}});if(!b)return;var s=soon(b),i=s?R.indexOf(s):-1;if(i<0)for(var k=R.length-1;k>=0;k--)if(R[k].j===b){i=k;break;}follow=i===cur;pick(i,900);}
box.addEventListener("pointerup",function(e){up(e,false);});box.addEventListener("pointercancel",function(e){up(e,true);});
function glide(ts){if(!coast)return;var dt=Math.min(40,Math.max(0,ts-coast.t));coast.t=ts;pan(coast.vx*dt,coast.vy*dt);var f=Math.pow(.994,dt);coast.vx*=f;coast.vy*=f;if(Math.hypot(coast.vx,coast.vy)<.02){coast=0;mov=false;}}
box.addEventListener("touchmove",function(e){if(e.cancelable&&!low.matches)e.preventDefault();},{passive:false});
/* 水面：横に払うと前後のレースへ。6艇が指について動く。斜めに始まった指は横とみなし、はっきり縦のときだけページを動かす */
var wl=$("ln"),ws=null;
function wx(x,ms){wl.style.transition=ms?"transform "+ms+"ms cubic-bezier(.23,1,.32,1)":"none";wl.style.transform=x?"translateX("+x+"px)":"";}
wl.addEventListener("pointerdown",function(e){ws={x:e.clientX,t:performance.now(),on:false,dx:0};});
wl.addEventListener("pointermove",function(e){if(!ws||!R.length)return;var dx=e.clientX-ws.x;if(!ws.on){if(Math.abs(dx)<8)return;ws.on=true;try{wl.setPointerCapture(e.pointerId);}catch(x){}}ws.dx=dx;var end=(dx>0&&sel<=0)||(dx<0&&sel>=R.length-1);wx(end?dx*.25:dx,0);});
function wup(cancel){var w=ws;ws=null;if(!w||!w.on)return;var d=w.dx<0?1:-1,n=sel+d,v=Math.abs(w.dx)/(performance.now()-w.t),L=wl.clientWidth;
  if(cancel||n<0||n>=R.length||(Math.abs(w.dx)<L*.28&&v<.45)){wx(0,RM?0:240);return;}
  follow=n===cur;if(RM){pick(n,0);wx(0,0);return;}wx(-d*L,160);setTimeout(function(){pick(n,800);wx(d*L,0);void wl.offsetWidth;wx(0,280);},160);}
var tx=0,ty=0,lk=0;
wl.addEventListener("touchstart",function(e){tx=e.touches[0].clientX;ty=e.touches[0].clientY;lk=0;},{passive:true});
wl.addEventListener("touchmove",function(e){if(!lk){var ax=Math.abs(e.touches[0].clientX-tx),ay=Math.abs(e.touches[0].clientY-ty);if(ax+ay<3)return;lk=ax*1.7>=ay?1:2;}if(lk===1&&e.cancelable)e.preventDefault();},{passive:false});
wl.addEventListener("pointerup",function(){wup(false);});wl.addEventListener("pointercancel",function(){wup(true);});
/* ---------- 読み込み（地図を開いたときに1回だけ） ---------- */
var on=false,loaded=false;
function start(){if(loaded)return;loaded=true;
function j(u){return fetch(u,{cache:"no-cache"}).then(function(r){if(!r.ok)throw 0;return r.json();});}
function fail(x){var e=$("mpE");e.hidden=false;e.textContent=x;}
Promise.all([j("./data/todayTop.json"),j("./data/chushiToday.json").catch(function(){return null;})]).then(function(a){var d=a[0],hd=String(d["開催日"]),c=a[1]&&String(a[1]["開催日"])===hd&&a[1]["中止"]||{};
  if(hd!==ymd()){fail("今日の開催はまだ入っていません。出走表で確認できます。");$("hK").textContent="今日の開催";$("ch").hidden=true;$("ln").hidden=true;return;}
  var y=+hd.slice(0,4),m=+hd.slice(4,6)-1,dd=+hd.slice(6);
  R=(d["レース"]||[]).map(function(x){var q=/^(\d{1,2}):(\d\d)/.exec(x["締切時刻"]||"");return q&&V[x["場コード"]]?{j:x["場コード"],r:parseInt(x["レース"],10),d:x["締切時刻"],t:Date.UTC(y,m,dd,+q[1]-9,+q[2]),k:x["企画名"]||"",day:x["日目"]||"",hd:hd}:null;}).filter(function(x){return x&&!(c[x.j]&&x.r>=(+c[x.j]["から"]||1));}).sort(function(a,b){return a.t-b.t||a.j.localeCompare(b.j);});
  if(!R.length){fail("今日の開催はありません。");return;}
  R.forEach(function(r){T[r.j]=1;});cur=nextI();sel=cur<0?R.length-1:cur;$("lg2").hidden=cur<0;head();tick();list();water(false);
  var first=false;try{first=localStorage.getItem("dz_topT")!==hd;localStorage.setItem("dz_topT",hd);}catch(e){}
  cam=aim(sel);if(first&&!RM){cam={lo:131,la:27,s:760,t:10};rise=0;goCam(aim(sel),2600);}kick();
  return fetch("./racers/index.html",{cache:"no-cache"}).then(function(r){if(!r.ok)throw 0;return r.text();}).then(function(x){var i=x.indexOf("var RAW = ");if(i<0)throw 0;var raw=JSON.parse(x.slice(i+10,x.indexOf("\n",i)).replace(/;\s*$/,"")),C=raw.columns,o={};
    raw.data.forEach(function(a){var b={};C.forEach(function(k,n){b[k]=a[n];});if(String(b["開催日"])!==hd)return;var k=b["場コード"]+"_"+parseInt(b["レース"],10);(o[k]=o[k]||{})[parseInt(b["枠"],10)]=b;});boats=o;water(false);setTimeout(function(){water(true);},50);}).catch(function(){boats=false;water(false);});
}).catch(function(){fail("今日の開催を読めませんでした。出走表で確認できます。");});
j("./next/chizuT.json").then(function(g){geo={dots:prep(g.dots,100),far:prep(g.far,100),coast:g.coast.map(function(a){var x=0,y=0,o=[];for(var i=0;i<a.length;i+=2){x+=a[i];y+=a[i+1];o.push(x,y);}return prep(o,200);})};landKey="";kick();}).catch(function(){});
j("./assets/kgVenue.json").then(function(k){KG=k;if(R.length)head();}).catch(function(){});
}
/* ---------- 地図／一覧の切り替え。選んだ方をこの端末に覚える（控えの対象になる dz_ で始める） ---------- */
/* 色の見比べ（実験場だけ） */
var cb=document.getElementById("tcB");function color(v,save){document.documentElement.setAttribute("data-c",v);[].forEach.call(cb.children,function(b){b.setAttribute("aria-pressed",String(b.dataset.v===v));});if(save)try{localStorage.setItem("dz_topT_c",v);}catch(e){}colors();kick();}
cb.onclick=function(e){var b=e.target.closest("button");if(b)color(b.dataset.v,true);};color(document.documentElement.getAttribute("data-c"),false);
var root=document.documentElement,bM=document.getElementById("tvM"),bL=document.getElementById("tvL");
function view(v,save){on=v==="map";root.setAttribute("data-tv",v);bM.setAttribute("aria-pressed",String(on));bL.setAttribute("aria-pressed",String(!on));
  var hj=document.querySelector("#hajime span");if(hj)hj.textContent=on?"はじめての方へ：地図の場を押すと、そのレースの6艇が並びます":"はじめての方へ：場をタップすると、その場の12レースが下から開きます";
  if(save)try{localStorage.setItem("dz_topView",v);}catch(e){}
  if(on){start();size();if(R.length){cur=nextI();if(follow&&cur>=0){sel=cur;head();cam=aim(sel);fly=null;free=false;}tick();list();water(false);}kick();}else window.dispatchEvent(new Event("resize"));}
bM.onclick=function(){if(!on)view("map",true);};bL.onclick=function(){if(on)view("list",true);};
view(root.getAttribute("data-tv")==="list"?"list":"map",false);
})();
