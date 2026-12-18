# -*- coding: utf-8 -*-
"""Phase 3：失敗した run のログの自動保存（2026-12-19）。gh の代わりに小さな偽物で試す。"""
import os
import stat
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import writeHealthStatus as w  # noqa: E402

FAKE = """#!/bin/sh
if [ "$3" = "111" ]; then echo "step a"; echo "##[error]Process completed with exit code 1."; echo last; exit 0; fi
echo "not found" >&2; exit 1
"""


def runs(*ids):
    return {"取得": True, "一覧": [{"時刻": "12-18 04:40", "名前": "出走表", "url": "https://github.com/x/y/actions/runs/%s" % i} for i in ids]}


class TestFailedLogs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        gh = os.path.join(self.tmp.name, "gh")
        with open(gh, "w") as f:
            f.write(FAKE)
        os.chmod(gh, os.stat(gh).st_mode | stat.S_IEXEC)
        self.old = (w.GH_CANDIDATES, w.LOG_DIR)
        w.GH_CANDIDATES = (gh,)
        w.LOG_DIR = os.path.join(self.tmp.name, "logs")

    def tearDown(self):
        w.GH_CANDIDATES, w.LOG_DIR = self.old
        self.tmp.cleanup()

    def test_saves_error_lines_and_reports_failures(self):
        o = w.save_failed_logs(runs(111, 222))
        self.assertEqual(o["新規"], 1)
        self.assertEqual(len(o["取れない"]), 1)
        self.assertIn("222", o["取れない"][0])
        body = open(os.path.join(w.LOG_DIR, "111.log"), encoding="utf-8").read()
        self.assertIn("##[error]Process completed", body)

    def test_does_not_fetch_twice(self):
        w.save_failed_logs(runs(111))
        self.assertEqual(w.save_failed_logs(runs(111))["既存"], 1)

    def test_list_unavailable_is_not_silent(self):
        o = w.save_failed_logs({"取得": False})
        self.assertEqual(o["取れない"], ["Actions失敗の一覧が取れていない"])

    def test_no_gh_is_not_silent(self):
        w.GH_CANDIDATES = (os.path.join(self.tmp.name, "nothing"),)
        self.assertEqual(w.save_failed_logs(runs(111))["取れない"], ["gh が見つからない"])


if __name__ == "__main__":
    unittest.main()
