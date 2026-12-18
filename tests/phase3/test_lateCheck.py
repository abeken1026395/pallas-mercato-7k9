# -*- coding: utf-8 -*-
"""Phase 3：定時の遅れの見送り（2026-12-13）。12/12 に実際に起きた遅れを再現する。"""
import datetime
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts", "lib"))
import lateCheck  # noqa: E402

JST = lateCheck.JST


def t(s):
    return datetime.datetime.strptime(s, "%Y-%m-%dT%H:%M").replace(tzinfo=JST)


class TestLateCheck(unittest.TestCase):
    SLOTS = ["23:45", "02:15", "05:15"]
    WIN = "12:00-20:30"

    def test_deadline_afternoon_is_skip(self):
        """締切一覧：23:45 の定時が翌日 16:12 に動いた（run 48945719702）→ 見送り"""
        o = lateCheck.judge(t("2026-12-12T16:12"), self.SLOTS, None, "schedule", self.WIN, "翌日の出走表がまだ")
        self.assertEqual(o["skip"], "1")
        self.assertIn("翌日の出走表がまだ", o["reason"])

    def test_deadline_late_but_outside_window_runs(self):
        """締切一覧：7時間遅れて朝 07:02 に動いた回（12/6、成功していた）は止めない"""
        o = lateCheck.judge(t("2026-12-07T07:02"), self.SLOTS, None, "schedule", self.WIN, "")
        self.assertEqual(o["skip"], "0")
        o = lateCheck.judge(t("2026-12-03T21:39"), self.SLOTS, None, "schedule", self.WIN, "")
        self.assertEqual(o["skip"], "0")

    def test_liveweather_21h_late_is_skip(self):
        """実況天候：07:47 の定時が翌日 04:37 に動いた（run 49017195082）→ 見送り"""
        o = lateCheck.judge(t("2026-12-13T04:37"), ["07:47", "13:17", "18:17"], None, "schedule", "00:00-07:30", "展示前の時間帯")
        self.assertEqual(o["skip"], "1")
        self.assertEqual(o["slotDate"], "20261212")

    def test_liveweather_after_midnight_is_skip(self):
        """実況天候：18:17 の定時が 00:51 に動いた（run 50093640393、12/18 の0場の失敗）→ 見送り"""
        o = lateCheck.judge(t("2026-12-18T00:51"), ["07:47", "13:17", "18:17"], None, "schedule", "00:00-07:30", "展示前の時間帯")
        self.assertEqual(o["skip"], "1")

    def test_liveweather_late_in_evening_runs(self):
        """実況天候：18:17 の定時が 20:59 に動いた回（12/12、成功していた）は止めない"""
        o = lateCheck.judge(t("2026-12-12T20:59"), ["07:47", "13:17", "18:17"], None, "schedule", "00:00-07:30", "")
        self.assertEqual(o["skip"], "0")

    def test_max_late(self):
        o = lateCheck.judge(t("2026-12-13T13:40"), ["07:47", "13:17", "18:17"], 90, "schedule")
        self.assertEqual(o["skip"], "0")
        o = lateCheck.judge(t("2026-12-13T15:40"), ["07:47", "13:17", "18:17"], 90, "schedule")
        self.assertEqual(o["skip"], "1")

    def test_manual_run_is_never_skipped(self):
        o = lateCheck.judge(t("2026-12-12T16:12"), ["23:45"], 90, "workflow_dispatch")
        self.assertEqual(o["skip"], "0")


if __name__ == "__main__":
    unittest.main()
