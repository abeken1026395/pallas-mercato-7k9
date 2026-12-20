# -*- coding: utf-8 -*-
"""PC のタスクを、タスク専用 clone で1本ずつ動かす（2026-12-06 Phase 2）。

なぜ：Code の作業フォルダ（C:\\Users\\USER\\boatrace）を2本以上のタスクが同時に使い、
      pull が衝突して黙って止まった（事故11・月曜 06:40）。別ブランチ・作業ツリーの汚れで
      何もせず終わる回もあった（事故9・12・17）。

流れ（job は taskJobs.json に書く）
  1. ロック：同じ clone を使うタスクは1本ずつ。先の便が動いていれば待つ（最大 lockWaitMin 分）。待ちきれなければ FAIL
  2. その日に OK の記録が既にあれば、SKIP（本日分は OK 済み）。再試行の便が二重に書かないため
  3. git fetch → clone を origin/main にそろえる（この clone は人が使わないので、そろえても誰の作業も消えない）
     そろえた結果、scripts/lib のプログラムが起動時に読み込んだ版と違えば、main の版で自分を起動し直す
     （ロックは親が持ったまま。子が記録を書く。12/20：直しを merge しても1便遅れて効いていた穴）
  4. job の手順を順に動かす。生成物は一時フォルダ（stage）に集める
  5. 生成物が最新の main と同じ（比べない欄 ignoreKeys を除く）なら SKIP（noChangeReason）
  6. safePush で、最新の main と比べるガードを通してから push
  7. 結果を health/runs に記録して push（runRecord）
失敗したら：その日の後の便があれば「次の便 HH:MM で再試行」（SKIP）、最後の便なら FAIL（nextRun）。
ログは clone の外（logDir）に書く。clone の中には何も残さない。

使い方：python scripts/lib/taskRunner.py --job dailyBfiles [--config scripts/lib/taskJobs.json] [--now HH:MM]
終了コード：OK・SKIP は 0、FAIL は 1
"""
import argparse
import contextlib
import datetime
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nextRun  # noqa: E402
import runRecord  # noqa: E402
import safePush  # noqa: E402

JST = datetime.timezone(datetime.timedelta(hours=9))
CONFIG = os.path.join(HERE, "taskJobs.json")


def lib_digest(lib_dir):
    """scripts/lib の .py をまとめたハッシュ。起動時の版と main の版を比べるのに使う。"""
    h = hashlib.sha256()
    for name in sorted(os.listdir(lib_dir)) if os.path.isdir(lib_dir) else []:
        if name.endswith(".py"):
            h.update(name.encode("utf-8") + b"\0")
            with open(os.path.join(lib_dir, name), "rb") as f:
                h.update(f.read() + b"\0")
    return h.hexdigest()


STARTUP_DIGEST = lib_digest(HERE)  # この版のプログラムを読み込んだ時点の中身


class StepError(Exception):
    pass


class Runner:
    def __init__(self, job, cfg, repo, now=None, log=None, push_record=None, cfg_rel=None):
        self.name = job
        self.cfg_rel = cfg_rel  # 設定が clone の中にあれば、main にそろえたあと読み直す（12/10 の打ち切り延長が1便遅れた穴）
        self.job = cfg["jobs"][job]
        self.common = cfg.get("common", {})
        self.repo = repo
        self.fixed_now = now is not None  # 試験で時刻を決めたときは、記録の終了時刻もその時刻にする
        self.now = now or datetime.datetime.now(JST)
        self.logf = log
        self.push_record = push_record or runRecord.push_record
        self.start = self.now.isoformat(timespec="seconds")
        self.sleep = time.sleep  # 試験では差し替える
        self.record_tries = 3    # 記録の push を取り直す回数（12/19：本体は済んだのに記録の push だけ落ち、31分の本体を 09:40 にやり直すことになった）
        self.record_wait = 60    # 取り直しの間の秒数
        self.argv = []                          # 起動し直すときに渡す引数（main が入れる）
        self.self_dir = HERE                    # いま動いているプログラムの場所
        self.started_digest = STARTUP_DIGEST    # 起動時に読み込んだプログラムの中身

    # ---- 小道具 ----
    def log(self, msg):
        line = "[%s] %s" % (datetime.datetime.now(JST).strftime("%Y-%m-%d %H:%M:%S"), msg)
        if self.logf:
            with open(self.logf, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        print(line)

    def fill(self, s, stage):
        today = self.now.date()
        lb = int(self.job.get("lookbackDays", 0))
        vals = {
            "PY": sys.executable,
            "REPO": self.repo,
            "STAGE": stage,
            "START": (today - datetime.timedelta(days=lb)).strftime("%Y%m%d"),
            "END": (today - datetime.timedelta(days=1)).strftime("%Y%m%d"),
        }
        vals.update(self.common.get("paths", {}))
        for k, v in vals.items():
            s = s.replace("{%s}" % k, v)
        return s

    def record(self, status, count=None, reason="", extra=None):
        end = self.now.isoformat(timespec="seconds") if self.fixed_now else None
        rec = runRecord.normalize(self.name, status, count=count, reason=reason,
                                  target=self.now.strftime("%Y%m%d"), start=self.start, end=end, extra=extra)
        for i in range(1, self.record_tries + 1):
            # push の理由は標準エラーに出るが、タスクのログには残らない（12/19 は rc=2 だけで理由が消えた）。拾ってログに書く。
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                code = self.push_record(rec, repo=self.repo)
            self.log("記録: %s %s 件数=%s 理由=%s（記録の push rc=%s・%d回目）" % (
                rec["status"], self.name, count, rec["reason"] or "-", code, i))
            if code in (0, 1):
                return rec["status"]
            for line in buf.getvalue().strip().splitlines()[-8:]:
                self.log("  記録の push の出力: " + line)
            if i < self.record_tries:
                self.sleep(self.record_wait)
        raise StepError("記録の push に %d 回失敗" % self.record_tries)

    def already_ok_today(self):
        day = self.now.strftime("%Y%m%d")
        p = os.path.join(self.repo, "health", "runs", day + ".jsonl")
        if not os.path.isfile(p):
            return False
        with open(p, encoding="utf-8") as f:
            recs = [json.loads(l) for l in f if l.strip()]
        return any(r.get("job") == self.name and r.get("status") == "OK" for r in recs)

    def reload_config(self):
        """clone を main にそろえたあと、main の設定で job を読み直す。job が消えていれば止める。"""
        if not self.cfg_rel:
            return
        with open(os.path.join(self.repo, self.cfg_rel), encoding="utf-8") as f:
            cfg = json.load(f)
        if self.name not in cfg.get("jobs", {}):
            raise RuntimeError("main の設定 %s に job %s が無い" % (self.cfg_rel, self.name))
        if cfg["jobs"][self.name] != self.job or cfg.get("common", {}) != self.common:
            self.log("main の設定が起動時と違うので、main の設定で動く")
        self.job = cfg["jobs"][self.name]
        self.common = cfg.get("common", {})

    def needs_reexec(self):
        """main にそろえた clone のプログラムが、いま動いている版と違うか。起動し直した子では見ない（輪にならないため）。"""
        if os.environ.get("DZ_REEXEC") == "1":
            return False
        lib = os.path.join(self.repo, "scripts", "lib")
        if not os.path.isdir(lib) or os.path.normcase(os.path.abspath(lib)) != os.path.normcase(os.path.abspath(self.self_dir)):
            return False
        return lib_digest(lib) != self.started_digest

    def reexec(self):
        """main の版のプログラムで、同じ引数のまま起動し直す。記録は子が書く。子が記録を残さず終わったら FAIL を書く。"""
        self.log("プログラムが起動時の版と違うので、main の版で起動し直す")
        fd, done = tempfile.mkstemp(prefix="dzreexec_", suffix=".txt")
        os.close(fd)
        os.remove(done)
        env = dict(os.environ, DZ_REEXEC="1", DZ_LOCK_HELD="1", DZ_REEXEC_DONE=done)
        script = os.path.join(self.repo, "scripts", "lib", "taskRunner.py")
        p = subprocess.run([sys.executable, script] + list(self.argv), cwd=self.repo, env=env)
        if os.path.isfile(done):
            with open(done, encoding="utf-8") as f:
                st = f.read().strip()
            os.remove(done)
            self.log("起動し直した版が終わった: %s（終了コード %d）" % (st, p.returncode))
            return st
        return self.record("FAIL", reason="起動し直した main の版が記録を残さず終わった（終了コード %d）" % p.returncode)

    # ---- 手順 ----
    def run_steps(self, stage):
        for st in self.job["steps"]:
            cmd = [self.fill(c, stage) for c in st["cmd"]]
            env = dict(os.environ)
            for k, v in st.get("env", {}).items():
                env[k] = self.fill(v, stage)
            env.setdefault("PYTHONIOENCODING", "utf-8")
            self.log("手順: %s" % " ".join(os.path.basename(c) if os.path.isabs(c) else c for c in cmd))
            p = subprocess.run(cmd, cwd=self.fill(st.get("cwd", "{REPO}"), stage), env=env, capture_output=True,
                               timeout=int(st.get("timeoutMin", 30)) * 60)
            out = (p.stdout + p.stderr).decode("utf-8", "replace").strip()
            if out:
                self.log("  出力（末尾）: " + " / ".join(out.splitlines()[-5:])[:600])
            if p.returncode != 0:
                if st.get("partialOk"):
                    self.log("  rc=%d（取れない日があっても続ける手順。欠けた日は次回に取り直す）" % p.returncode)
                    continue
                raise StepError("%s が rc=%d で失敗" % (os.path.basename(cmd[1] if len(cmd) > 1 else cmd[0]), p.returncode))

    def collect(self, stage):
        """出力を stage に集める。fromRepo の出力は clone から写す。"""
        for o in self.job["outputs"]:
            dst = os.path.join(stage, o["path"])
            if o.get("fromRepo"):
                src = os.path.join(self.repo, o["path"])
                if not os.path.isfile(src):
                    raise StepError("出力が無い: %s" % o["path"])
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)
            elif not os.path.isfile(dst):
                raise StepError("出力が無い: %s" % o["path"])

    def same_as_main(self, stage):
        """全部の出力が、最新の main と（ignoreKeys を除いて）同じなら True。"""
        for o in self.job["outputs"]:
            new = open(os.path.join(stage, o["path"]), "rb").read()
            p = subprocess.run([safePush.GIT, "show", "origin/main:" + o["path"]], cwd=self.repo, capture_output=True)
            if p.returncode != 0:
                return False
            old = p.stdout
            if o.get("ignoreKeys"):
                a, b = json.loads(old.decode("utf-8")), json.loads(new.decode("utf-8"))
                for k in o["ignoreKeys"]:
                    a.pop(k, None)
                    b.pop(k, None)
                if a != b:
                    return False
            elif old != new:
                return False
        return True

    def fail_or_retry(self, why):
        sched = self.job.get("schedule", [])
        st, msg = nextRun.on_failure(self.now.strftime("%H:%M"), sched)
        if st == "SKIP":
            return self.record("SKIP", reason=msg, extra={"cause": why})
        return self.record("FAIL", reason="%s（%s）" % (msg, why))

    def run(self):
        if self.already_ok_today():
            return self.record("SKIP", reason="本日分は OK 済み（先の便）")
        stage = tempfile.mkdtemp(prefix="dzstage_")
        try:
            safePush.git(["fetch", "origin", "main"], self.repo)
            safePush.git(["checkout", "-q", "--force", "-B", "task-work", "origin/main"], self.repo)
            if self.needs_reexec():
                return self.reexec()
            self.reload_config()
            if self.already_ok_today():
                return self.record("SKIP", reason="本日分は OK 済み（先の便）")
            for o in self.job["outputs"]:
                os.makedirs(os.path.dirname(os.path.join(stage, o["path"])), exist_ok=True)
            self.run_steps(stage)
            self.collect(stage)
            if self.same_as_main(stage):
                return self.record("SKIP", reason=self.job["noChangeReason"])
            paths = [o["path"] for o in self.job["outputs"]]
            code, why, done = safePush.safe_push(self.repo, stage, paths, self.job["message"], log=self.log)
            if code == 0:
                return self.record("OK", count=len(done), reason="", extra={"files": done})
            if code == 10:
                return self.record("SKIP", reason=self.job["noChangeReason"] + "（" + why + "）")
            return self.fail_or_retry(why)
        except (StepError, RuntimeError, subprocess.TimeoutExpired) as e:
            self.log("失敗: %s" % e)
            return self.fail_or_retry(str(e)[:300])
        finally:
            shutil.rmtree(stage, ignore_errors=False)


class Lock:
    """同じ clone を使うタスクを1本ずつにする。先の便が動いていれば待つ。"""

    def __init__(self, path, wait_min, log):
        self.path, self.wait, self.log = path, wait_min, log

    def __enter__(self):
        t0 = time.time()
        while True:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                return self
            except FileExistsError:
                age = time.time() - os.path.getmtime(self.path)
                if age > 6 * 3600:
                    self.log("6時間より古いロックは前の便の異常終了の残り。取り直す")
                    os.replace(self.path, self.path + ".stale")
                    continue
                if time.time() - t0 > self.wait * 60:
                    raise TimeoutError("先の便のロックが %d 分たっても外れない" % self.wait)
                time.sleep(20)

    def __exit__(self, *a):
        os.remove(self.path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--config", default=CONFIG)
    ap.add_argument("--now", help="試験用 YYYY-MM-DDTHH:MM（JST）")
    a = ap.parse_args(argv)
    with open(a.config, encoding="utf-8") as f:
        cfg = json.load(f)
    common = cfg.get("common", {})
    repo = os.path.abspath(os.path.join(HERE, "..", ".."))
    for k, v in common.get("gitEnv", {}).items():
        os.environ.setdefault(k, v)
    now = datetime.datetime.strptime(a.now, "%Y-%m-%dT%H:%M").replace(tzinfo=JST) if a.now else None
    logdir = common.get("logDir") or tempfile.gettempdir()
    os.makedirs(logdir, exist_ok=True)
    logf = os.path.join(logdir, "%s_%s.log" % (a.job, datetime.datetime.now(JST).strftime("%Y%m%d")))
    cfg_abs = os.path.abspath(a.config)
    cfg_rel = os.path.relpath(cfg_abs, repo) if cfg_abs.startswith(repo + os.sep) else None
    r = Runner(a.job, cfg, repo, now=now, log=logf, cfg_rel=cfg_rel)
    r.argv = list(sys.argv[1:] if argv is None else argv)
    lock = common.get("lockFile") or (repo.rstrip("\\/") + ".lock")
    try:
        # 起動し直した子は、親が持っているロックの中で動く
        held = os.environ.get("DZ_LOCK_HELD") == "1"
        with (contextlib.nullcontext() if held else Lock(lock, int(common.get("lockWaitMin", 60)), r.log)):
            st = r.run()
    except TimeoutError as e:
        st = r.record("FAIL", reason=str(e))
    done = os.environ.get("DZ_REEXEC_DONE")
    if done:
        with open(done, "w", encoding="utf-8") as f:
            f.write(st)
    return 1 if st == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
