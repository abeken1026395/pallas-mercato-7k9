# -*- coding: utf-8 -*-
"""Phase 2：PC のタスクを、タスク専用 clone の taskRunner で動くように切り替える（2026-12-06）。

対象は TASKS に書いたタスクだけ（今は senshuCardKWeekly と dailyBfiles の2本）。ほかのタスクには触らない。
- 既存のタスクの設定（XML）を、切り替える前に --backup-dir に保存する（元に戻すときに使う）
- 新しい設定：conhost --headless で python を起動し、clone の scripts/lib/taskRunner.py --job <名前> を動かす
  起動は taskJobs.json の schedule の時刻（後の便は失敗したときの取り直し用。OK 済みなら SKIP）
  スリープから起こして動かす・起動しなかった回は次の起動で取り返す・二重に動かさない
- --apply が無ければ、作る XML を表示するだけ（タスクは変えない）
結果の最後の行が RESULT rc=…
"""
import argparse
import json
import os
import subprocess
import sys

CLONE = r"C:\Users\USER\boatraceTask1"
PY = r"C:\Users\USER\AppData\Local\Python\pythoncore-3.14-64\python.exe"
TASKS = {
    "senshuCardKWeekly": {"name": "boatrace-senshuCardKWeekly", "days": ["Monday"]},
    "dailyBfiles": {"name": "boatrace-dailyBfiles", "days": None},
}
WEEK = "<ScheduleByWeek><DaysOfWeek>%s</DaysOfWeek><WeeksInterval>1</WeeksInterval></ScheduleByWeek>"
DAY = "<ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay>"

XML = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>{desc}</Description></RegistrationInfo>
  <Triggers>
{triggers}  </Triggers>
  <Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <WakeToRun>true</WakeToRun>
    <ExecutionTimeLimit>PT3H</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>C:\\WINDOWS\\System32\\conhost.exe</Command>
      <Arguments>--headless "{py}" "{runner}" --job {job}</Arguments>
      <WorkingDirectory>{clone}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def build(job, spec, schedule):
    sched = WEEK % "".join("<%s />" % d for d in spec["days"]) if spec["days"] else DAY
    trig = "".join(
        "    <CalendarTrigger><StartBoundary>2026-12-07T%s:00</StartBoundary><Enabled>true</Enabled>%s</CalendarTrigger>\n"
        % (t, sched) for t in schedule)
    return XML.format(desc="SITENAMEJA %s（タスク専用 clone・taskRunner・2026-12-06 Phase 2）" % job, triggers=trig,
                      py=PY, runner=os.path.join(CLONE, "scripts", "lib", "taskRunner.py"), job=job, clone=CLONE)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--backup-dir", required=True)
    a = ap.parse_args(argv)
    cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib", "taskJobs.json"), encoding="utf-8"))
    os.makedirs(a.backup_dir, exist_ok=True)
    rc = 0
    for job, spec in TASKS.items():
        xml = build(job, spec, cfg["jobs"][job]["schedule"])
        newp = os.path.join(a.backup_dir, "%s_new.xml" % spec["name"])
        with open(newp, "wb") as f:
            f.write(xml.encode("utf-16"))
        print("== %s（起動 %s）" % (spec["name"], " ".join(cfg["jobs"][job]["schedule"])))
        if not a.apply:
            print(xml)
            continue
        q = subprocess.run(["schtasks", "/Query", "/TN", "\\" + spec["name"], "/XML"], capture_output=True)
        if q.returncode != 0:
            print("既存のタスクが読めない。切り替えない: %s" % q.stderr.decode("cp932", "replace").strip())
            rc = 1
            continue
        with open(os.path.join(a.backup_dir, "%s_before.xml" % spec["name"]), "wb") as f:
            f.write(q.stdout)
        c = subprocess.run(["schtasks", "/Create", "/TN", "\\" + spec["name"], "/XML", newp, "/F"], capture_output=True)
        print("create rc=%d %s %s" % (c.returncode, c.stdout.decode("cp932", "replace").strip(), c.stderr.decode("cp932", "replace").strip()))
        if c.returncode != 0:
            rc = 1
            continue
        v = subprocess.run(["schtasks", "/Query", "/TN", "\\" + spec["name"], "/V", "/FO", "LIST"], capture_output=True)
        print(v.stdout.decode("cp932", "replace"))
    print("RESULT rc=%d" % rc)
    return rc


if __name__ == "__main__":
    sys.exit(main())
