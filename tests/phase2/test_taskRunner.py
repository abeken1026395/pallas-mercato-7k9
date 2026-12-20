# -*- coding: utf-8 -*-
"""Phase 2 のタスク専用 clone の再現テスト（2026-12-06）。

実行：python -m pytest tests/phase2 -q
小さな試験用リポジトリ（bare の origin と clone）で、taskRunner の流れを確かめる。
"""
import datetime
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts", "lib"))
sys.path.insert(0, os.path.join(ROOT, "tests", "phase1"))

import taskRunner  # noqa: E402
from test_anzensouchi import Remote, git  # noqa: E402

JST = taskRunner.JST
KEXTRA = "data/senshuCard/kExtra.csv"


def at(hhmm, day=7):
    h, m = map(int, hhmm.split(":"))
    return datetime.datetime(2026, 12, day, h, m, tzinfo=JST)


def seed_file(r, rel, data):
    d = r.clone("seed2_%d" % abs(hash(rel + str(len(data)))))
    p = os.path.join(d, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data)
    git(["add", rel], d)
    git(["commit", "-q", "-m", "seed"], d)
    git(["push", "-q", "origin", "HEAD:main"], d)


def job_cfg(script, outputs, schedule=("06:40", "09:40"), no_change="新しい日なし"):
    return {"common": {}, "jobs": {"t": {
        "schedule": list(schedule),
        "steps": [{"cmd": ["{PY}", "-c", script]}],
        "outputs": outputs,
        "noChangeReason": no_change,
        "message": "auto: test"}}}


def runs(r, day="20261207"):
    chk = r.clone("chk_%d" % len(os.listdir(r.tmp.name)))
    p = os.path.join(chk, "health", "runs", day + ".jsonl")
    if not os.path.isfile(p):
        return []
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def file_on_main(r, rel):
    chk = r.clone("chkf_%d" % len(os.listdir(r.tmp.name)))
    p = os.path.join(chk, rel)
    return open(p, "rb").read() if os.path.isfile(p) else None


APPEND = "open(r'%s','ab').write(b'2,b\\r\\n')" % KEXTRA.replace("/", os.sep)


class TestRunner(unittest.TestCase):
    def setUp(self):
        self.r = Remote()
        seed_file(self.r, KEXTRA, b"d,x\r\n1,a\r\n")
        self.clone = self.r.clone("task1")
        self.quiet = tempfile.mktemp(suffix=".log")

    def run_job(self, cfg, now):
        return taskRunner.Runner("t", cfg, self.clone, now=now, log=self.quiet).run()

    def test_ok_writes_and_records(self):
        """新しい行があれば、ガードを通して push し、OK を記録する"""
        st = self.run_job(job_cfg(APPEND, [{"path": KEXTRA, "fromRepo": True}]), at("06:40"))
        self.assertEqual(st, "OK")
        self.assertEqual(file_on_main(self.r, KEXTRA), b"d,x\r\n1,a\r\n2,b\r\n")
        self.assertEqual([x["status"] for x in runs(self.r)], ["OK"])

    def test_record_push_retries_and_logs_reason(self):
        """12/19：本体は済んだのに記録の push が1回落ち、理由もログに残らなかった。取り直して記録し、理由をログに書く"""
        calls = []
        real = taskRunner.runRecord.push_record

        def flaky(rec, repo=None):
            calls.append(rec["status"])
            if len(calls) == 1:
                print("記録の push に失敗: push が 3 回とも断られた", file=sys.stderr)
                return 2
            return real(rec, repo=repo)
        r = taskRunner.Runner("t", job_cfg(APPEND, [{"path": KEXTRA, "fromRepo": True}]), self.clone,
                              now=at("06:40"), log=self.quiet, push_record=flaky)
        r.sleep = lambda s: None
        self.assertEqual(r.run(), "OK")
        self.assertEqual(len(calls), 2)
        self.assertEqual([x["status"] for x in runs(self.r)], ["OK"])
        self.assertIn("3 回とも断られた", open(self.quiet, encoding="utf-8").read())

    def test_no_change_is_skip_with_reason(self):
        """何も変わらなければ SKIP（理由つき）。「何もしなかった成功」にしない"""
        st = self.run_job(job_cfg("pass", [{"path": KEXTRA, "fromRepo": True}]), at("06:40"))
        self.assertEqual(st, "SKIP")
        self.assertEqual(runs(self.r)[-1]["reason"], "新しい日なし")

    def test_already_ok_today_is_skip(self):
        """再試行の便は、その日に OK があれば書かずに SKIP"""
        cfg = job_cfg(APPEND, [{"path": KEXTRA, "fromRepo": True}])
        self.assertEqual(self.run_job(cfg, at("06:40")), "OK")
        self.assertEqual(self.run_job(cfg, at("09:40")), "SKIP")
        self.assertEqual(runs(self.r)[-1]["reason"], "本日分は OK 済み（先の便）")
        self.assertEqual(file_on_main(self.r, KEXTRA), b"d,x\r\n1,a\r\n2,b\r\n")

    def test_failure_retries_then_fails_on_last_run(self):
        """失敗：後の便があれば SKIP（次の便で再試行）、最後の便なら FAIL（事故18）"""
        cfg = job_cfg("import sys; sys.exit(3)", [{"path": KEXTRA, "fromRepo": True}])
        self.assertEqual(self.run_job(cfg, at("06:40")), "SKIP")
        self.assertEqual(runs(self.r)[-1]["reason"], "次の便 09:40 で再試行")
        self.assertEqual(self.run_job(cfg, at("09:40")), "FAIL")
        self.assertIn("最後の便で失敗", runs(self.r)[-1]["reason"])

    def test_guard_refusal_is_not_written(self):
        """生成物が既存より大きく減ったら書かない（ガード B）"""
        shrink = "open(r'%s','wb').write(b'd,x\\r\\n')" % KEXTRA.replace("/", os.sep)
        seed_file(self.r, KEXTRA, b"d,x\r\n" + b"".join(b"%d,a\r\n" % i for i in range(50)))
        st = self.run_job(job_cfg(shrink, [{"path": KEXTRA, "fromRepo": True}], schedule=("06:40",)), at("06:40"))
        self.assertEqual(st, "FAIL")
        self.assertEqual(file_on_main(self.r, KEXTRA).count(b"\r\n"), 51)

    def test_dirty_clone_does_not_stop_the_job(self):
        """事故17：clone に誰かの変更が残っていても、最新の main にそろえてから動く（何もせず終わらない）"""
        with open(os.path.join(self.clone, "README"), "w") as f:
            f.write("dirty\n")
        st = self.run_job(job_cfg(APPEND, [{"path": KEXTRA, "fromRepo": True}]), at("06:40"))
        self.assertEqual(st, "OK")

    def test_ignore_keys(self):
        """dailyBfiles：生成時刻だけが違うなら SKIP（選手データ変更なし）"""
        rel = "docs/data/rankHistory.json"
        seed_file(self.r, rel, json.dumps({"生成": "a", "選手": {"1": {"r": "A1"}}}, ensure_ascii=False).encode())
        out = "{STAGE}" + os.sep + rel.replace("/", os.sep)
        script = "import json,sys; json.dump({'生成':'b','選手':{'1':{'r':'A1'}}}, open(sys.argv[1],'w',encoding='utf-8'), ensure_ascii=False)"
        cfg = {"common": {}, "jobs": {"t": {"schedule": ["06:40"], "steps": [{"cmd": ["{PY}", "-c", script, out]}],
                                          "outputs": [{"path": rel, "ignoreKeys": ["生成"]}],
                                          "noChangeReason": "選手データ変更なし", "message": "auto: t"}}}
        self.assertEqual(self.run_job(cfg, at("06:40")), "SKIP")
        self.assertEqual(runs(self.r)[-1]["reason"], "選手データ変更なし")

    def test_reloads_config_from_main(self):
        """12/10：main で設定を直しても起動時の古い設定で動き、直しが1便遅れた。main にそろえたあと読み直す"""
        good = job_cfg(APPEND, [{"path": KEXTRA, "fromRepo": True}], schedule=("06:40",))
        seed_file(self.r, "cfg/jobs.json", json.dumps(good).encode())
        old = job_cfg("import sys; sys.exit(3)", [{"path": KEXTRA, "fromRepo": True}], schedule=("06:40",))
        r = taskRunner.Runner("t", old, self.clone, now=at("06:40"), log=self.quiet, cfg_rel="cfg/jobs.json")
        self.assertEqual(r.run(), "OK")
        self.assertEqual(file_on_main(self.r, KEXTRA), b"d,x\r\n1,a\r\n2,b\r\n")

    def test_job_missing_on_main_fails(self):
        """main の設定から job が消えていたら、古い設定で動かずに FAIL"""
        seed_file(self.r, "cfg/jobs.json", json.dumps({"common": {}, "jobs": {}}).encode())
        old = job_cfg(APPEND, [{"path": KEXTRA, "fromRepo": True}], schedule=("06:40",))
        r = taskRunner.Runner("t", old, self.clone, now=at("06:40"), log=self.quiet, cfg_rel="cfg/jobs.json")
        self.assertEqual(r.run(), "FAIL")
        self.assertIn("job t が無い", runs(self.r)[-1]["reason"])
        self.assertEqual(file_on_main(self.r, KEXTRA), b"d,x\r\n1,a\r\n")

    def _reexec_runner(self, child_src):
        """main に scripts/lib/taskRunner.py（子の代わり）を置き、起動時の版が古いことにした Runner を返す"""
        seed_file(self.r, "scripts/lib/taskRunner.py", child_src.encode())
        cfg = job_cfg(APPEND, [{"path": KEXTRA, "fromRepo": True}], schedule=("06:40",))
        r = taskRunner.Runner("t", cfg, self.clone, now=at("06:40"), log=self.quiet)
        r.self_dir = os.path.join(self.clone, "scripts", "lib")
        r.started_digest = "起動時の古い版"
        r.argv = ["--job", "t"]
        return r

    def test_reexec_with_main_version(self):
        """12/20：プログラムの直しを merge しても、起動時の版で動いて1便遅れた。main の版で起動し直し、子の結果を返す"""
        child = ("import os, sys\n"
                 "assert os.environ['DZ_REEXEC'] == '1' and os.environ['DZ_LOCK_HELD'] == '1'\n"
                 "assert sys.argv[1:] == ['--job', 't']\n"
                 "open(os.environ['DZ_REEXEC_DONE'], 'w', encoding='utf-8').write('OK')\n")
        r = self._reexec_runner(child)
        self.assertEqual(r.run(), "OK")
        self.assertEqual(runs(self.r), [])  # 記録は子が書く。親は書かない
        self.assertEqual(file_on_main(self.r, KEXTRA), b"d,x\r\n1,a\r\n")  # 親は古い版の手順を動かさない

    def test_reexec_child_without_record_fails(self):
        """起動し直した版が記録を残さず落ちたら、親が FAIL を書く（黙って終わらない）"""
        r = self._reexec_runner("import sys\nsys.exit(1)\n")
        self.assertEqual(r.run(), "FAIL")
        self.assertIn("記録を残さず終わった（終了コード 1）", runs(self.r)[-1]["reason"])

    def test_no_reexec_loop_in_child(self):
        """起動し直した子では、もう一度起動し直さない"""
        r = self._reexec_runner("import sys\nsys.exit(1)\n")
        os.environ["DZ_REEXEC"] = "1"
        try:
            self.assertFalse(r.needs_reexec())
        finally:
            del os.environ["DZ_REEXEC"]

    def test_same_version_does_not_reexec(self):
        """プログラムが起動時の版と同じなら、起動し直さずそのまま動く"""
        r = self._reexec_runner("import sys\nsys.exit(1)\n")
        git(["fetch", "-q", "origin", "main"], self.clone)
        git(["checkout", "-q", "--force", "-B", "task-work", "origin/main"], self.clone)
        r.started_digest = taskRunner.lib_digest(r.self_dir)
        self.assertEqual(r.run(), "OK")
        self.assertEqual(runs(self.r)[-1]["status"], "OK")


class TestLock(unittest.TestCase):
    def test_second_job_waits_instead_of_colliding(self):
        """事故11：同じ時刻に2本が動いても、ロックで1本ずつになる（片方が止まって終わらない）"""
        d = tempfile.mkdtemp()
        lock = os.path.join(d, "clone.lock")
        order = []

        def worker(name, hold):
            with taskRunner.Lock(lock, 1, lambda m: None):
                order.append(name + ":in")
                threading.Event().wait(hold)
                order.append(name + ":out")
        a = threading.Thread(target=worker, args=("a", 0.5))
        a.start()
        threading.Event().wait(0.1)
        orig_sleep = taskRunner.time.sleep
        taskRunner.time.sleep = lambda s: orig_sleep(0.05)
        try:
            b = threading.Thread(target=worker, args=("b", 0))
            b.start()
            a.join()
            b.join()
        finally:
            taskRunner.time.sleep = orig_sleep
        self.assertEqual(order, ["a:in", "a:out", "b:in", "b:out"])

    def test_lock_timeout_raises(self):
        d = tempfile.mkdtemp()
        lock = os.path.join(d, "clone.lock")
        open(lock, "w").write("1")
        with self.assertRaises(TimeoutError):
            with taskRunner.Lock(lock, 0, lambda m: None):
                pass


class TestConfig(unittest.TestCase):
    def test_jobs_config_shape(self):
        cfg = json.load(open(os.path.join(ROOT, "scripts", "lib", "taskJobs.json"), encoding="utf-8"))
        for name in ("senshuCardKWeekly", "dailyBfiles"):
            j = cfg["jobs"][name]
            self.assertTrue(j["schedule"] and j["steps"] and j["outputs"] and j["noChangeReason"] and j["message"])
        exp = json.load(open(os.path.join(ROOT, "scripts", "lib", "expectedJobs.json"), encoding="utf-8"))["jobs"]
        names = {e["job"]: e for e in exp}
        self.assertIn("本日分は OK 済み", names["dailyBfiles"]["okSkip"])
        self.assertIn(cfg["jobs"]["dailyBfiles"]["noChangeReason"], names["dailyBfiles"]["okSkip"])
        self.assertIn(cfg["jobs"]["senshuCardKWeekly"]["noChangeReason"], names["senshuCardKWeekly"]["okSkip"])


if __name__ == "__main__":
    unittest.main()
