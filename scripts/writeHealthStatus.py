#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""health/status.json を書き出す（ローカルPCの監視タスクから1日3回実行）。

目的:
  Actions が詰まると Actions 側の警報も一緒に詰まる（2026-08-07 に実測: cron 07:37 の
  警報が 10:37 に起票された）。監視は監視対象と別の場所で動かす必要があるため、
  この点検は PC ローカルのタスクスケジューラから実行する。

出力:
  health/status.json  ... docs/ の外に置く。Pages のデプロイを起動させないため。

方針:
  - 判定はせず事実だけを書く。しきい値の解釈は読む側に任せる。
  - GitHub API が取れなくても、git の情報だけで成立させる（api は任意）。
  - 例外で落とさない。取れなかった項目は null と理由を書く。
"""
import glob
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9))
ROOT = os.environ.get("HEALTH_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _repo_slug(where):
    """持ち主/リポジトリ名。Actions では環境変数、PC では origin の住所から読む（名前を変えても直さずに済む）。"""
    env = os.environ.get("GITHUB_REPOSITORY")
    if env:
        return env
    r = subprocess.run(["git", "remote", "get-url", "origin"], cwd=where, capture_output=True, text=True, encoding="utf-8")
    m = re.search(r"github\.com[/:]([^/]+/[^/]+?)(?:\.git)?/?$", r.stdout.strip())
    if not m:
        raise SystemExit("origin の住所から持ち主とリポジトリ名を読めない")
    return m.group(1)


REPO = _repo_slug(ROOT)
OUT = os.path.join(ROOT, "health", "status.json")
# HEALTH_OUT があれば作業フォルダの外へ書き、前回分は origin/main から読む
# （writeHealthStatusLocal.ps1 が作業フォルダのブランチに触らずに push するため）。
# HEALTH_ROOT は、origin/main から一時フォルダへ取り出したこのファイルを動かすときのリポジトリの場所。
OUT_ENV = os.environ.get("HEALTH_OUT")
if OUT_ENV:
    OUT = OUT_ENV

# 監視するデータの最終更新（表示名 -> リポジトリ内パス）
WATCH = {
    "liveWeather": "docs/data/liveWeather.json",
    "weather": "docs/data/weather.json",
    "tideToday": "docs/data/tideToday.json",
    "arare": "docs/data/arare.json",
    "racers": "docs/racers/racers_today.csv",
    "highlights": "docs/highlights/highlights.json",
    "motorParts": "data/motorParts.json",
    "results": "results",
    "preview": "preview",
}

# ローカルタスク（タスクスケジューラ）の結果（表示名 -> タスク名）。WATCH と並べて監視する。
# WATCH はリポジトリ内パスの最終更新しか見ないため、タスクが「起動しなかった日」は
# 出力の更新停止としてしか現れない（2026-09-10: Windows Update の再起動でログオフ中になり、
# Interactive のタスクが起動しなかった）。タスクの記録そのものを見て、状態を分ける:
#   成功   : 直近の予定時刻以降に起動し、終了コード 0
#   失敗   : 直近の予定時刻以降に起動し、終了コード 0 以外
#   未実行 : 直近の予定時刻以降に起動記録が無い（記録が無い＝未検証。正常ではない）
#   実行中 : 終了コード 267009（SCHED_S_TASK_RUNNING）
#   未検証 : 照会できない・予定時刻を計算できない
#   退避   : ps1 がユーザー作業を避けて何もせず終了した（下の TASK_RETREAT）
#   回復済み: 予定の回は失敗したが、その後の回（手動実行など）がログ上で完了している
#            （タスクスケジューラの LastResult は予定の回の値のまま残るため、ログで補う）
# 予定時刻はタスク定義の XML（CalendarTrigger の日次・月次）から読む。
LOCAL_TASKS = {
    "writeKansenkiLocal": "boatrace-writeKansenkiLocal",
    "dailyMotorUsage": "boatrace-dailyMotorUsage",
    "dailyPartsBackfill": "boatrace-dailyPartsBackfill",
    "dailyRacerSchedule": "boatrace-dailyRacerSchedule",   # 毎日 02:00（所要 約70分）
    "updateKimarite": "boatrace-updateKimarite",           # 毎月 2・16日 06:30（所要 約30分）
}
# 予定時刻から START_GRACE_MIN 分を過ぎたものだけを「直近の予定」として数える（猶予内はまだ判定しない）。
# 根拠（2026-08-12〜09-11 の scripts/logs 実測）: 予定からの起動遅れは通常 0.1 分以内
# （writeKansenki 31回・dailyMotorUsage 29回・dailyPartsBackfill 60回。例外は 08-12 の手動再実行と、
# 起動しなかった 09-10）。所要は最長 26 分（writeKansenki）。60 分あれば起動と完了を待てる。
START_GRACE_MIN = 60
TASK_RUNNING = 267009
# 退避: ps1 が「main 以外のブランチ／作業ツリーに未コミット変更」を見てユーザー作業を避けたとき（exit 3）。
# 成功とも失敗とも別の状態として出す。旧版の ps1 は退避でも exit 0 だったため、ログの文言でも判定する。
TASK_RETREAT = 3
TASK_LOGS = {  # scripts/logs/<接頭辞>_YYYYMMDD.log
    "writeKansenkiLocal": "writeKansenki",
    "dailyMotorUsage": "dailyMotorUsage",
    "dailyPartsBackfill": "dailyPartsBackfill",
    "dailyRacerSchedule": "dailyRacerSchedule",
    "updateKimarite": "updateKimarite",
}
RETREAT_RE = re.compile(r"\[退避\] 理由=([^（。\n]*)"
                        r"|main ではなく '([^']*)' に居るため何もせず終了"
                        r"|(追跡ファイルに未コミット変更があるため)何もせず終了")
# 直近から続いた退避が2日以上にまたがったら「退避（連続）」として強く出す。
# 根拠（2026-08-12〜09-11 の scripts/logs）: 退避は8回（dailyPartsBackfill 6・dailyRacerSchedule 2）。
# 7回は1回で終わり次の回は成功（夕方の手作業で main 以外に居た一時的なもの）。日をまたいで続いたのは
# dailyRacerSchedule の 09-07〜09-08 だけで、作業ブランチのまま一晩以上置かれていた。
# 2日続くのは main ツリーの置き忘れで、日次の出力が実際に欠け始める。
RETREAT_STREAK_DAYS = 2
# conhost.exe --headless で起動するタスクは、子の終了コードが失われて常に 0 になる（runHidden.vbs の注記）。
# 終了コードだけを見ると失敗が「成功」と出る（2026-12-24〜29 の出場予定・観戦記）。ログの最後の行でも失敗を判定する。
FAIL_RE = re.compile(r"(?m)^\[[^\]\n]+\] (?:※ 失敗のまま終了|ERROR: |[^\n]*不合格として失敗終了)")


def now():
    return datetime.now(JST)


def git(*args):
    r = subprocess.run(["git"] + list(args), cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.strip() if r.returncode == 0 else ""


def last_commit(path):
    """path を最後に変更したコミットの時刻(JST)とSHA。無ければ None。"""
    out = git("log", "-1", "--format=%cI|%h|%s", "origin/main", "--", path)
    if not out or "|" not in out:
        return None
    iso, sha, subj = out.split("|", 2)
    try:
        t = datetime.fromisoformat(iso).astimezone(JST)
    except ValueError:
        return None
    d = now() - t
    return {
        "時刻": t.strftime("%Y-%m-%d %H:%M"),
        "経過分": int(d.total_seconds() // 60),
        "sha": sha,
        "件名": subj[:60],
    }


def kansenki():
    """当日掲載分の観戦記が、素材の場数ぶんそろっているか。"""
    day = now().strftime("%Y%m%d")
    src = os.path.join(ROOT, "docs", "data", "kansenki", "source", day + ".json")
    art = os.path.join(ROOT, "docs", "data", "kansenki", "articles")
    o = {"掲載日": day, "素材": False, "期待場数": None, "記事数": 0}
    if os.path.exists(src):
        o["素材"] = True
        try:
            with open(src, encoding="utf-8") as f:
                o["期待場数"] = len(json.load(f).get("venues", []))
        except (ValueError, OSError):
            o["期待場数"] = None
    if os.path.isdir(art):
        o["記事数"] = len([n for n in os.listdir(art) if n.startswith(day + "-")])
    return o


def local_logs():
    """scripts/logs/ の各ログの最終行と更新時刻。ローカル実行時のみ中身が入る。"""
    d = os.path.join(ROOT, "scripts", "logs")
    if not os.path.isdir(d):
        return {}
    o = {}
    for name in sorted(os.listdir(d)):
        if not name.endswith(".log"):
            continue
        p = os.path.join(d, name)
        try:
            mt = datetime.fromtimestamp(os.path.getmtime(p), JST)
            with open(p, encoding="utf-8", errors="replace") as f:
                lines = [x.rstrip("\n") for x in f if x.strip()]
            tail = lines[-1][:160] if lines else ""
        except OSError:
            continue
        key = re.sub(r"_\d{8}\.log$|\.log$", "", name)
        prev = o.get(key)
        if prev and prev["更新"] >= mt.strftime("%Y-%m-%d %H:%M"):
            continue
        o[key] = {"更新": mt.strftime("%Y-%m-%d %H:%M"), "最終行": tail}
    return o


def actions_failures():
    """直近24hの失敗run。未認証APIのため取れないことがある（その場合は理由を返す）。

    ★全runを取ってから絞ってはいけない。このリポジトリは1日およそ300run 動くため、
      per_page=100 では6時間ぶんしか見えず、24時間の窓を埋められない。
      2026-08-07 にこの作りで、深夜の失敗25本を全て取りこぼしたうえ
      「取得=true / 失敗=0」と正常に見えてしまった。無言の欠測より危険。
      よって status=failure で失敗だけを、created>= で日付を絞って取り、
      さらにページを送る。取り切れなかった場合は 打切=true を立てる。
    """
    since = (now() - timedelta(days=2)).strftime("%Y-%m-%d")
    base = ("https://api.github.com/repos/" + REPO +
            "/actions/runs?status=failure&per_page=100&created=%3E%3D" + since)
    lim = now() - timedelta(hours=24)
    bad = []
    truncated = False
    for page in (1, 2, 3):
        req = urllib.request.Request(base + "&page=" + str(page), headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "healthStatus",
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
        except Exception as e:  # ネットワーク・レート制限・JSON崩れ すべてここ
            if page == 1:
                return {"取得": False, "理由": str(e)[:120],
                        "失敗": None, "打切": False, "一覧": []}
            truncated = True
            break
        runs = data.get("workflow_runs", [])
        for run in runs:
            if run.get("conclusion") != "failure":
                continue
            try:
                t = datetime.fromisoformat(
                    run["created_at"].replace("Z", "+00:00")).astimezone(JST)
            except (ValueError, KeyError):
                continue
            if t < lim:
                continue
            bad.append({
                "時刻": t.strftime("%m-%d %H:%M"),
                "名前": run.get("name", "")[:40],
                "url": run.get("html_url", ""),
            })
        if len(runs) < 100:
            break
        if page == 3:
            truncated = True
    bad.sort(key=lambda x: x["時刻"])
    return {"取得": True, "理由": None, "失敗": len(bad),
            "打切": truncated, "一覧": bad[:40]}


# 失敗した run のログ（失敗した手順だけ）を PC の Drive に保存する（2026-12-19 けん承認「どちらも良い」）。
# 12/13〜12/18 は、ログを取るたびにけんの承認を待つ作りだったため、失敗の原因が4日間調べられなかった。
# ここで毎回ひとりでに保存し、朝の切り分け役（クラウド）が Drive から読めるようにする。
# 保存先は公開リポジトリの外（Drive）。status.json には件数と取れなかった理由だけを書く。
# 支給フォルダ（codeShikyu）はマイドライブ直下のどれか1つの中にある。親の名前は書かずに探す。
_SHIKYU = sorted(glob.glob(r"G:\マイドライブ\*\codeShikyu"))
LOG_DIR = os.environ.get("HEALTH_LOG_DIR") or (os.path.join(_SHIKYU[0], "healthLogs") if len(_SHIKYU) == 1 else "")
GH_CANDIDATES = ("gh", r"C:\Program Files\GitHub CLI\gh.exe")


def _gh():
    import shutil
    for c in GH_CANDIDATES:
        p = shutil.which(c) or (c if os.path.isfile(c) else None)
        if p:
            return p
    return None


def _gh_log(gh, rid):
    """(ログの本文, 取れなかった理由) を返す。取れたときの理由は空文字。"""
    try:
        r = subprocess.run([gh, "run", "view", rid, "--repo", REPO, "--log-failed"],
                           capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        return "", str(e)[:60]
    text = r.stdout.decode("utf-8", "replace")
    if r.returncode != 0 or not text.strip():
        return "", "gh rc=%s %s" % (r.returncode, r.stderr.decode("utf-8", "replace").strip()[:60])
    return text, ""


def save_failed_logs(failures, keep_lines=60):
    """一覧の run ごとに gh run view --log-failed を取り、::error:: の行と末尾を LOG_DIR/<run>.log に書く。
    すでに保存済みの run は取り直さない。取れなかった run は理由を返す（黙って飛ばさない）。"""
    out = {"保存先": "Drive の codeShikyu/healthLogs", "新規": 0, "既存": 0, "取れない": []}
    if not failures.get("取得"):
        out["取れない"].append("Actions失敗の一覧が取れていない")
        return out
    gh = _gh()
    if not gh:
        out["取れない"].append("gh が見つからない")
        return out
    if not LOG_DIR:
        out["取れない"].append("支給フォルダが %d 個見つかった（1個のはず）" % len(_SHIKYU))
        return out
    if not os.path.isdir(LOG_DIR):
        try:
            os.makedirs(LOG_DIR)
        except OSError as e:
            out["取れない"].append("保存先を作れない: %s" % str(e)[:80])
            return out
    for f in failures.get("一覧", []):
        m = re.search(r"/runs/(\d+)", f.get("url", ""))
        if not m:
            continue
        rid = m.group(1)
        path = os.path.join(LOG_DIR, rid + ".log")
        if os.path.isfile(path):
            out["既存"] += 1
            continue
        text, why = _gh_log(gh, rid)
        if why:
            out["取れない"].append("%s: %s" % (rid, why))
            continue
        lines = text.splitlines()
        errs = [l for l in lines if "::error::" in l or "##[error]" in l]
        body = ["# %s %s %s" % (f.get("時刻", ""), f.get("名前", ""), f.get("url", "")),
                "## ::error:: の行"] + errs + ["", "## 末尾 %d 行" % keep_lines] + lines[-keep_lines:]
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(body) + "\n")
        out["新規"] += 1
    return out


def _pages_workflow_id():
    """Pages デプロイWFの数値IDを、ワークフロー一覧から名前で引く。

    ★このWFは .github/workflows/ に実体を持たない動的WFで、
      path が dynamic/pages/pages-build-deployment のため、
      endpoint にファイル名を渡すと 404 になる（URLエンコードしても同じ）。
      数値IDでしか引けない。ただしIDをハードコードするとリポジトリの
      作り直しで壊れるので、毎回名前から解決する。
    """
    url = ("https://api.github.com/repos/" + REPO +
           "/actions/workflows?per_page=100")
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "healthStatus",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    for w in data.get("workflows", []):
        if w.get("name") == "pages-build-deployment":
            return w.get("id")
    return None


def deploys():
    """直近24hの Pages デプロイ。

    ★cancelled は failure に数えられないため、Actions失敗の集計では見えない。
      2026-08-06 にサイトが3時間止まった原因はキャンセルの連鎖だった
      （デプロイは同時1本しか処理できず、前が終わる前に次が来ると
        後続に追い越されて cancelled になる）。
      よってデプロイだけを別に数える。

    ★per_page=100 だけでは足りない。実測で先頭100件は約16.7時間ぶんしかなく、
      24時間の窓を埋められないまま「取得=true」と報告してしまう。
      created>= で日付を絞り、ページを送り、取り切れなければ 打切=true を立てる。

    最短間隔が短いほど詰まりやすい。デプロイ1本の所要は実測1〜2分なので、
    間隔がそれを下回る組が多いときは起動頻度が過剰。
    """
    try:
        wid = _pages_workflow_id()
    except Exception as e:
        return {"取得": False, "理由": "ID解決に失敗: " + str(e)[:100]}
    if not wid:
        return {"取得": False, "理由": "pages-build-deployment が一覧に無い"}

    since = (now() - timedelta(days=2)).strftime("%Y-%m-%d")
    base = ("https://api.github.com/repos/" + REPO +
            "/actions/workflows/" + str(wid) +
            "/runs?per_page=100&created=%3E%3D" + since)
    lim = now() - timedelta(hours=24)
    ts = []
    cnt = {"成功": 0, "キャンセル": 0, "失敗": 0, "実行中": 0, "その他": 0}
    truncated = False
    for page in (1, 2, 3, 4):
        req = urllib.request.Request(base + "&page=" + str(page), headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "healthStatus",
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
        except Exception as e:
            if page == 1:
                return {"取得": False, "理由": str(e)[:120]}
            truncated = True
            break
        runs = data.get("workflow_runs", [])
        for run in runs:
            try:
                t = datetime.fromisoformat(
                    run["created_at"].replace("Z", "+00:00")).astimezone(JST)
            except (ValueError, KeyError):
                continue
            if t < lim:
                continue
            ts.append(t)
            c = run.get("conclusion")
            if c == "success":
                cnt["成功"] += 1
            elif c == "cancelled":
                cnt["キャンセル"] += 1
            elif c == "failure":
                cnt["失敗"] += 1
            elif c is None:
                cnt["実行中"] += 1
            else:
                cnt["その他"] += 1
        if len(runs) < 100:
            break
        if page == 4:
            truncated = True
    ts.sort()
    gaps = [int((ts[i + 1] - ts[i]).total_seconds() // 60)
            for i in range(len(ts) - 1)]
    return {
        "取得": True,
        "理由": None,
        "打切": truncated,
        "総数": len(ts),
        "内訳": cnt,
        "最短間隔分": min(gaps) if gaps else None,
        "5分以内の連続": sum(1 for g in gaps if g <= 5),
        "先頭": ts[0].strftime("%m-%d %H:%M") if ts else None,
        "末尾": ts[-1].strftime("%m-%d %H:%M") if ts else None,
    }


_PS_TASKS = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$o = [ordered]@{}
foreach ($n in @(%s)) {
  try {
    $t = Get-ScheduledTask -TaskName $n
    $i = $t | Get-ScheduledTaskInfo
    $o[$n] = [ordered]@{
      lastRun  = $i.LastRunTime.ToString('yyyy-MM-ddTHH:mm:ss')
      result   = [int64]$i.LastTaskResult
      state    = "$($t.State)"
      triggers = @($t.Triggers | ForEach-Object { [ordered]@{ kind = $_.CimClass.CimClassName; enabled = [bool]$_.Enabled; start = "$($_.StartBoundary)" } })
      xml      = [string](Export-ScheduledTask -TaskName $n)
    }
  } catch { $o[$n] = [ordered]@{ error = $_.Exception.Message } }
}
$o | ConvertTo-Json -Depth 5 -Compress
"""


def query_tasks(names):
    """タスクスケジューラの記録を {タスク名: {...}} で返す。照会できなければ例外。"""
    script = _PS_TASKS % ",".join("'%s'" % n for n in names)
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    return json.loads(r.stdout)


_TASK_NS = "{http://schemas.microsoft.com/windows/2004/02/mit/task}"
_MONTHS = ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"]


def _rules_from_xml(xml):
    """タスク定義 XML の CalendarTrigger から予定の規則を読む。
    戻り値 (rules, other)。rules は ("daily", "HH:MM") / ("monthly", "HH:MM", {日}, {月})。
    other は読めなかったトリガの説明（1つでもあれば予定は計算しない＝未検証）。"""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(re.sub(r"^\s*<\?xml[^>]*\?>", "", xml))
    rules, other = [], []
    for trg in root.iter(_TASK_NS + "CalendarTrigger"):
        if (trg.findtext(_TASK_NS + "Enabled") or "true").strip().lower() == "false":
            continue
        m = re.search(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)", trg.findtext(_TASK_NS + "StartBoundary") or "")
        if not m:
            other.append("開始時刻が無い")
            continue
        hm = "%s:%s" % (m.group(4), m.group(5))
        # 開始日（タスクを登録した日）より前の予定は数えない（登録前の日を「未実行」にしない）
        sd = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).date()
        byday = trg.find(_TASK_NS + "ScheduleByDay")
        bymon = trg.find(_TASK_NS + "ScheduleByMonth")
        if byday is not None and (byday.findtext(_TASK_NS + "DaysInterval") or "1").strip() == "1":
            rules.append(("daily", hm, sd))
        elif bymon is not None:
            days = {int(x.text) for x in bymon.iter(_TASK_NS + "Day") if (x.text or "").strip().isdigit()}
            mon = bymon.find(_TASK_NS + "Months")
            months = {i + 1 for i, nm in enumerate(_MONTHS) if mon is not None and mon.find(_TASK_NS + nm) is not None}
            if days and months:
                rules.append(("monthly", hm, days, months, sd))
            else:
                other.append("月次の日付が読めない")
        else:
            other.append("毎日・毎月以外の CalendarTrigger")
    for tag in ("TimeTrigger", "LogonTrigger", "BootTrigger", "IdleTrigger", "EventTrigger",
                "RegistrationTrigger", "SessionStateChangeTrigger"):
        other += [tag for _ in root.iter(_TASK_NS + tag)]
    return rules, other


def _fmt_rules(rules):
    out = []
    for r in rules:
        if r[0] == "daily":
            out.append(r[1])
        else:
            out.append("毎月%s日 %s" % ("・".join(str(x) for x in sorted(r[2])), r[1]))
    return " / ".join(sorted(out))


def _latest_due(rules, n):
    """規則のうち、開始猶予を過ぎた直近の予定時刻（月次は最大62日さかのぼる）。"""
    cands = []
    for back in range(0, 63):
        d = (n - timedelta(days=back)).date()
        for r in rules:
            if r[0] == "monthly" and (d.day not in r[2] or d.month not in r[3]):
                continue
            if d < r[-1]:  # 開始日（登録日）より前
                continue
            h, m = map(int, r[1].split(":"))
            dt = datetime(d.year, d.month, d.day, h, m, tzinfo=JST)
            if dt + timedelta(minutes=START_GRACE_MIN) <= n:
                cands.append(dt)
        if cands and back >= 1:
            break
    return max(cands) if cands else None


def retreat_runs(key):
    """タスクのログの各回を古い順に [(開始時刻, 退避理由 or None, 「=== 完了」まで進んだか, 失敗で終わったか)] で返す（ログが無ければ空）。"""
    pre = TASK_LOGS.get(key)
    runs = []
    for p in sorted(glob.glob(os.path.join(ROOT, "scripts", "logs", "%s_*.log" % pre))):
        try:
            with open(p, encoding="utf-8-sig", errors="replace") as f:
                txt = f.read()
        except OSError:
            continue
        for b in re.split(r"(?m)^(?=\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\] [^\n]*=== 開始)", txt):
            m = re.match(r"\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\] [^\n]*=== 開始", b)
            if not m:
                continue
            t = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=JST)
            r = RETREAT_RE.search(b)
            reason = None
            if r:
                if r.group(1):
                    reason = r.group(1).strip()
                elif r.group(2):
                    reason = "main 以外のブランチ '%s'" % r.group(2)
                else:
                    reason = "作業ツリーに未コミット変更"
            runs.append((t, reason, "=== 完了" in b, bool(FAIL_RE.search(b))))
    runs.sort(key=lambda x: x[0])
    return runs


def local_tasks(prev):
    """ローカルタスク（LOCAL_TASKS）の状態・最終起動・最終終了コード・最終成功。
    「最終成功」はタスクスケジューラが持たないため、前回の status.json から引き継ぐ。"""
    pv = (((prev or {}).get("ローカルタスク") or {}).get("タスク")) or {}
    res = {"取得": False, "理由": None, "開始猶予分": START_GRACE_MIN, "タスク": {}}

    def unverified(reason):
        res["理由"] = reason
        res["タスク"] = {k: {"状態": "未検証", "理由": reason,
                            "最終成功": (pv.get(k) or {}).get("最終成功")} for k in LOCAL_TASKS}
        return res

    if os.name != "nt":
        return unverified("ローカルPC（Windows）以外で実行された")
    try:
        info = query_tasks(list(LOCAL_TASKS.values()))
    except Exception as e:  # PowerShell 不在・タイムアウト・JSON崩れ
        return unverified("タスクスケジューラを照会できない: " + str(e)[:100])
    n = now()
    out = {}
    for key, tname in LOCAL_TASKS.items():
        t = info.get(tname) or {}
        prev_ok = (pv.get(key) or {}).get("最終成功")
        if not t or "error" in t:
            out[key] = {"状態": "未検証", "理由": "照会失敗: " + str(t.get("error"))[:100], "最終成功": prev_ok}
            continue
        rules, other = [], []
        if t.get("xml"):
            try:
                rules, other = _rules_from_xml(t["xml"])
            except Exception as ex:  # XML が壊れている等
                other = ["タスク定義XMLを読めない: " + str(ex)[:60]]
        else:  # XML が取れない場合は CIM のトリガ（毎日だけ）で代替する
            trig = t.get("triggers") or []
            if isinstance(trig, dict):  # ConvertTo-Json は要素1つだと配列にしない
                trig = [trig]
            for g in trig:
                if not g.get("enabled"):
                    continue
                m = re.search(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)", g.get("start") or "")
                if g.get("kind") == "MSFT_TaskDailyTrigger" and m:
                    rules.append(("daily", "%s:%s" % (m.group(4), m.group(5)),
                                  datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).date()))
                else:
                    other.append(g.get("kind"))
        code = t.get("result")
        try:
            last = datetime.fromisoformat(t.get("lastRun") or "").replace(tzinfo=JST)
            if last.year < 2000:  # 一度も起動していないと 1999-11-30 が入る
                last = None
        except ValueError:
            last = None
        due = _latest_due(rules, n) if rules and not other else None
        fmt = lambda x: x.strftime("%Y-%m-%d %H:%M") if x else None
        # 最終起動に対応するログの回（起動から5分以内に始まった回）が退避だったか
        runs = retreat_runs(key)
        mine = [r for r in runs if last and last <= r[0] <= last + timedelta(minutes=5)]
        retreat = mine[0][1] if mine and mine[0][1] else None
        after = [r for r in runs if last and r[0] >= last]   # 起動後に待ってから始まる回もあるので、起動以降の最初の回で見る
        log_fail = code == 0 and bool(after) and after[0][3]
        if code == TASK_RETREAT and not retreat:
            retreat = "理由不明（ログに退避の記録が無い）"
        e = {"予定": _fmt_rules(rules), "直近の予定": fmt(due), "最終起動": fmt(last),
             "最終終了コード": code,
             "最終終了コード16進": ("0x%08X" % (code & 0xFFFFFFFF)) if isinstance(code, int) else None,
             "最終成功": fmt(last) if (code == 0 and last and not retreat and not log_fail) else prev_ok,
             "タスク状態": t.get("state")}
        if other or not rules:
            e["状態"], e["理由"] = "未検証", "予定時刻を計算できない（%s）" % (other or "有効な予定が無い")
        elif code == TASK_RUNNING:
            e["状態"] = "実行中"
        elif due is None:
            e["状態"], e["理由"] = "未検証", "直近の予定を計算できない"
        elif last is None or last < due:
            e["状態"], e["理由"] = "未実行", "直近の予定 %s 以降に起動記録が無い（記録なし＝未検証）" % fmt(due)
        elif retreat:
            # 直近から続いた退避の回が、何日にまたがっているか
            days = set()
            for t_run, reason, _done, _ng in reversed([r for r in runs if r[0] <= (last + timedelta(minutes=5))]):
                if not reason:
                    break
                days.add(t_run.date())
            streak = max(len(days), 1)
            e["状態"] = "退避（連続）" if streak >= RETREAT_STREAK_DAYS else "退避"
            e["理由"] = "退避により未実行: " + retreat
            e["連続退避日数"] = streak
        elif code == 0 and not log_fail:
            e["状態"] = "成功"
        else:
            # 予定の回は失敗。その後の回（手動実行など。タスクスケジューラの記録には残らない）が
            # ログ上で完了していれば「回復済み」（例: updateKimarite 09-02 失敗 → 09-06 手動で完了）
            later = [r for r in runs if last and r[0] > last + timedelta(minutes=5) and r[2]]
            if later:
                e["状態"] = "回復済み"
                e["理由"] = "予定の回は失敗（終了コード %s）。その後 %s に始まった回がログ上で完了" % (code, fmt(later[-1][0]))
                e["最終成功"] = fmt(later[-1][0])
            else:
                e["状態"] = "失敗"
                if log_fail:
                    e["理由"] = "終了コードは 0 だが、ログは失敗で終わっている"
        out[key] = e
    res.update({"取得": True, "理由": None, "タスク": out})
    return res


def main():
    try:
        if OUT_ENV:
            prev = json.loads(git("show", "origin/main:health/status.json"))
        else:
            with open(OUT, encoding="utf-8") as f:
                prev = json.load(f)   # ローカルタスクの「最終成功」を引き継ぐため、上書き前に読む
    except (OSError, ValueError):
        prev = None
    git("fetch", "origin", "main")
    head = git("log", "-1", "--format=%cI|%h", "origin/main")
    head_t, head_sha = (head.split("|") + ["", ""])[:2] if "|" in head else ("", "")
    try:
        ht = datetime.fromisoformat(head_t).astimezone(JST)
        head_info = {"時刻": ht.strftime("%Y-%m-%d %H:%M"),
                     "経過分": int((now() - ht).total_seconds() // 60), "sha": head_sha}
    except ValueError:
        head_info = None

    doc = {
        "生成時刻": now().strftime("%Y-%m-%d %H:%M"),
        "生成元": "PCローカル（タスクスケジューラ）",
        "注記": "事実のみ。判定はしない。生成時刻が古い場合は監視自体が止まっている。",
        "最終コミット": head_info,
        "データ更新": {k: last_commit(v) for k, v in WATCH.items()},
        "観戦記": kansenki(),
        "ローカルログ": local_logs(),
        "ローカルタスク": local_tasks(prev),
        "Actions失敗": actions_failures(),
        "デプロイ": deploys(),
    }
    doc["失敗ログの保存"] = save_failed_logs(doc["Actions失敗"])
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n" if OUT_ENV else None) as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("wrote " + OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
