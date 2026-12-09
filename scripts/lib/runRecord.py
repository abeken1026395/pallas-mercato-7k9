# -*- coding: utf-8 -*-
"""実行の記録（OK／SKIP／FAIL）を health/runs/<YYYYMMDD>.jsonl に1行ずつ残す（2026-12-06 Phase 1）。

決まり（けんの依頼「黙って壊れない」より）
- 状態は OK・SKIP・FAIL の3つだけ。
- OK は「書いた・作った件数が1件以上」のときだけ。0件の OK は受け付けない（「何もしなかった」は成功ではない）。
- SKIP は理由が必須。さらに、隠れた失敗になりやすい理由（別ブランチ・作業ツリーの汚れ・締切まで素材が来ない など）は
  SKIP にできない。FAIL として記録する。
- 書き込み先の health/runs/ は、記録だけの置き場。ほかのファイルには触らない。

使い方（シェルから）
  python scripts/lib/runRecord.py --job nightlyPipeline --status OK --count 12 --target 20261207 --start 2026-12-06T22:05:00+09:00
  python scripts/lib/runRecord.py --job updateResultsLive --status SKIP --reason 先に起動した便が動いている --target 20261206
終了コード：OK・SKIP は 0、FAIL は 1（ジョブを赤にするため）。記録の形が不正なら 2。
"""
import argparse
import datetime
import json
import os
import sys

JST = datetime.timezone(datetime.timedelta(hours=9))
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RUNS_DIR = os.path.join(ROOT, "health", "runs")
STATUSES = ("OK", "SKIP", "FAIL")

# SKIP にしてはいけない理由（含まれていたら FAIL に直して記録する）。
# 事故9・12・17・19：別ブランチ・作業ツリーの汚れ・締切まで素材が来ない、は「何もしなかった」ではなく失敗。
NOT_SKIP_WORDS = (
    "別ブランチ", "main以外", "main 以外", "未コミット", "作業ツリー", "退避",
    "締切", "打ち切り", "認証", "Secret", "push に失敗", "push失敗",
)


class RecordError(Exception):
    """記録の形が決まりに合わない。"""


def now_jst():
    return datetime.datetime.now(JST)


def normalize(job, status, count=None, reason="", target=None, start=None, end=None, event=None, extra=None):
    """記録1行を作る。決まりに合わない組み合わせは RecordError か、FAIL への読み替えで返す。"""
    if not job:
        raise RecordError("job が空")
    if status not in STATUSES:
        raise RecordError("status は OK・SKIP・FAIL のどれか: %r" % (status,))
    reason = (reason or "").strip()
    if status == "OK":
        if count is None or int(count) < 1:
            raise RecordError("OK は件数1以上のときだけ。0件なら SKIP（理由つき）か FAIL にする")
    if status == "SKIP":
        if not reason:
            raise RecordError("SKIP には理由が要る")
        hit = [w for w in NOT_SKIP_WORDS if w in reason]
        if hit:
            status = "FAIL"
            reason = "SKIP にできない理由（%s）: %s" % ("・".join(hit), reason)
    if status == "FAIL" and not reason:
        raise RecordError("FAIL には理由が要る")
    end = end or now_jst().isoformat(timespec="seconds")
    rec = {
        "job": job,
        "status": status,
        "count": None if count is None else int(count),
        "reason": reason,
        "target": target,
        "start": start,
        "end": end,
        "event": event or os.environ.get("GITHUB_EVENT_NAME") or "local",
        "runId": os.environ.get("GITHUB_RUN_ID"),
    }
    if extra:
        rec["extra"] = extra
    return rec


def write(rec, runs_dir=RUNS_DIR):
    """health/runs/<終了日のYYYYMMDD>.jsonl に1行足す。既存の行は変えない（追記だけ）。"""
    day = rec["end"][:10].replace("-", "")
    os.makedirs(runs_dir, exist_ok=True)
    path = os.path.join(runs_dir, day + ".jsonl")
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return path


def record(job, status, **kw):
    runs_dir = kw.pop("runs_dir", RUNS_DIR)
    rec = normalize(job, status, **kw)
    path = write(rec, runs_dir)
    return rec, path


def push_record(rec, repo=ROOT):
    """記録1行を、取り直した最新の main の health/runs/<日付>.jsonl の末尾に足して push する。
    戻り値：0 = 記録した（OK・SKIP）／1 = 記録した（FAIL）／2 = 記録の push に失敗"""
    import tempfile
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import safePush
    rel = "health/runs/%s.jsonl" % rec["end"][:10].replace("-", "")
    with tempfile.TemporaryDirectory() as stage:
        code, why, _ = safePush.safe_push(repo, stage, [], "health: %s %s" % (rec["job"], rec["status"]),
                                          appends={rel: json.dumps(rec, ensure_ascii=False) + "\n"})
    if code != 0:
        print("記録の push に失敗: %s" % why, file=sys.stderr)
        return 2
    print("%s %s 件数=%s 理由=%s → %s" % (rec["job"], rec["status"], rec["count"], rec["reason"] or "-", rel))
    return 1 if rec["status"] == "FAIL" else 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--status", required=True, choices=STATUSES)
    ap.add_argument("--count", type=int)
    ap.add_argument("--reason", default="")
    ap.add_argument("--target")
    ap.add_argument("--start")
    ap.add_argument("--runs-dir", default=RUNS_DIR)
    ap.add_argument("--push", action="store_true", help="最新の main の記録の末尾に足して push する（safePush と同じ手順）")
    a = ap.parse_args(argv)
    if a.push:
        try:
            rec = normalize(a.job, a.status, count=a.count, reason=a.reason, target=a.target, start=a.start)
        except RecordError as e:
            print("記録の形が不正: %s" % e, file=sys.stderr)
            return 2
        return push_record(rec)
    try:
        rec, path = record(a.job, a.status, count=a.count, reason=a.reason, target=a.target,
                           start=a.start, runs_dir=a.runs_dir)
    except RecordError as e:
        print("記録の形が不正: %s" % e, file=sys.stderr)
        return 2
    print("%s %s 件数=%s 理由=%s → %s" % (rec["job"], rec["status"], rec["count"], rec["reason"] or "-",
                                          os.path.relpath(path, ROOT)))
    return 1 if rec["status"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
