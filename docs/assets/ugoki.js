/* 動き 第2版（実験場・2026-10-23）。第1版 ugoki.js に、開閉・タブ・★・保存・リンク・一覧・バーの細かい動きを足したもの。説明は ugoki2.css の頭。 */
/* 動きの試作（実験場・2026-10-23）。説明は ugoki.css の頭。
   振動：タップしたときだけ震える。スライドやスクロールでは震えない・画面送りも止めない。
   Android は navigator.vibrate(12)。iPhone は下の「iPhone の振動」の仕組み（設定で触覚を切っている人には出ない）。 */
(function(){
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  // 押せる部品：トップと結果の部品に加え、どのページでも使えるようにリンク・ボタン・開閉・タブ全般
  var PRESS = ".quick a,.mc,.ni,.cta,.more,.exh,.kn,.guide,.big[role=button],details.race>summary,details.venue>summary,.tab,.dsw-btn,button,a[href],summary,[role=button],[role=tab],[onclick]";

  // iPhone の振動（2026-10-23 確定版）。
  // Safari には振動の命令が無いので、switch 付きのチェックボックスが切り替わるときの iOS の触覚を借りる。
  // iOS 26.5 から、プログラムで押した切り替えでは震えない。本物の指のタップが要る。
  // ただしスイッチを指の下に置くと、WebKit がそのタッチを処理済みにして画面のスクロールを止めてしまう（けん「スライドできない」）。
  // そこで ios-haptics（2026-09-22 の修正）と同じ形にする：
  //   押せる部品の上に透明な <label> を重ね、その中のスイッチは 1px・visibility:hidden で指の下に置かない。
  //   タップ → label が本物のクリックをスイッチへ渡す → スイッチが切り替わって震える。
  //   スライド → 指はスイッチに触れないので、そのまま画面が送れる。
  // label の中のクリックは下の部品に el.click() で渡す（リンク・開閉・ボタンは本来の動きになる）。
  // 押せる部品が入れ子のときは、内側にだけ重ねる（外側の label が内側を覆わないように）。
  var IOS_OVERLAY = typeof navigator.vibrate !== "function" && "switch" in HTMLInputElement.prototype;
  function cover(el){
    if (el.__ugSw || !el.isConnected) return;
    if (el.closest("label,select,textarea,[contenteditable]") || el.querySelector("input,select,textarea")) return; // 入力欄を含む部品には重ねない
    if (el.querySelector(PRESS)) return; // 内側に押せる部品があれば、内側に任せる
    el.__ugSw = 1;
    // 先に外側へ重ねていたら外す（後から中身が読み込まれたとき）
    for (var a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      if (a.__ugLab) { a.__ugLab.remove(); a.__ugLab = null; }
    }
    if (getComputedStyle(el).position === "static") el.style.position = "relative";
    var lab = document.createElement("label");
    lab.className = "ugSwCover"; lab.setAttribute("aria-hidden", "true");
    var sw = document.createElement("input");
    sw.type = "checkbox"; sw.setAttribute("switch", ""); sw.tabIndex = -1;
    // label からスイッチへ渡る2回目のクリックは、下の部品に届けない
    sw.addEventListener("click", function(ev){ ev.stopPropagation(); });
    lab.addEventListener("click", function(ev){
      if (ev.target !== lab) return;
      ev.stopPropagation(); // label のクリックそのものは止め、下の部品を押し直す（preventDefault はしない：スイッチが切り替わらず震えなくなる）
      el.click();
    });
    lab.appendChild(sw); el.appendChild(lab); el.__ugLab = lab;
  }
  // 重ねる作業は、画面の近く（上下 800px）に来た部品にだけ行う。数千の部品へ一度に重ねると、読み込みとタブの切り替えが重い（けん「動きが遅い」）。
  // 指で押せるのは画面に見えている部品だけなので、押す前には必ず重なっている。閉じた開閉の中身は見えないので、開いて画面に来たときに重なる
  var coverIO = IOS_OVERLAY && "IntersectionObserver" in window ? new IntersectionObserver(function(es){
    es.forEach(function(en){ if (en.isIntersecting) { coverIO.unobserve(en.target); cover(en.target); } });
  }, { rootMargin: "800px 0px" }) : null;
  function coverAll(root){
    if (!IOS_OVERLAY || !root.querySelectorAll) return;
    var els = root.querySelectorAll(PRESS);
    if (root.matches && root.matches(PRESS) && !root.__ugSw) { if (coverIO) coverIO.observe(root); else cover(root); }
    for (var i = 0; i < els.length; i++) { var e = els[i]; if (e.__ugSw || e.__ugObs) continue; if (coverIO) { e.__ugObs = 1; coverIO.observe(e); } else cover(e); }
  }
  if (IOS_OVERLAY) {
    var startCover = function(){
      coverAll(document.body);
      new MutationObserver(function(ms){ ms.forEach(function(m){ m.addedNodes.forEach(function(n){ if (n.nodeType === 1 && !n.classList.contains("ugSwCover")) coverAll(n); }); }); })
        .observe(document.body, { childList: true, subtree: true });
    };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", startCover); else startCover();
  }
  // Android の振動（クリック＝指を離したタップのときだけ呼ばれる）。iPhone は label の仕組みで震えるので何もしない
  function haptic(){
    try { if (typeof navigator.vibrate === "function") navigator.vibrate(12); } catch (e) {}
  }

  // ② 手ごたえ：押している間だけ沈む
  document.addEventListener("pointerdown", function(e){
    var el = e.target.closest && e.target.closest(PRESS); if (!el) return;
    el.classList.add("ugP", "ugDown");
    var up = function(){ el.classList.remove("ugDown"); ["pointerup", "pointercancel", "pointerleave"].forEach(function(k){ el.removeEventListener(k, up); }); };
    ["pointerup", "pointercancel", "pointerleave"].forEach(function(k){ el.addEventListener(k, up); });
  }, { passive: true });

  // ② の振動＋③ ページ送り
  document.addEventListener("click", function(e){
    if (e.target.closest && e.target.closest(".ugSwCover")) return; // label のクリックは label 側で処理済み
    var el = e.target.closest && e.target.closest(PRESS);
    if (el) haptic();
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a || reduce || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (a.target && a.target !== "_self") return;
    if (a.hasAttribute("data-ug-hero")) return; // 第3版⑱ 共有要素の拡大で移るリンクは、ページ送りを重ねない
    var url; try { url = new URL(a.href, location.href); } catch (x) { return; }
    if (url.origin !== location.origin) return;
    if (url.pathname === location.pathname && url.search === location.search) return; // 同じページ内
    e.preventDefault();
    try { sessionStorage.setItem("ugEnter", "1"); } catch (x) {}
    document.documentElement.classList.add("ugLeave");
    setTimeout(function(){ location.href = url.href; }, 170);
  });
  // 戻るで帰ってきたときに消えたままにしない
  window.addEventListener("pageshow", function(){ document.documentElement.classList.remove("ugLeave"); });
  // 試作どうしの移動で来たときだけ、右から入る
  try {
    if (sessionStorage.getItem("ugEnter") === "1") {
      sessionStorage.removeItem("ugEnter");
      document.documentElement.classList.add("ugEnter");
      setTimeout(function(){ document.documentElement.classList.remove("ugEnter"); }, 400);
    }
  } catch (x) {}

  // ④ パタパタ：場内の表示板のように、数字の札の上半分が手前に倒れ、新しい下半分が起き上がる。
  // 何度かめくれてから左の桁から順に止まる。画面の外の数字は、画面に入ったときに1回だけ
  var T = 75; // 半分の札が倒れる時間（ミリ秒）。1回のめくりは 2T
  function half(cls, ch){ var h = document.createElement("span"); h.className = "ugH " + cls; var i = document.createElement("i"); i.textContent = ch; h.appendChild(i); return h; }
  function turn(cell, from, to){
    var st = cell.querySelector(".ugS"); st.textContent = to;
    var ob = half("ugBot", from), ot = half("ugTop ugFall", from), nb = half("ugBot ugRise", to);
    cell.appendChild(ob); cell.appendChild(ot); cell.appendChild(nb);
    setTimeout(function(){ ob.remove(); ot.remove(); nb.remove(); }, T * 2 + 20);
  }
  // 元の文字には手を触れず（React などで作られた数字も壊さない）、同じ書体の札を真上に重ねてめくり、止まったら外す
  function flap(el){
    if (!el || el.__ugFl || reduce || !el.isConnected) return;
    var txt = el.textContent.trim();
    if (!/\d/.test(txt)) return;
    var rg = document.createRange(); rg.selectNodeContents(el);
    var rr = rg.getBoundingClientRect(); if (!rr.width || !rr.height) return;
    el.__ugFl = 1;
    var cs = getComputedStyle(el);
    var bgc = "transparent", p = el;
    while (p && p !== document.documentElement) { var b = getComputedStyle(p).backgroundColor; if (b && b !== "transparent" && !/rgba\([^)]*,\s*0\)$/.test(b)) { bgc = b; break; } p = p.parentElement; }
    if (bgc === "transparent") bgc = getComputedStyle(document.body).backgroundColor;
    // 札は z-index:3。上に張り付く見出し（z-index:5）や共通の枠（58〜60）より下にして、めくりの最中でも見出しや下のタブの上に数字がはみ出さないようにする（2026-11-08）
    var ov = document.createElement("span"), finals = [];
    ov.className = "ugBoard"; ov.setAttribute("aria-hidden", "true");
    ov.style.cssText = "position:absolute;z-index:3;pointer-events:none;margin:0;padding:0;white-space:nowrap;display:block";
    ["fontFamily", "fontSize", "fontWeight", "fontStyle", "letterSpacing", "fontVariantNumeric", "fontFeatureSettings"].forEach(function(k){ ov.style[k] = cs[k]; });
    ov.style.color = cs.webkitTextFillColor && cs.webkitTextFillColor !== cs.color && !/rgba\([^)]*,\s*0\)$/.test(cs.webkitTextFillColor) ? cs.webkitTextFillColor : cs.color;
    ov.style.left = (rr.left + window.scrollX) + "px"; ov.style.top = (rr.top + window.scrollY) + "px";
    ov.style.height = rr.height + "px"; ov.style.lineHeight = rr.height + "px";
    ov.style.setProperty("--ugBg", bgc);
    ov.innerHTML = Array.prototype.map.call(txt, function(c){
      if (/\d/.test(c)) { finals.push(c); return '<span class="ugC"><span class="ugS">' + c + "</span></span>"; }
      return c.replace(/[&<>]/g, function(x){ return { "&": "&amp;", "<": "&lt;", ">": "&gt;" }[x]; });
    }).join("");
    document.body.appendChild(ov);
    var prevC = el.style.getPropertyValue("color"), prevCP = el.style.getPropertyPriority("color");
    var prevF = el.style.getPropertyValue("-webkit-text-fill-color"), prevFP = el.style.getPropertyPriority("-webkit-text-fill-color");
    el.style.setProperty("color", "transparent", "important"); el.style.setProperty("-webkit-text-fill-color", "transparent", "important");
    var cells = ov.querySelectorAll(".ugC"), cur = finals.slice(), n = 0, START = 4;
    for (var k = 0; k < cells.length; k++) cells[k].style.width = cells[k].getBoundingClientRect().width + "px";
    function done(){
      ov.remove();
      if (prevC) el.style.setProperty("color", prevC, prevCP); else el.style.removeProperty("color");
      if (prevF) el.style.setProperty("-webkit-text-fill-color", prevF, prevFP); else el.style.removeProperty("-webkit-text-fill-color");
      el.__ugFl = 0;
    }
    var timer = setInterval(function(){
      if (!el.isConnected) { clearInterval(timer); done(); return; }
      n++;
      for (var i = 0; i < cells.length; i++) {
        if (cells[i].__done) continue;
        var to = n >= START + i * 2 ? finals[i] : String((+cur[i] + 1 + Math.floor(Math.random() * 8)) % 10);
        if (n >= START + i * 2) cells[i].__done = 1;
        turn(cells[i], cur[i], to); cur[i] = to;
      }
      if (n >= START + (cells.length - 1) * 2 + 1) { clearInterval(timer); setTimeout(done, T * 2 + 60); }
    }, T * 2 + 10);
  }
  var io = ("IntersectionObserver" in window) ? new IntersectionObserver(function(es){
    es.forEach(function(en){ if (en.isIntersecting) { io.unobserve(en.target); flap(en.target); } });
  }, { threshold: 0.6 }) : null;
  // ④ をどのページでも：タップで開いた・切り替わったときに新しく見えた数字だけがパタパタする（2026-10-23 けん「他ページにも動きを」）。
  // 結果ページは場のタブを開いた時点で、並んだレースの払戻がめくれる（けん「場タブ開いた時点の数字から」）。
  // ページを開いただけ・スクロールしただけでは動かさない。読み込み後に遅れて出た数字も動かさない。
  var NUM = /^[¥￥]?\d[\d,]*(?:\.\d+)?\s*(?:%|％|円|倍|回|位|本|件|走|勝|機|人|R)?$/;
  var MAXF = 30, seen = new WeakSet();
  // 数字の葉は、画面の近くの枝だけを数える（遠い枝は丸ごと飛ばす）。タップのたびに全要素を走査しない（けん「動きが遅い」）
  var LSKIP = "a,button,select,option,textarea,script,style,.kataTitle,.kataNote,.ugBoard,svg";
  var LTAG = { A: 1, BUTTON: 1, SELECT: 1, OPTION: 1, TEXTAREA: 1, SCRIPT: 1, STYLE: 1, svg: 1, SVG: 1 };
  function skipEl(n){ var c = n.classList; return LTAG[n.tagName] || c.contains("kataTitle") || c.contains("kataNote") || c.contains("ugBoard"); }
  function isLeaf(e){
    if (e.firstElementChild || e.__ugFl) return false;
    var f = e.firstChild; if (!f) return false;
    var t = f === e.lastChild && f.nodeType === 3 ? f.nodeValue : e.textContent; if (!t || t.length > 14) return false;
    t = t.trim(); return NUM.test(t) && (t.match(/\d/g) || []).length >= 2;
  }
  function numLeaves(margin){
    var out = [], H = innerHeight;
    var w = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT, { acceptNode: function(n){
      if (skipEl(n)) return NodeFilter.FILTER_REJECT;
      var pa = n.parentElement; if (pa && pa.tagName === "DETAILS" && !pa.open && n.tagName !== "SUMMARY") return NodeFilter.FILTER_REJECT; // 閉じた開閉の中身は見えない（大きさを測ると、隠れた中身まで組み直しになって重い）
      if (!n.firstElementChild) return NodeFilter.FILTER_ACCEPT;
      var r = n.getBoundingClientRect(); if (r.height > 0 && (r.bottom < -margin || r.top > H + margin)) return NodeFilter.FILTER_REJECT;
      return NodeFilter.FILTER_SKIP; } });
    var n; while ((n = w.nextNode())) if (isLeaf(n)) out.push(n);
    return out;
  }
  // 閉じた開閉の中は、大きさが取れても見えていない扱い（Chromium は閉じた details の中身にも大きさを返す）
  function shown(e){
    if (e.checkVisibility && !e.checkVisibility({ visibilityProperty: true })) return false;
    for (var d = e.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) {
      if (!d.open) { var sm = d.querySelector(":scope > summary"); if (!sm || !sm.contains(e)) return false; }
    }
    var r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0;
  }
  function strong(e){ var cs = getComputedStyle(e); return (parseInt(cs.fontWeight, 10) >= 600 || parseFloat(cs.fontSize) >= 15) && cs.visibility !== "hidden"; }
  function markSeen(){ var l = numLeaves(1500); for (var i = 0; i < l.length; i++) if (shown(l[i])) seen.add(l[i]); }
  function flapNew(){
    var l = numLeaves(300), n = 0;
    for (var i = 0; i < l.length && n < MAXF; i++) {
      var e = l[i]; if (seen.has(e) || !shown(e)) continue;
      seen.add(e);
      if (!strong(e)) continue;
      n++;
      var r = e.getBoundingClientRect();
      if (r.bottom > 0 && r.top < innerHeight) flap(e); else if (io) io.observe(e);
    }
  }
  if (!reduce) {
    // 指を置いた時点で見えている数字を「既に見た」に入れ、タップのあとに新しく見えた数字だけを動かす
    document.addEventListener("pointerdown", function(){ markSeen(); }, { capture: true, passive: true });
    document.addEventListener("click", function(e){
      if (!e.target.closest || !e.target.closest(PRESS)) return;
      setTimeout(flapNew, 200); setTimeout(flapNew, 450); // 開いた中身の降りる動き（160ms）が終わってから札を重ねる
    }, true);
    document.addEventListener("keydown", function(e){ if (e.key === "Enter" || e.key === " ") markSeen(); }, true);
  }

  // ===== 第2版で足した細かい動き（押した・開いた・切り替わった瞬間だけ） =====
  if (!reduce) (function(){
    var lastTap = 0;
    document.addEventListener("click", function(e){ if (e.isTrusted) lastTap = Date.now(); }, true);
    document.addEventListener("keydown", function(e){ if (e.key === "Enter" || e.key === " ") lastTap = Date.now(); }, true);
    function anim(el, cls, ms){ el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls); setTimeout(function(){ el.classList.remove(cls); }, ms + 60); }
    function visible(el){ var r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; }
    // ⑦ 新しく出たバーの塗り（中身なし・高さ8px以下・幅を % で持つ・色付き）
    function growBars(root){
      var els = Array.prototype.slice.call(root.querySelectorAll('[style*="width"]')); // 幅を style で持つ部品だけを見る
      if (root.matches && root.matches('[style*="width"]')) els.unshift(root);
      for (var i = 0; i < els.length; i++) {
        var e = els[i]; if (e.children.length || (e.textContent || "").trim()) continue;
        var st = e.getAttribute("style") || "";
        if (!/width:\s*[\d.]+%/.test(st)) continue;
        var r = e.getBoundingClientRect(); if (!r.width || r.height > 8 || r.height < 2) continue;
        var bg = getComputedStyle(e).backgroundColor; if (!bg || /rgba\([^)]*,\s*0\)$/.test(bg) || bg === "transparent") continue;
        anim(e, "ugGrow", 250);
      }
    }
    // ① 開閉：details が開いたら中身が降りてくる
    document.addEventListener("toggle", function(e){
      var d = e.target; if (!d || d.tagName !== "DETAILS" || !d.open || Date.now() - lastTap > 800) return;
      for (var i = 0; i < d.children.length; i++) { var c = d.children[i]; if (c.tagName !== "SUMMARY") { anim(c, "ugDrop", 160); growBars(c); } }
    }, true);
    // ①⑥⑦ 押したあとに足された中身：少なければ降りてくる、多ければ（一覧の入れ替え）薄い状態から濃く
    var pend = [], t = null;
    new MutationObserver(function(ms){
      if (Date.now() - lastTap > 700) return;
      ms.forEach(function(m){ m.addedNodes.forEach(function(n){ if (n.nodeType === 1 && !n.classList.contains("ugSwCover") && !n.classList.contains("ugBoard") && !n.classList.contains("ugTabBar") && !n.classList.contains("ugDots") && !n.classList.contains("ugChk") && !n.closest(".ugBoard,.kataNote")) pend.push(n); }); });
      if (!t) t = setTimeout(function(){
        t = null; var set = new Set(pend); pend = [];
        var list = Array.from(set).filter(function(n){ if (!n.isConnected) return false; for (var a = n.parentElement; a; a = a.parentElement) if (set.has(a)) return false; return true; }); // 祖先が入っていれば子は要らない（集合でたどる）
        list = list.filter(function(n, i){ return i < 200 && visible(n); });
        if (!list.length) return;
        var many = list.length > 8;
        list.slice(0, 60).forEach(function(n){ anim(n, many ? "ugFade" : "ugDrop", many ? 120 : 160); growBars(n); });
      }, 0);
    }).observe(document.body, { childList: true, subtree: true });
    // ② タブ：選ばれていた見た目の兄弟から、押した部品へ金の線が滑る
    function looksSelected(el){
      if (el.getAttribute("aria-selected") === "true" || el.getAttribute("aria-pressed") === "true") return true;
      if (/(^|\s)(on|active|sel|selected|cur|current|is-active)(\s|$)/.test(el.className || "")) return true;
      var b = getComputedStyle(el).backgroundColor.match(/\d+(\.\d+)?/g);
      if (b && +(b[3] == null ? 1 : b[3]) > 0.5) { var r = +b[0], g = +b[1], bl = +b[2]; if (r > 150 && g > 120 && bl < 120) return true; } // 金・黄の地
      return false;
    }
    function tabGroup(el){
      var p = el.parentElement; if (!p) return null;
      var sib = Array.prototype.filter.call(p.children, function(c){ return c.tagName === el.tagName && visible(c); });
      if (sib.length < 2 || sib.length > 12) return null;
      var r = el.getBoundingClientRect(), pr = p.getBoundingClientRect();
      if (r.height > 60 || r.width > pr.width * 0.6) return null;
      return sib;
    }
    var before = null;
    document.addEventListener("pointerdown", function(e){
      before = null;
      var el = e.target.closest && e.target.closest("button,[role=tab],.tab,.dsw-btn,a,[role=button]"); if (!el) return;
      var sib = tabGroup(el); if (!sib) return;
      var old = sib.filter(function(c){ return c !== el && looksSelected(c); })[0];
      if (old) before = { el: el, old: old, r: old.getBoundingClientRect() };
    }, { capture: true, passive: true });
    document.addEventListener("click", function(e){
      var b = before; before = null; if (!b) return;
      var el = e.target.closest && e.target.closest("button,[role=tab],.tab,.dsw-btn,a,[role=button]"); if (el !== b.el) return;
      setTimeout(function(){
        if (!b.el.isConnected) return;
        var nr = b.el.getBoundingClientRect(); if (!nr.width) return;
        var bar = document.createElement("div"); bar.className = "ugTabBar";
        bar.style.left = (b.r.left + scrollX) + "px"; bar.style.top = (b.r.bottom + scrollY - 2) + "px"; bar.style.width = b.r.width + "px";
        document.body.appendChild(bar); void bar.offsetWidth;
        bar.style.left = (nr.left + scrollX) + "px"; bar.style.top = (nr.bottom + scrollY - 2) + "px"; bar.style.width = nr.width + "px";
        setTimeout(function(){ bar.style.opacity = "0"; }, 260);
        setTimeout(function(){ bar.remove(); }, 450);
      }, 20);
    }, true);
    // ③ ★・♥・フォロー：一瞬ふくらむ
    document.addEventListener("click", function(e){
      var el = e.target.closest && e.target.closest("button,[role=button],a,span,div"); if (!el) return;
      var tx = (el.textContent || "").trim(), lab = (el.getAttribute("aria-label") || "") + (el.title || "");
      if (/^[★☆♥♡]/.test(tx) && tx.length <= 6 || /推し|フォロー/.test(lab) || (/フォロー/.test(tx) && tx.length <= 8)) {
        var g = el.querySelector && el.children.length ? (Array.prototype.find.call(el.querySelectorAll("*"), function(c){ return /^[★☆♥♡]$/.test((c.textContent || "").trim()); }) || el) : el;
        anim(g, "ugPop", 180);
      }
    }, true);
    // ④ 保存のボタン：入れない。選手カードの「画像を保存」は、ページ自身が下に結果の文を出すため（二重になる）
    // ⑤ 文章中のリンク（ボタン・札・タイルでないもの）に印を付ける
    // 読み込み時に全リンクを調べると重いので、指（マウス）が乗ったリンクだけをその場で調べる（下線が出るのはマウスを乗せたときだけ）
    function markLink(a){
      if (a.__ugL) return; a.__ugL = 1;
      var s = getComputedStyle(a);
      if (s.display.indexOf("inline") === 0 && !a.querySelector("img,svg,div") && (a.textContent || "").trim().length > 0 && !(parseFloat(s.paddingTop) > 4)) a.classList.add("ugTxtLink");
    }
    document.addEventListener("pointerover", function(e){ var a = e.target.closest && e.target.closest("a[href]"); if (a) markLink(a); }, { passive: true });
  })();

  // ===== 第3版（2026-11-29 けん「UIアニメ20選を適切な箇所全てに」→ 仕分けで6つ：⑥スケルトン・⑦知らせ・⑧完了チェック・⑬ページの点・⑮下から出る窓・⑱共有要素の拡大） =====
  // 入れ済みの 01・03・11・14・19（第2版②③②①③）と、該当の無い・二重になる 02・04・05・09・10・16・20 は入れない
  (function(){
    // ⑥ スケルトン：読み込みの文言が 0.5秒たっても残っていたら、文言を見えなくして行の形の線を出す（短い待ちでは出さない・文言は読み上げに残す）
    var SKSEL = ".empty,.dzf-ld,.bp-top,.kz-m,.loading";
    var SKTX = /^(データを)?読み込(み中|んでいます)(です)?[…。.]*$/;
    function skOk(el){ return !el.children.length && SKTX.test((el.textContent || "").trim()); }
    function skFind(root){
      var els = [];
      if (root.matches && root.matches(SKSEL)) els.push(root);
      if (root.querySelectorAll) els = els.concat(Array.prototype.slice.call(root.querySelectorAll(SKSEL)));
      els = els.filter(skOk);
      if (els.length) setTimeout(function(){ els.forEach(function(el){ if (el.isConnected && skOk(el)) el.classList.add("ugSk"); }); }, 500);
    }
    function skFix(){ // 中身が入れ替わった（文言が変わった）部品から骨組みを外す
      var s = document.querySelectorAll(".ugSk");
      for (var i = 0; i < s.length; i++) if (!skOk(s[i])) s[i].classList.remove("ugSk");
    }

    // ⑬ ページの点：横に送る列（トップの .hl-r・.ch-rail、アナウンサーの .feat-scroll）の下に、今どのあたりかを点で出す。押せない飾り（読み上げない）
    var DSEL = ".hl-r,.ch-rail,.feat-scroll";
    function dotsFor(r){
      var n = r.clientWidth ? Math.ceil(r.scrollWidth / r.clientWidth - 0.05) : 0;
      if (n < 2) n = 0; if (n > 8) n = 8;
      var d = r.__ugD;
      if (!n) { if (d) { d.remove(); r.__ugD = null; } return; }
      if (!d || !d.isConnected || d.children.length !== n) {
        if (d) d.remove();
        d = document.createElement("div"); d.className = "ugDots"; d.setAttribute("aria-hidden", "true");
        for (var i = 0; i < n; i++) d.appendChild(document.createElement("i"));
        r.insertAdjacentElement("afterend", d); d.__r = r; r.__ugD = d; d.__on = -1;
      }
      var max = r.scrollWidth - r.clientWidth;
      var on = max > 0 ? Math.round(r.scrollLeft / max * (n - 1)) : 0;
      if (on !== d.__on) { for (var j = 0; j < n; j++) d.children[j].classList.toggle("ugOn", j === on); d.__on = on; }
      if (!r.__ugS) {
        r.__ugS = 1; var raf = 0;
        r.addEventListener("scroll", function(){ if (!raf) raf = requestAnimationFrame(function(){ raf = 0; dotsFor(r); }); }, { passive: true });
      }
    }
    function dotsAll(){
      var o = document.querySelectorAll(".ugDots");
      for (var i = 0; i < o.length; i++) if (!o[i].__r || !o[i].__r.isConnected) o[i].remove();
      var rs = document.querySelectorAll(DSEL);
      for (var j = 0; j < rs.length; j++) dotsFor(rs[j]);
    }

    // ⑧ 完了チェック：「保存しました」「コピーしました」の文の頭に、丸とチェックを描く（買い目の記録の窓・控えのページ）
    var CHK = '<svg viewBox="0 0 20 20" width="18" height="18" focusable="false"><circle cx="10" cy="10" r="8.5"/><path d="M6 10.4l2.8 2.8L14.2 7.6"/></svg>';
    function chk(el){
      if (!el || el.querySelector(".ugChk")) return;
      var s = document.createElement("span"); s.className = "ugChk"; s.setAttribute("aria-hidden", "true"); s.innerHTML = CHK;
      el.insertBefore(s, el.firstChild);
    }
    window.addEventListener("dzbets", function(){
      setTimeout(function(){
        var m = document.querySelectorAll("dialog.kz .kz-m");
        for (var i = 0; i < m.length; i++) if (/^保存しました/.test((m[i].textContent || "").trim())) chk(m[i]);
      }, 0);
    });
    function hikae(){
      var om = document.getElementById("outMsg"); if (!om || om.__ugC) return; om.__ugC = 1;
      new MutationObserver(function(){ if (/^コピーしました/.test((om.textContent || "").trim())) chk(om); }).observe(om, { childList: true, characterData: true, subtree: true });
    }

    // 部品が後から出るページ（JSON を読んでから描く）にも効かせる。足された部品だけを見る
    var dt = 0;
    function boot(){
      skFind(document.body); dotsAll(); hikae();
      new MutationObserver(function(ms){
        var any = false;
        ms.forEach(function(m){ m.addedNodes.forEach(function(n){ if (n.nodeType === 1 && !n.classList.contains("ugDots") && !n.classList.contains("ugChk") && !n.classList.contains("ugSwCover")) { skFind(n); any = true; } }); });
        skFix();
        if (any) dotsAll(); // 横の列が描かれた同じ描画のうちに点を足す（後から足して下がずれないように）
      }).observe(document.body, { childList: true, subtree: true });
      window.addEventListener("resize", function(){ clearTimeout(dt); dt = setTimeout(dotsAll, 200); });
    }
    if (document.body) boot(); else document.addEventListener("DOMContentLoaded", boot);

    // ⑱ 共有要素の拡大：選手の一覧・出走表から選手カードへ移るとき、押した札がカードの枠まで広がる（View Transitions。対応していないブラウザ・動きを減らす設定では普通に移る）
    // 移った先の枠（選手カードの #card）の名前は ugoki.css で付ける。このファイルは本文の最後に読まれ、移った先の最初の描画（pagereveal）に間に合わないため
    try { sessionStorage.removeItem("ugHero"); } catch (x) {} // 移り終えたページでは印を消す（次のほかの移動で動かさない）
    if (reduce || !("onpageswap" in window)) return;
    var HERO = /\/players\/card\.html$/;
    function heroOn(){ try { var t = +sessionStorage.getItem("ugHero"); return t > 0 && Date.now() - t < 4000; } catch (x) { return false; } }
    document.addEventListener("click", function(e){
      var a = e.target.closest && e.target.closest('a[href*="card.html?toban="]');
      if (!a || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || (a.target && a.target !== "_self")) return;
      var u; try { u = new URL(a.href, location.href); } catch (x) { return; }
      if (u.origin !== location.origin || !HERO.test(u.pathname) || u.pathname === location.pathname) return;
      a.setAttribute("data-ug-hero", ""); a.style.viewTransitionName = "ugHero";
      try { sessionStorage.setItem("ugHero", String(Date.now())); } catch (x) {}
    }, true);
    // 選手カードへの移動のほかは、ここで取り消す（第2版③ページ送りと重ねない・戻るでも動かさない）
    window.addEventListener("pageswap", function(e){
      var vt = e.viewTransition; if (!vt) return;
      try { vt.ready.catch(function(){}); vt.updateCallbackDone.catch(function(){}); } catch (x) {} // 取り消したときの拒否をページのエラーにしない
      if (!heroOn()) vt.skipTransition();
    });
    window.addEventListener("pageshow", function(){ // 戻るで帰ってきたときに印を残さない
      var h = document.querySelectorAll("[data-ug-hero]");
      for (var i = 0; i < h.length; i++) { h[i].removeAttribute("data-ug-hero"); h[i].style.viewTransitionName = ""; }
    });
  })();
})();
