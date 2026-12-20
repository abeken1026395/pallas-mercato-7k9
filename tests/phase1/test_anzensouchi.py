# -*- coding: utf-8 -*-
"""Phase 1 の安全装置の再現テスト（2026-12-06）。事故の番号は claude/wfShikiichi.md の一覧と同じ。

実行：python -m pytest tests/phase1 -q
どのテストも「今の作りでは黙って通る」形の入力を与え、安全装置が FAIL・REFUSE・SKIP（理由つき）にすることを確かめる。
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts", "lib"))

import forbiddenScan  # noqa: E402
import nextRun  # noqa: E402
import precheck  # noqa: E402
import runRecord  # noqa: E402
import safePush  # noqa: E402
import watchdog  # noqa: E402
import writeGuard  # noqa: E402

RULES = writeGuard.load_rules()


def results_json(day, keys):
    return json.dumps({"開催日": day, "結果": [{"場コード": j, "レース": r} for j, r in keys]}, ensure_ascii=False).encode("utf-8")


def git(args, cwd):
    p = subprocess.run(["git"] + args, cwd=cwd, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode())
    return p.stdout.decode()


class Remote:
    """試験用の小さなリポジトリ（bare の origin と、そこから作る clone）。"""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bare = os.path.join(self.tmp.name, "origin.git")
        git(["init", "-q", "--bare", "-b", "main", self.bare], self.tmp.name)
        seed = self.clone("seed")
        os.makedirs(os.path.join(seed, "predictions"))
        with open(os.path.join(seed, "README"), "w") as f:
            f.write("x\n")
        git(["add", "README"], seed)
        git(["commit", "-q", "-m", "init"], seed)
        git(["push", "-q", "origin", "HEAD:main"], seed)

    def clone(self, name):
        d = os.path.join(self.tmp.name, name)
        git(["clone", "-q", self.bare, d], self.tmp.name)
        git(["config", "user.email", "t@example.com"], d)
        git(["config", "user.name", "t"], d)
        return d

    def stage(self, rel, data):
        d = tempfile.mkdtemp(dir=self.tmp.name)
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)
        return d


def quiet(*a, **k):
    return None


class Test01Secret(unittest.TestCase):
    def test_empty_secret_fails_without_value(self):
        """事故1：ANTHROPIC_API_KEY が空でも記事0本のまま緑だった"""
        env = {"ANTHROPIC_API_KEY": "", "OTHER": "abc"}
        self.assertEqual(precheck.missing_secrets(["ANTHROPIC_API_KEY", "OTHER"], env), ["ANTHROPIC_API_KEY"])


class Test02Zero(unittest.TestCase):
    def test_ok_with_zero_is_refused(self):
        """事故2：toWrite:0 でも success。0件の OK は受け付けない"""
        with self.assertRaises(runRecord.RecordError):
            runRecord.normalize("writeKansenki", "OK", count=0)

    def test_skip_needs_reason_and_is_kept(self):
        """「何もしなかった」178回：SKIP は理由つきで残る"""
        with tempfile.TemporaryDirectory() as d:
            rec, path = runRecord.record("updateResultsLive", "SKIP", reason="先に起動した便が動いている", runs_dir=d)
            self.assertEqual(rec["status"], "SKIP")
            with open(path, encoding="utf-8") as f:
                self.assertIn("先に起動した便が動いている", f.read())
        with self.assertRaises(runRecord.RecordError):
            runRecord.normalize("x", "SKIP", reason="")


class Test03And04Forbidden(unittest.TestCase):
    def test_scanner_finds_hiding_patterns(self):
        """事故3（continue-on-error）・事故4（壊れた日付関数）・rebase -X theirs を見つける"""
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.yml")
            with open(p, "w") as f:
                f.write("    continue-on-error: true\n    run: git pull --rebase -X theirs origin main\n"
                        "    run: python x.py 2>/dev/null || true\n    # continue-on-error: true はコメントなので数えない\n")
            q = os.path.join(d, "y.py")
            with open(q, "w") as f:
                f.write("import datetime\nd = datetime.date.kiryuy()\nok = datetime.date.today()\ntry:\n    x = 1\nexcept Exception:\n    pass\n")
            kinds = sorted(h["kind"] for h in forbiddenScan.scan_file(p, "x.yml") + forbiddenScan.scan_file(q, "y.py"))
        self.assertEqual(kinds, ["2>/dev/null", "continue-on-error", "except→pass/continue", "rebase -X theirs", "|| true", "壊れた日付関数"])

    def test_baseline_has_no_new_lines(self):
        """Phase 1 時点の残り（381行）から、新しく増えていないこと"""
        base = set(json.load(open(os.path.join(ROOT, "scripts", "lib", "forbiddenBaseline.json"), encoding="utf-8")))
        new = [h for h in forbiddenScan.scan(ROOT) if forbiddenScan.key(h) not in base]
        self.assertEqual(new, [])


class Test05Shrink(unittest.TestCase):
    def setUp(self):
        self.rule = writeGuard.rule_for("docs/data/motorUsage.json", RULES)

    def rows(self, n):
        return json.dumps({"motors": [{"no": i, "v": 1} for i in range(n)]}).encode()

    def test_zero_rows_refused(self):
        """事故5：0件で既存を上書きしない"""
        self.assertEqual(writeGuard.judge("docs/data/motorUsage.json", self.rows(0), self.rows(100), self.rule)[0], writeGuard.REFUSE)

    def test_zero_rows_first_time_refused(self):
        """初回（比べる版が無い）でも0件は書かない"""
        self.assertEqual(writeGuard.judge("docs/data/motorUsage.json", self.rows(0), None, self.rule)[0], writeGuard.REFUSE)

    def test_drop_over_threshold_refused(self):
        """減りが閾値（motorUsage は 3%）を超えたら書かない"""
        self.assertEqual(writeGuard.judge("docs/data/motorUsage.json", self.rows(96), self.rows(100), self.rule)[0], writeGuard.REFUSE)
        self.assertEqual(writeGuard.judge("docs/data/motorUsage.json", self.rows(98), self.rows(100), self.rule)[0], writeGuard.WRITE)

    def test_column_change_refused(self):
        """列の組が変わったら書かない"""
        old = b"a,b\n1,2\n3,4\n"
        new = b"a,c\n1,2\n3,4\n"
        rule = writeGuard.rule_for("docs/motor/motors_all.csv", RULES)
        self.assertEqual(writeGuard.judge("docs/motor/motors_all.csv", new, old, rule)[0], writeGuard.REFUSE)

    def test_fixed_count(self):
        """B2：件数が決まったファイルは1件でも変われば書かない"""
        rule = writeGuard.rule_for("docs/payouts/trifectaTop.json", RULES)
        old = json.dumps([{"k": i} for i in range(24)]).encode()
        new = json.dumps([{"k": i} for i in range(23)]).encode()
        self.assertEqual(writeGuard.judge("docs/payouts/trifectaTop.json", new, old, rule)[0], writeGuard.REFUSE)

    def test_unknown_file_refused(self):
        """型の決まっていないファイルは書かない（足し忘れを黙って通さない）"""
        self.assertEqual(writeGuard.judge("docs/data/nanika.json", b"{}", None, None)[0], writeGuard.REFUSE)

    def test_append_only(self):
        """A2：verify_log.csv の既存行が変わったら書かない"""
        rule = writeGuard.rule_for("verify_log.csv", RULES)
        self.assertEqual(writeGuard.judge("verify_log.csv", b"h\n1\n2\n3\n", b"h\n1\n2\n", rule)[0], writeGuard.WRITE)
        self.assertEqual(writeGuard.judge("verify_log.csv", b"h\n1\nX\n3\n", b"h\n1\n2\n", rule)[0], writeGuard.REFUSE)


class Test06And07Watchdog(unittest.TestCase):
    def setUp(self):
        self.exp = [{"job": "dailyBfiles", "by": "08:00", "since": "2026-12-01", "okSkip": ["Bファイル未公開"]},
                    {"job": "senshuCardKWeekly", "by": "08:00", "days": ["mon"], "since": "2026-12-01", "okSkip": []},
                    {"job": "notYet", "by": "08:00", "since": None}]
        import datetime
        self.now = datetime.datetime(2026, 12, 7, 9, 0, tzinfo=watchdog.JST)  # 月曜

    def test_missing_record_is_ng(self):
        """事故6：定時が飛んで記録が無い → 見張りが NG"""
        res = dict((j, s) for j, s, _ in watchdog.check(self.exp, [], self.now))
        self.assertEqual(res, {"dailyBfiles": "NG", "senshuCardKWeekly": "NG"})

    def test_allowed_and_not_allowed_skip(self):
        recs = [{"job": "dailyBfiles", "status": "SKIP", "reason": "Bファイル未公開（12/07）"},
                {"job": "senshuCardKWeekly", "status": "SKIP", "reason": "なんとなく"}]
        res = dict((j, s) for j, s, _ in watchdog.check(self.exp, recs, self.now))
        self.assertEqual(res, {"dailyBfiles": "OK", "senshuCardKWeekly": "NG"})

    def test_test_fail_exit_code(self):
        """事故7：わざと FAIL させると終了コード1（Actions の失敗メールになる）。メールの受信はけんの確認が要る"""
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "e.json")
            json.dump({"jobs": []}, open(p, "w"))
            self.assertEqual(watchdog.main(["--test-fail", "--expected", p, "--runs-dir", d]), 1)
            self.assertEqual(watchdog.main(["--expected", p, "--runs-dir", d]), 0)


class Test08Manual(unittest.TestCase):
    def test_manual_run_is_recorded(self):
        """事故8：手動の穴埋めも記録に残る（起動の種類つき）"""
        os.environ["GITHUB_EVENT_NAME"] = "workflow_dispatch"
        try:
            rec = runRecord.normalize("nightlyPipeline", "OK", count=3)
        finally:
            del os.environ["GITHUB_EVENT_NAME"]
        self.assertEqual(rec["event"], "workflow_dispatch")


class Test09Local(unittest.TestCase):
    def test_branch_and_dirty_tree_are_fail(self):
        """事故9・12・17：別ブランチ・作業ツリーの汚れで何もしないのは SKIP ではなく FAIL"""
        for why in ("main以外のブランチ（phase1）なので何もしない", "作業ツリーに未コミット変更があるので退避"):
            self.assertEqual(runRecord.normalize("dailyPartsBackfill", "SKIP", reason=why)["status"], "FAIL")
        self.assertEqual(runRecord.main(["--job", "x", "--status", "SKIP", "--reason", "作業ツリーに未コミット変更",
                                         "--runs-dir", tempfile.mkdtemp()]), 1)


class Test10SameDateKeys(unittest.TestCase):
    def test_key_disappearance_refused(self):
        """事故10：同じ日付の版でレースが消える（11/18から21 に5回・計27レース）"""
        rule = writeGuard.rule_for("results/20261118.json", RULES)
        old = results_json("20261118", [("02", "1R"), ("02", "2R"), ("02", "3R")])
        new = results_json("20261118", [("02", "1R"), ("02", "2R")])
        r, why = writeGuard.judge("results/20261118.json", new, old, rule)
        self.assertEqual(r, writeGuard.REFUSE)
        self.assertIn("02-3R", why)

    def test_new_day_is_not_compared(self):
        rule = writeGuard.rule_for("docs/highlights/highlights.json", RULES)
        old = json.dumps({"開催日": "20261206", "レース": [{"場コード": "02", "レース": "1R"}]}).encode()
        new = json.dumps({"開催日": "20261207", "レース": [{"場コード": "05", "レース": "1R"}]}).encode()
        self.assertEqual(writeGuard.judge("docs/highlights/highlights.json", new, old, rule)[0], writeGuard.WRITE)

    def test_wrong_date_refused(self):
        rule = writeGuard.rule_for("results/20261118.json", RULES)
        new = results_json("20261117", [("02", "1R")])
        self.assertEqual(writeGuard.judge("results/20261118.json", new, None, rule)[0], writeGuard.REFUSE)


class Test13StaleCheckout(unittest.TestCase):
    def test_second_writer_does_not_overwrite_predictions(self):
        """事故13（predictions の上書き31件）：古い版を取り出した2本目は、最新の main を見て書かない"""
        r = Remote()
        first, second = r.clone("first"), r.clone("second")  # 2本とも、まだ predictions が無い時点で取り出した
        st1 = r.stage("predictions/20261207.json", b'{"v":1}')
        self.assertEqual(safePush.safe_push(first, st1, ["predictions/20261207.json"], "p1", log=quiet)[0], 0)
        st2 = r.stage("predictions/20261207.json", b'{"v":2}')
        code, why, _ = safePush.safe_push(second, st2, ["predictions/20261207.json"], "p2", log=quiet)
        self.assertEqual(code, 10)
        self.assertIn("既にある", why)
        chk = r.clone("check")
        self.assertEqual(open(os.path.join(chk, "predictions/20261207.json")).read(), '{"v":1}')

    def test_push_race_retries_against_latest(self):
        """同時に push されたら、最新を取り直してガードを通し直す（-X theirs で黙って勝たない）"""
        r = Remote()
        a, b = r.clone("a"), r.clone("b")
        day = "results/20261207.json"
        base = results_json("20261207", [("02", "1R")])
        self.assertEqual(safePush.safe_push(a, r.stage(day, base), [day], "r1", log=quiet)[0], 0)
        # b は古い取り出しのまま、1R が無い版を作った → 最新と比べてキーが消えるので書かない
        code, why, _ = safePush.safe_push(b, r.stage(day, results_json("20261207", [("02", "2R")])), [day], "r2", log=quiet)
        self.assertEqual(code, 1)
        self.assertIn("02-1R", why)

    def test_record_append_survives_concurrent_writers(self):
        """記録（health/runs）は、2本が同時に足しても両方の行が残る"""
        r = Remote()
        a, b = r.clone("a"), r.clone("b")
        rel = "health/runs/20261207.jsonl"
        self.assertEqual(safePush.safe_push(a, r.stage("x", b"x"), [], "h1", appends={rel: '{"job":"a"}\n'}, log=quiet)[0], 0)
        self.assertEqual(safePush.safe_push(b, r.stage("x", b"x"), [], "h2", appends={rel: '{"job":"b"}\n'}, log=quiet)[0], 0)
        chk = r.clone("check")
        self.assertEqual(open(os.path.join(chk, rel)).read(), '{"job":"a"}\n{"job":"b"}\n')

    def test_record_append_with_autocrlf(self):
        """12/18〜12/20：PC（core.autocrlf=true）で、作業ツリーの CRLF を土台に足して A2 のガードに落ち、記録が載らなかった"""
        r = Remote()
        a, b = r.clone("a"), r.clone("b")
        git(["config", "core.autocrlf", "true"], b)
        rel = "health/runs/20261220.jsonl"
        self.assertEqual(safePush.safe_push(a, r.stage("x", b"x"), [], "h1", appends={rel: '{"job":"wf"}\n'}, log=quiet)[0], 0)
        code, why, _ = safePush.safe_push(b, r.stage("x", b"x"), [], "h2", appends={rel: '{"job":"pc"}\n'}, log=quiet)
        self.assertEqual(code, 0, why)
        chk = r.clone("check")
        self.assertEqual(open(os.path.join(chk, rel), "rb").read(), b'{"job":"wf"}\n{"job":"pc"}\n')

    def test_rejected_push_is_retried_on_latest(self):
        """fetch と push のあいだに別の便が push しても、取り直して両方の中身が残る（-X theirs で上書きしない）"""
        r = Remote()
        a, other = r.clone("a"), r.clone("other")
        rel = "health/runs/20261207.jsonl"
        real_git = safePush.git
        state = {"done": False}

        def racing_git(args, cwd, check=True):
            if args[0] == "push" and cwd == a and not state["done"]:
                state["done"] = True  # a の push の直前に、別の便が先に push する
                safePush.safe_push(other, r.stage("y", b"y"), [], "other", appends={rel: '{"job":"other"}\n'}, log=quiet)
            return real_git(args, cwd, check)

        safePush.git = racing_git
        try:
            code, why, _ = safePush.safe_push(a, r.stage("x", b"x"), [], "a", appends={rel: '{"job":"a"}\n'}, log=quiet)
        finally:
            safePush.git = real_git
        self.assertEqual((code, why), (0, "push した（2 回目）"))
        chk = r.clone("check")
        self.assertEqual(open(os.path.join(chk, rel)).read(), '{"job":"other"}\n{"job":"a"}\n')


class Test14Deadline(unittest.TestCase):
    def test_kansenki_watch_after_deadline(self):
        """事故14：結果も出走表もそろったのに、見張りの時刻までに記事が出ない → NG"""
        import datetime
        exp = [{"job": "kansenki-nighter", "by": "22:40", "since": "2026-12-01", "okSkip": ["開催なし"]}]
        now = datetime.datetime(2026, 12, 7, 22, 41, tzinfo=watchdog.JST)
        recs = [{"job": "kansenki-nighter", "status": "SKIP", "reason": "書ける場 2・書いた場 1"}]
        self.assertEqual(watchdog.check(exp, recs, now)[0][1], "NG")


class Test15Auth(unittest.TestCase):
    def test_auth_command_failure(self):
        """事故15：claude の認証切れ（1から4秒で rc=1・費用0）→ 起動前の確認コマンドで FAIL"""
        self.assertEqual(precheck.main(["--cmd", sys.executable + " -c \"import sys; sys.exit(1)\""]), 1)
        self.assertEqual(precheck.main(["--cmd", sys.executable + " -c \"pass\""]), 0)


class Test16Coverage(unittest.TestCase):
    def test_missing_venues_are_not_normal(self):
        """事故16：欠けた場を数えずに「正常 全8場 執筆済8」と記録した。掲載日の全対象場を分母にする"""
        targets = {"02", "05", "06", "07", "11", "13", "20", "21", "24", "03", "18"}
        written = {"02", "05", "11", "13", "21", "24", "03", "18"}
        missing = sorted(targets - written)
        self.assertEqual(missing, ["06", "07", "20"])
        rec = runRecord.normalize("kansenki-0時以降", "FAIL", reason="書けていない場: " + " ".join(missing))
        self.assertEqual(rec["status"], "FAIL")


class Test18NextRun(unittest.TestCase):
    def test_retry_only_when_next_run_exists(self):
        """事故18：「次の便で再試行」と書いたのに次の便が無かった（12/03 04:04）"""
        sched = ["18:40", "19:40", "20:40", "21:40", "22:40", "23:40", "25:00", "26:00", "27:00", "28:00"]
        self.assertEqual(nextRun.on_failure("28:04", sched), ("FAIL", "最後の便で失敗（次の便が無い）"))
        self.assertEqual(nextRun.on_failure("22:41", sched, deadline_hhmm="23:59"), ("SKIP", "次の便 23:40 で再試行"))
        self.assertEqual(nextRun.on_failure("23:41", sched, deadline_hhmm="23:59")[0], "FAIL")


class Test19Cutoff(unittest.TestCase):
    def test_cutoff_without_material_is_fail(self):
        """事故19：翌日の出走表が切り替わらず 02:30 で打ち切り → 「正常」ではなく FAIL"""
        rec = runRecord.normalize("kansenki-0時以降", "SKIP", reason="出走表CSVの開催日が切り替わらないまま締切で打ち切り")
        self.assertEqual(rec["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
