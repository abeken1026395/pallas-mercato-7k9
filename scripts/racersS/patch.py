# ひな形の本体の台本に当てる差し替え。各差し替えはちょうど1回当たることを確かめる。
CMP_OLD="""    var nm=g(row,"氏名").replace(/　+/g,"").slice(0,4);
    return '<tr><td>'+laneChip(lane)+'<span class="ns-nm">'+esc(nm)+'</span></td><td>'+esc(g(row,"級別"))+'</td>'"""
CMP_NEW="""    var nm=g(row,"氏名").replace(/　+/g,"");
    return '<tr><td>'+laneChip(lane)+'<span class="ns-nm">'+esc(nm)+'</span></td><td><span class="kyu kyu-'+esc(g(row,"級別"))+'">'+esc(g(row,"級別"))+'</span></td>'"""
def P(main,old,new,label):
    n=main.count(old)
    assert n==1,(label,n)
    return main.replace(old,new)

VENUE_OLD_HEAD='''      return '<div class="venue-card'+gb.cls+'" data-k="'+esc(v.key)+'">'
        +'<div class="venue-name">'+(isPin(v.jcd)?'<span class="pin-mk">📍</span>':'')+esc(v.name)+'</div>'
        +'<div class="venue-meta">'+gb.html+esc(v.setsu)+fix+'<br>'+rs.length+'R'+(span?'｜'+span:'')+chTag+'</div>'
        +'<div class="venue-day">'+esc(v.day)+'</div></div>';'''
VENUE_NEW='''      /* DZ-1：場の行。次のレース（締切まで15分以内は細い灰の線・5分以内は太い黄緑の線）と、進み具合のコマ */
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
LEGEND_NEW='''    ?'<div class="legend-note">右上の字＝荒れ指数（高・中・低）。上の線：細い灰＝締切15分以内、太い黄緑＝5分以内</div>\''''
KYU_OLD='''+'<span class="klass k-'+esc(kl)+'">'+esc(kl)+'</span>\''''
KYU_NEW='''+'<span class="kyu kyu-'+esc(kl)+'" aria-label="級別 '+esc(kl)+'">'+esc(kl)+'</span>\''''

MORE=[
 (CMP_OLD,CMP_NEW,'cmp'),
 ('''var KMR_COLS = {"逃げ":"#3987e5","差し":"#199e70","まくり":"#d6d6d6","まくり差し":"#dcbd78","その他":"#5c6773"};''','''var KMR_COLS = {"逃げ":"#f4f6fa","差し":"#b4bfcf","まくり":"#7f8ca3","まくり差し":"#4a5878","その他":"#2a3448"}; /* DZ-1：決まりの明るさの段（色だけに頼らない） */''','kmr'),
 ('''midoParts.push('下振れ要因'+((hl.df.count)||0)+'つ');''','''midoParts.push((hl.df.count)?'下振れ要因'+hl.df.count+'つ':'下振れ要因なし');''','df0'),
 ('''  crumb.innerHTML="場を選択";''','''  crumb.innerHTML="";''','crumb'),
 ('''札：<span class="sw sw-j">点線</span>数字から出した判定<span class="sw sw-l">丸</span>地元<span class="sw sw-f">太線</span>F持ち</div>''','''札：<span class="nw"><span class="sw sw-j">点線</span>数字から出した判定</span><span class="nw"><span class="sw sw-l">丸</span>地元</span><span class="nw"><span class="sw sw-f">太線</span>F持ち</span></div>''','legend2'),
]
MOTOR=[
 ('''var cols=[["平均ST","平均ST",-1,2],["全国勝率","全国勝率",1,2],["当地勝率","当地勝率",1,2],["モーター2連率","モーター",1,1]];''',
  '''var cols=[["平均ST","平均ST",-1,2],["全国勝率","全国勝率",1,2],["当地勝率","当地勝率",1,2],["モーター2連率","機2連",1,1],["モーター3連率","機3連",1,1]]; /* 12/13 けん：モーターの2連・3連対率を両方 */''','cmpMotor'),
 ('''モーターは2連率%。''','''機2連・機3連はモーターの2連対率・3連対率（%）。''','cmpNote'),
]
def apply(main):
    for o,n,l in MOTOR: main=P(main,o,n,l)
    for o,n,l in MORE: main=P(main,o,n,l)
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
