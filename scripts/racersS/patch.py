# ひな形の本体の台本に当てる差し替え。各差し替えはちょうど1回当たることを確かめる。
def P(main,old,new,label):
    n=main.count(old)
    assert n==1,(label,n)
    return main.replace(old,new)

VENUE_OLD_HEAD='''      return '<div class="venue-card'+gb.cls+'" data-k="'+esc(v.key)+'">'
        +'<div class="venue-name">'+(isPin(v.jcd)?'<span class="pin-mk">📍</span>':'')+esc(v.name)+'</div>'
        +'<div class="venue-meta">'+gb.html+esc(v.setsu)+fix+'<br>'+rs.length+'R'+(span?'｜'+span:'')+chTag+'</div>'
        +'<div class="venue-day">'+esc(v.day)+'</div></div>';'''
VENUE_NEW='''      /* DZ-1：場の行。次のレース（締切まで15分以内は細い灰の線・5分以内は太い橙の線）と、進み具合のコマ */
      var nx=null, nxm=null, done=0;
      live.forEach(function(r){ var m=minsToClose(v.hd,v.races[r].deadline); if(m!==null&&m<0) done++; else if(nx===null){ nx=r; nxm=m; } });
      var tcls=(nxm!==null&&nxm>=0&&nxm<=5)?" t5":(nxm!==null&&nxm>=0&&nxm<=15)?" t15":"";
      var segs=rs.map(function(r){ var c=isChushi(v,r)?"c":(r===nx?"n":(live.indexOf(r)>=0&&minsToClose(v.hd,v.races[r].deadline)<0?"d":"")); return '<i'+(c?' class="'+c+'"':'')+'></i>'; }).join("");
      var nxTxt=nx!==null?'<b>'+nx+'<small>R</small></b><span>'+esc(v.races[nx].deadline||"")+'</span>':(live.length?'<b class="fin">終了</b>':'<b class="fin">中止</b>');
      var nxLbl=nx!==null?('次は'+nx+'R、締切'+(v.races[nx].deadline||"")+(nxm!==null&&nxm>=0&&nxm<9999?'（あと'+nxm+'分）':'')):(live.length?'全レース締切済み':'中止');
      return '<button type="button" class="venue-card vr'+gb.cls+tcls+'" data-k="'+esc(v.key)+'" aria-label="'+esc(v.name+' '+v.day+'。'+nxLbl)+'">'
        +'<span class="vr-a"><span class="venue-name">'+(isPin(v.jcd)?'<span class="pin-mk" aria-hidden="true">📍</span>':'')+esc(v.name)+'</span><span class="venue-day">'+esc(v.day)+'</span>'+gb.html+fix+chTag+'</span>'
        +'<span class="vr-s">'+esc(v.setsu)+'</span>'
        +'<span class="vr-nx" aria-hidden="true">'+nxTxt+'</span>'
        +'<span class="vr-pg" aria-hidden="true">'+segs+'</span>'
        +'<span class="vr-r" aria-hidden="true">'+rs.length+'R'+(span?'　'+span:'')+'</span>'
        +'</button>';'''

GRID_OLD_A='''    if(isChushi(v,r)) return '<div class="rbtn closed chushi" data-r="'+r+'"><div class="rno">'+r+'R</div><div class="dl">中止</div></div>';'''
GRID_NEW_A='''    if(isChushi(v,r)) return '<button type="button" class="rbtn closed chushi" data-r="'+r+'" aria-label="'+r+'R 中止"><span class="rno">'+r+'<small>R</small></span><span class="dl">中止</span></button>';'''
GRID_OLD_B='''    var dot=ar?'<span class="dot dot-'+esc(ar.level)+'"></span>':'';'''
GRID_NEW_B='''    var dot=ar?'<span class="dot dot-'+esc(ar.level)+'" aria-hidden="true">'+esc(ar.level)+'</span>':'';
    var mm=minsToClose(v.hd,rc.deadline), tc=(mm!==null&&mm>=0&&mm<=5)?" t5":(mm!==null&&mm>=0&&mm<=15)?" t15":"";
    if(!cl&&!anyNext){ anyNext=true; tc+=" nx"; }'''
GRID_OLD_C='''    var dfBadge=dfN>=1?'<div class="chip chip-down-'+(dfN>=2?2:1)+' rbtn-down">下振れ要因 <b>'+dfN+'</b></div>':'';'''
GRID_NEW_C='''    var dfBadge=dfN>=1?'<span class="rbtn-down">下振れ <b>'+dfN+'</b></span>':'';'''
GRID_OLD_D='''    return '<div class="rbtn'+cl+'" data-r="'+r+'">'+dot+(omIn?'<span class="rbtn-om" role="img" aria-label="推しモーターが出る">'+DZOM.icon()+'</span>':'')+'<div class="rno">'+r+'R</div><div class="dl">'+esc(rc.deadline||"")+'</div>'+(cl?'<div class="rdone">済み</div>':'')+dfBadge+'</div>';'''
GRID_NEW_D='''    var lb=r+'R 締切'+(rc.deadline||"")+(cl?' 締切済み':(mm!==null&&mm>=0&&mm<9999?' あと'+mm+'分':''))+(ar?' 荒れ指数'+ar.level:'')+(dfN?' 下振れ要因'+dfN+'つ':'')+(omIn?' 推しモーターが出る':'');
    return '<button type="button" class="rbtn'+cl+tc+'" data-r="'+r+'" aria-label="'+esc(lb)+'">'+dot+(omIn?'<span class="rbtn-om" aria-hidden="true">'+DZOM.icon()+'</span>':'')+'<span class="rno" aria-hidden="true">'+r+'<small>R</small></span><span class="dl" aria-hidden="true">'+(cl?'済み':esc(rc.deadline||""))+'</span>'+dfBadge+'</button>';'''
GRID_OLD_E='''  var anyDot=false;
  var grid=rs.map(function(r){'''
GRID_NEW_E='''  var anyDot=false, anyNext=false;
  var grid=rs.map(function(r){'''
LEGEND_OLD='''    ?'<div class="legend-note">右上のドット＝荒れ指数（<span class="lv-高">高</span>/<span class="lv-中">中</span>/<span class="lv-低">低</span>）</div>\''''
LEGEND_NEW='''    ?'<div class="legend-note">右上の字＝荒れ指数（高・中・低）。下の線：細い灰＝締切15分以内、太い橙＝5分以内</div>\''''
KYU_OLD='''+'<span class="klass k-'+esc(kl)+'">'+esc(kl)+'</span>\''''
KYU_NEW='''+'<span class="kyu kyu-'+esc(kl)+'" aria-label="級別 '+esc(kl)+'">'+esc(kl)+'</span>\''''

def apply(main):
    main=P(main,VENUE_OLD_HEAD,VENUE_NEW,'venue')
    main=P(main,GRID_OLD_A,GRID_NEW_A,'gridA')
    main=P(main,GRID_OLD_B,GRID_NEW_B,'gridB')
    main=P(main,GRID_OLD_C,GRID_NEW_C,'gridC')
    main=P(main,GRID_OLD_D,GRID_NEW_D,'gridD')
    main=P(main,GRID_OLD_E,GRID_NEW_E,'gridE')
    main=P(main,LEGEND_OLD,LEGEND_NEW,'legend')
    main=P(main,KYU_OLD,KYU_NEW,'kyu')
    return main

EMOJI=['🔖 ','✅ ','🏁 ','🔮 ','📖 ','📝 ','⭐ ']
def strip_emoji(main):
    for e in EMOJI: main=main.replace(e,'')
    return main
