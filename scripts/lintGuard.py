#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lintGuard.py — コピー検知の網羅リント

docs 配下の全HTMLを4分類のいずれかに割り当て、防御の抜けを機械検査する。
どの分類にも属さないHTMLが増えたら FAIL＝新規ページの防御方針を決めるまで通さない。

分類:
  GUARD    … docs/assets/guard.js への参照が必須
  L2       … 難読化L2トラップ（判定式のハードコード）が必須
  APPJS    … 同ディレクトリの app.js 側の判定式が必須（HTML自体は器）
  EXEMPT   … 対象外（けん裁定済み。触らない遺物・内部用・payouts 24場）

使い方:
  python scripts/lintGuard.py        # 全検査。1件でもFAILなら非ゼロ終了
検査は読み取りのみ。ファイルを書き換えない。
"""

import glob
import hashlib
import html
import io
import json
import os
import re
import sys

GUARD_REF = "assets/guard.js"
JUDGE = '"/pallas-mercato-7k9/"'  # 判定式のハードコード痕跡（L2/appjs 検出用）
GUARD_FILE = "docs/assets/guard.js"

# guard.js 参照が必須のページ（正本が別にある生成物も、生成物側で検査する）
GUARD = [
    "docs/next/chaosKessaku.html",  # 実験場：1マークの見立て番外編（パロディ画像のネタ・どこからもリンクしない・2026-11-15）
    "docs/next/kirokuRace.html",  # 実験場：自分の記録の1レースごとの回収率（このレース・ここまで・グラフを押すと出る）（2026-11-23）
    "docs/next/kirokuKeikou.html",  # 実験場：自分の記録の段階3（予想の傾向・称号・月ごとのまとめ・共有画像・noteの入口）。guard.js を読み込む（2026-11-11）
    "docs/next/topL.html",  # 実験場：トップ案L（デザイン評議会の結論・下の固定タブ・ロゴの記号・2026-11-05）
    "docs/next/topM.html",  # 実験場：トップ案M（案Lの下に告知・フォロー中・場の朝刊・答え合わせ・読みものを組み直した本番化前の全体・2026-11-06）
    "docs/next/topJ.html",  # 実験場：トップの1画面目に24場の格子と線の絵柄の入口（プロ化2の見本・2026-11-05）
    "docs/next/shuukanTop.html",  # 実験場：習慣化（フォロー中の今日・更新時刻・ホーム画面の案内）（2026-11-05）
    "docs/next/topUpdImg.html",  # 実験場：更新欄の画像（2026-11-03）
    "docs/next/topS.html",  # 実験場：トップ案S（次の締切レースを主役・電光掲示板・guard.js を読み込む・2026-12-06）
    "docs/next/racersS.html",  # 実験場：出走表S（DZ-1 で作り直し・数字は ./racers/index.html の埋め込みを読む・guard.js を読み込む・2026-12-12）
    "docs/next/topT.html",  # 実験場：トップ案T（日本地図・guard.js を読み込む・2027-01-02）
    "docs/next/racersT.html",  # 実験場：出走表T（出走表Sに参考5点を足した見本・guard.js を読み込む・2027-01-02）
    "docs/next/highlightsS.html",  # 実験場：見どころS（DZ-1 で作り直し・使い勝手の見直し・guard.js を読み込む・2026-12-13）
    "docs/next/kata2.html",  # 実験場：型見本 DZ-2（唐津4号機の試作の色・形・動きを型に起こした見本・guard.js を読み込む・2026-12-13）
    "docs/next/topR.html",  # 実験場：トップ案R（形から作り直し・配色3種の切り替え・guard.js を読み込む・2026-12-06）
    "docs/next/themeNighter.html",  # 実験場：トップのテーマ案「ナイター」（本番トップの配色と本文書体だけ差し替え・guard.js を読み込む・2026-12-06）
    "docs/next/themeShussohyo.html",  # 実験場：トップのテーマ案「出走表」（同上・白地・2026-12-06）
    "docs/next/themeMinamo.html",  # 実験場：トップのテーマ案「水面」（同上・2026-12-06）
    "docs/next/topDosen.html",  # 実験場：トップの導線整理（宣伝を下へ・3つの段・初回の1行案内）（2026-12-04）
    "docs/next/topYosou2.html",  # 実験場：トップの上のカードにAI予想部屋（2026-11-01）
    "docs/next/topYosou.html",  # 実験場：トップにAI予想部屋の紹介（2026-11-01）
    "docs/next/topHeya.html",  # 実験場：トップに新レース部屋への入口（2026-11-01）
    "docs/next/topKoki.html",  # 実験場：トップに阿部の一言（2026-11-01）
    "docs/index.html",
    "docs/announcers/index.html",
    "docs/glossary/index.html",
    "docs/choukan/index.html",
    "docs/hikae/index.html",  # フォローの控え（機種変更・アイコンの置き直し。トップの「その他」から独立・2026-11-08）
    "docs/ichimark/index.html",  # 1マークの見立て（2026-11-01 実験場から本番へ）
    "docs/slitban/index.html",  # スリット盤（2027-01-02 けん「公開しよう」・材料は /live/slitban から・guard.js を読み込む）
    "docs/banzuke/index.html",  # 24場番付（2026-11-08 実験場から本番へ）
    "docs/highlights/index.html",
    "docs/kensho/index.html",
    "docs/kensho/flow/index.html",
    "docs/kensho/fmochi/index.html",
    "docs/kensho/jimoto/index.html",
    "docs/kensho/kado/index.html",
    "docs/kensho/kisetsu/index.html",
    "docs/kensho/ninki/index.html",
    "docs/kensho/shobugake/index.html",
    "docs/kensho/taiju/index.html",
    "docs/kensho/tilt/index.html",
    "docs/kensho/tenji/index.html",
    "docs/kensho/buhin/index.html",
    "docs/kensho/sg/index.html",  # 検証12（2026-11-09 実験場から本番へ）
    "docs/kensho/slit/index.html",  # 検証14（2026-12-07 本番へ）
    "docs/kensho/tanjobi/index.html",  # コラム 誕生日と1号艇（3Dの図は同じ場所の tanjobi3d.js・2027-01-02 本番へ）
    "docs/next/kenshoSg/index.html",  # 実験場：検証12（SGの1号艇）。guard.js を読み込む（2026-10-30）
    "docs/motor-maintenance/index.html",
    "docs/next/courseLast10Preview.html",
    "docs/next/kisetsuYearly.html",
    "docs/next/venueRank.html",  # 実験場：24場を数字で並べる（順位の点グラフと四半期の線・2026-11-08）
    "docs/next/venueRankB.html",  # 実験場：24場の数字 B案（全国から伸ばす棒・新聞の数字欄の見た目・2026-11-08）
    "docs/next/koushinRireki.html",  # 実験場：更新履歴の見せ方の見本（2026-10-30）
    "docs/next/noteTsukaikata.html",  # 実験場：noteの買い目の使い方（絞り方・金額の配分・合成オッズの計算・2026-11-12）
    "docs/next/index.html",
    "docs/next/tiltLab.html",
    "docs/next/tiltShrink.html",
    "docs/next/kensho10Tenji.html",
    "docs/next/kensho11Buhin.html",
    "docs/next/buhinTsuzuki.html",
    "docs/next/sgKaitsuzuke.html",
    "docs/next/senshuCard.html",
    "docs/next/senshuCardC.html",
    "docs/next/senshuCardD.html",
    "docs/next/senshuCardE.html",
    "docs/next/senshuCardSn.html",
    "docs/next/senshuCardSnA.html",
    "docs/next/motorKeireki.html",
    "docs/next/kansenNote.html",
    "docs/next/torisetsu.html",
    "docs/next/topI.html",
    "docs/next/choukanTop.html",
    "docs/next/choukan.html",
    "docs/next/choukanB.html",
    "docs/next/playersH.html",
    "docs/next/kansei6/announcers.html",
    "docs/next/kansei6/fan.html",
    "docs/next/kansei6/glossary.html",
    "docs/next/kansei6/highlights.html",
    "docs/next/kansei6/index.html",
    "docs/next/kansei6/kensho.html",
    "docs/next/kansei6/kenshoFlow.html",
    "docs/next/kansei6/kenshoFmochi.html",
    "docs/next/kansei6/kenshoJimoto.html",
    "docs/next/kansei6/kenshoKado.html",
    "docs/next/kansei6/kenshoKisetsu.html",
    "docs/next/kansei6/kenshoNinki.html",
    "docs/next/kansei6/kenshoShobugake.html",
    "docs/next/kansei6/kenshoTaiju.html",
    "docs/next/kansei6/kenshoTilt.html",
    "docs/next/kansei6/motor.html",
    "docs/next/kansei6/motorMaintenance.html",
    "docs/next/kansei6/payouts.html",
    "docs/next/kansei6/playersCard.html",
    "docs/next/kansei6/racers.html",
    "docs/next/kansei6/results.html",
    "docs/next/kansei6/stadium.html",
    "docs/next/kansei6/torisetsu.html",
    "docs/next/kansei6/updates.html",
    "docs/next/kansei6/uranai.html",
    "docs/next/topH.html",
    "docs/next/playersG.html",
    "docs/next/kansei5/announcers.html",
    "docs/next/kansei5/fan.html",
    "docs/next/kansei5/glossary.html",
    "docs/next/kansei5/highlights.html",
    "docs/next/kansei5/index.html",
    "docs/next/kansei5/kensho.html",
    "docs/next/kansei5/kenshoFlow.html",
    "docs/next/kansei5/kenshoFmochi.html",
    "docs/next/kansei5/kenshoJimoto.html",
    "docs/next/kansei5/kenshoKado.html",
    "docs/next/kansei5/kenshoKisetsu.html",
    "docs/next/kansei5/kenshoNinki.html",
    "docs/next/kansei5/kenshoShobugake.html",
    "docs/next/kansei5/kenshoTaiju.html",
    "docs/next/kansei5/kenshoTilt.html",
    "docs/next/kansei5/motor.html",
    "docs/next/kansei5/motorMaintenance.html",
    "docs/next/kansei5/payouts.html",
    "docs/next/kansei5/playersCard.html",
    "docs/next/kansei5/racers.html",
    "docs/next/kansei5/results.html",
    "docs/next/kansei5/stadium.html",
    "docs/next/kansei5/torisetsu.html",
    "docs/next/kansei5/updates.html",
    "docs/next/kansei5/uranai.html",
    "docs/payouts/index.html",
    "docs/players/card.html",
    "docs/note/index.html",  # 観戦ノート（本番。2026-10-30 けん「観戦ノート出して良いよ」）
    "docs/results/index.html",
    "docs/torisetsu/index.html",
    "docs/updates/index.html",
    "docs/uranai/index.html",
]

# L2トラップ（判定式ハードコード）で守られているページ
L2 = [
    "docs/fan/index.html",
    "docs/stadium/index.html",
    "docs/racers/index.html",       # 生成物。正本 scripts/template_racers.html
    "docs/next/stadiumPreview.html",
]
# ※ docs/index.html と docs/payouts/index.html は guard に加えて L2 も持つ（下で両方検査）
L2_ALSO = ["docs/index.html", "docs/payouts/index.html"]

# app.js 側で守られているページ（HTMLは器で、判定式は app.js にある）
# docs/motor/ は JSX の事前ビルド化（babel-standalone 廃止）で判定式が app.js 側へ移った。
APPJS = {
    "docs/players/index.html": "docs/players/app.js",
    "docs/motor/index.html": "docs/motor/app.js",   # 生成物。正本 scripts/template.html＋scripts/motor/app.jsx
}

# クレジット層（canonical照合）。判定関数がトップレベル定数を包んでいる。関数名が消えたら検知する
# /kensho/ ハブは判定関数を持たず canonical だけ
CREDIT = {
    "docs/updates/index.html": "baseRows",
    "docs/announcers/index.html": "glyphWidth",
    "docs/glossary/index.html": "emStep",
    "docs/next/index.html": "baselineGrid",
    "docs/uranai/index.html": "kernPair",
    "docs/results/index.html": "rowGutter",
    "docs/highlights/index.html": "stemWidth",
    "docs/kensho/index.html": None,
}

# 対象外（けん裁定済み）
EXEMPT_PREFIX = ("docs/probe/", "docs/in/", "docs/players/card/s/")  # docs/in/ は告知用の入口（中身なし・即移動。2026-10-03）／players/card/s/ は選手カードの共有用の入口（OGPだけ・即移動。2026-10-08）
EXEMPT_SUFFIX = "-payouts/index.html"  # 24場の万舟率ページ（2026-08-08 見送り裁定）
EXEMPT_FILES = ("docs/404.html",)  # 見つからないページ用（データなし・トップへの案内だけ。2026-10-19）


def read(path):
    with io.open(path, "r", encoding="utf-8") as f:
        return f.read()


# 検証記事の関門（2027-01-03）。下の一覧より後に足す docs/kensho/<名前>/ は、
# notes/kenshoGate/<名前>.json の印が今の本文と図に一致しないと FAIL。印は関門に合格したときだけ書かれる。
# 一覧は関門ができる前の記事。新しい記事をここに足して通さない。
KENSHO_OLD = {"flow", "fmochi", "jimoto", "kado", "kisetsu", "ninki", "shobugake",
              "taiju", "tilt", "tenji", "buhin", "sg", "slit", "tanjobi"}


def kensho_sha(path):
    """本文の文字と、同じ場所の js から印を作る。見た目の共通部品が変わっても印は変わらない。"""
    with open(path, encoding="utf-8") as f:
        s = f.read()
    s = re.sub(r"(?s)<!--.*?-->|<(script|style)\b.*?</\1>", "", s)
    m = re.search(r"(?s)<div class=\"article\">(.*?)(?=</main>|<footer|</body>)", s)
    if not m:
        return None
    t = re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", "", m.group(1))))
    h = hashlib.sha256(t.encode("utf-8"))
    for j in sorted(glob.glob(os.path.join(os.path.dirname(path), "*.js"))):
        with open(j, "rb") as f:
            h.update(os.path.basename(j).encode() + f.read())
    return h.hexdigest()


def kensho_gate():
    out = []
    for p in sorted(glob.glob("docs/kensho/*/index.html")):
        name = os.path.basename(os.path.dirname(p))
        if name in KENSHO_OLD:
            continue
        g = "notes/kenshoGate/%s.json" % name
        try:
            with open(g, encoding="utf-8") as f:
                want = json.load(f).get("sha")
        except (OSError, ValueError, AttributeError):
            out.append("検証記事の関門の印が無い: %s（%s）" % (p, g))
            continue
        if not want or want != kensho_sha(p):
            out.append("関門を通した後に本文か図が変わっている: " + p)
    return out


def main():
    fails = []
    all_html = sorted(glob.glob("docs/**/*.html", recursive=True))

    # 0) guard.js 本体
    if not os.path.exists(GUARD_FILE):
        fails.append("guard.js 本体が無い: " + GUARD_FILE)
    elif JUDGE not in read(GUARD_FILE):
        fails.append("guard.js に判定式が無い: " + GUARD_FILE)

    # 1) 全HTMLがいずれかの分類に属するか
    known = set(GUARD) | set(L2) | set(APPJS)
    for p in all_html:
        p2 = p.replace(os.sep, "/")
        if p2 in known:
            continue
        if p2.startswith(EXEMPT_PREFIX) or p2.endswith(EXEMPT_SUFFIX) or p2 in EXEMPT_FILES:
            continue
        fails.append("未分類のHTML（防御方針が未決）: " + p2)

    # 2) GUARD ページに参照があるか
    for p in GUARD:
        if not os.path.exists(p):
            fails.append("GUARD対象が存在しない: " + p)
        elif GUARD_REF not in read(p):
            fails.append("guard.js 参照が無い: " + p)

    # 3) L2 ページに判定式が残っているか（誤削除の検知）
    for p in L2 + L2_ALSO:
        if not os.path.exists(p):
            fails.append("L2対象が存在しない: " + p)
        elif JUDGE not in read(p):
            fails.append("L2判定式が消えている: " + p)

    # 4) players・motor は app.js 側を検査
    for p, appjs in APPJS.items():
        if not os.path.exists(p):
            fails.append("APPJS対象が存在しない: " + p)
        if not os.path.exists(appjs):
            fails.append("app.js が無い: " + appjs)
        elif JUDGE not in read(appjs):
            fails.append("app.js に判定式が無い: " + appjs)

    # 5) クレジット層に canonical と判定関数が残っているか
    for p, fn in CREDIT.items():
        if not os.path.exists(p):
            fails.append("クレジット層の対象が存在しない: " + p)
            continue
        s = read(p)
        if 'rel="canonical"' not in s:
            fails.append("canonical が無い: " + p)
        if fn and s.count(fn) < 2:
            fails.append("クレジット層の判定関数が消えている: %s（%s）" % (p, fn))

    # 6) 新しい検証記事は関門の印が要る
    fails += kensho_gate()

    if fails:
        print("FAIL %d 件" % len(fails))
        for m in fails:
            print("  - " + m)
        return 1
    print("PASS: HTML %d 件（GUARD %d / L2 %d / APPJS %d / EXEMPT %d / CREDIT %d）"
          % (len(all_html), len(GUARD), len(L2) + len(L2_ALSO), len(APPJS),
             len(all_html) - len(GUARD) - len(L2) - len(APPJS), len(CREDIT)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
