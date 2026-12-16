"""Run Stargate end to end on fixed tasks and judge each result with a hidden test.

Each task is a directory under eval/tasks/ holding:
  task.md    the prompt given to `stargate run`
  repo/      the files committed into a fresh Git repository before the run
  accept.py  the acceptance test, copied in only AFTER the run, at the run's commit,
             so no agent ever sees it. Exit 0 means the task was done.

Real agents are billable: every task is one full run with the effective config.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = Path(__file__).resolve().parent / "tasks"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _make_repo(fixture: Path, repo: Path) -> None:
    shutil.copytree(fixture, repo)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "eval@stargate.invalid")
    _git(repo, "config", "user.name", "stargate eval")
    _git(repo, "config", "commit.gpgsign", "false")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "fixture")


def _run_stargate(command: list[str], repo: Path, timeout: int) -> tuple[int | None, str]:
    env = {**os.environ, "PYTHONPATH": str(ROOT), "STARGATE_EVAL_WORK": str(repo.parent)}
    proc = subprocess.Popen(
        command, cwd=repo, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        env=env,
    )
    try:
        log, _ = proc.communicate(timeout=timeout)
        return proc.returncode, log
    except subprocess.TimeoutExpired:
        # SIGTERM, not SIGKILL: stargate turns it into killing every agent's process
        # group. A SIGKILL would leave billable agents running after the eval moved on.
        proc.terminate()
        try:
            log, _ = proc.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
            log, _ = proc.communicate()
        return None, f"timed out after {timeout}s\n{log}"


def _judge(task: Path, repo: Path, work: Path, result: dict) -> None:
    states = sorted((repo / ".stargate" / "runs").glob("*/state.json"))
    if not states:
        result["accept_output"] = "no run was recorded"
        return
    state = json.loads(states[-1].read_text())
    result.update(
        status=state.get("status"), tokens_used=state.get("tokens_used"),
        commit=state.get("commit"),
        review_passes=len(list(states[-1].parent.glob("review-*.md"))),
    )
    if not state.get("commit"):
        result["accept_output"] = "the run left no commit to judge"
        return

    # Judge the committed result, not the worktree: the commit is what a user gets.
    checkout = work / "accept"
    _git(repo, "worktree", "add", "-q", "--detach", str(checkout), state["commit"])
    shutil.copy(task / "accept.py", checkout / "accept.py")
    accept = subprocess.run(
        [sys.executable, "accept.py"], cwd=checkout, text=True, capture_output=True,
        timeout=120,
    )
    result["accepted"] = accept.returncode == 0
    result["accept_output"] = (accept.stdout + accept.stderr).strip()[-2000:]


def run_task(
    task: Path, work: Path, logs: Path, config: Path | None, timeout: int
) -> dict:
    repo = work / "repo"
    _make_repo(task / "repo", repo)
    if (task / "developer.patch").exists():
        # Outside the task directory, so a fault-injection developer reaches it, not accept.py.
        shutil.copy(task / "developer.patch", work / "developer.patch")
    command = [sys.executable, "-m", "stargate"]
    if config:
        command += ["--config", str(config)]
    command += ["run", (task / "task.md").read_text().strip()]
    started = time.monotonic()
    exit_code, log = _run_stargate(command, repo, timeout)
    seconds = round(time.monotonic() - started, 1)
    logs.mkdir(parents=True)
    (logs / "stargate.log").write_text(log)

    result = {
        "task": task.name, "exit_code": exit_code, "seconds": seconds,
        "status": None, "tokens_used": None, "review_passes": 0,
        "commit": None, "accepted": False, "accept_output": "", "workspace": str(work),
    }
    try:
        _judge(task, repo, work, result)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        # One task's broken judgment must not lose the other tasks' paid runs.
        result["accepted"] = False
        result["accept_output"] = f"judging failed: {exc!r}"
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, help="passed to stargate as --config")
    parser.add_argument("--tasks", type=Path, default=TASKS)
    parser.add_argument("--only", action="append", default=[], help="task name; repeatable")
    parser.add_argument("--out", type=Path, help="default: eval/results/<timestamp>")
    parser.add_argument("--timeout", type=int, default=1800, help="seconds per task")
    args = parser.parse_args(argv)

    tasks = sorted(p for p in args.tasks.iterdir() if (p / "task.md").is_file())
    if args.only:
        tasks = [t for t in tasks if t.name in args.only]
    if not tasks:
        parser.error("no tasks selected")
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = (args.out or Path(__file__).resolve().parent / "results" / stamp).resolve()
    out.mkdir(parents=True)
    config = args.config.resolve() if args.config else None
    # Run outside any checkout: agents load every ancestor CLAUDE.md/AGENTS.md, and
    # the hidden accept.py files must not be a few `../` away from the run.
    workspace = Path(tempfile.mkdtemp(prefix="stargate-eval-"))

    results = []
    for task in tasks:
        print(f"[eval] {task.name} ...", flush=True)
        result = run_task(
            task.resolve(), workspace / task.name, out / task.name, config, args.timeout
        )
        results.append(result)
        passed = sum(r["accepted"] for r in results)
        summary = {"passed": passed, "total": len(results), "results": results}
        # Written after every task, so an interrupted eval keeps the runs it paid for.
        (out / "results.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(
            f"[eval] {task.name}: {'PASS' if result['accepted'] else 'FAIL'} "
            f"status={result['status']} exit={result['exit_code']} "
            f"tokens={result['tokens_used']} reviews={result['review_passes']} "
            f"{result['seconds']}s",
            flush=True,
        )

    print(f"[eval] run repositories kept in {workspace}")
    print(f"[eval] {passed}/{len(results)} accepted; details in {out / 'results.json'}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
