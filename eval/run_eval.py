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


def run_task(task: Path, work: Path, config: Path | None, timeout: int) -> dict:
    repo = work / task.name / "repo"
    _make_repo(task / "repo", repo)
    command = [sys.executable, "-m", "stargate"]
    if config:
        command += ["--config", str(config)]
    command += ["run", (task / "task.md").read_text().strip()]
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    started = time.monotonic()
    try:
        proc = subprocess.run(
            command, cwd=repo, text=True, capture_output=True, env=env, timeout=timeout
        )
        exit_code, log = proc.returncode, proc.stdout + proc.stderr
    except subprocess.TimeoutExpired as exc:
        exit_code, log = None, f"timed out after {timeout}s\n{exc.stdout or ''}"
    seconds = round(time.monotonic() - started, 1)
    (work / task.name / "stargate.log").write_text(log if isinstance(log, str) else "")

    result = {
        "task": task.name, "exit_code": exit_code, "seconds": seconds,
        "status": None, "tokens_used": None, "review_passes": 0,
        "commit": None, "accepted": False, "accept_output": "",
    }
    states = sorted((repo / ".stargate" / "runs").glob("*/state.json"))
    if not states:
        result["accept_output"] = "no run was recorded"
        return result
    state = json.loads(states[-1].read_text())
    result.update(
        status=state.get("status"), tokens_used=state.get("tokens_used"),
        commit=state.get("commit"),
        review_passes=len(list(states[-1].parent.glob("review-*.md"))),
    )
    if not state.get("commit"):
        result["accept_output"] = "the run left no commit to judge"
        return result

    # Judge the committed result, not the worktree: the commit is what a user gets.
    checkout = work / task.name / "accept"
    _git(repo, "worktree", "add", "-q", "--detach", str(checkout), state["commit"])
    shutil.copy(task / "accept.py", checkout / "accept.py")
    accept = subprocess.run(
        [sys.executable, "accept.py"], cwd=checkout, text=True, capture_output=True,
        timeout=120,
    )
    result["accepted"] = accept.returncode == 0
    result["accept_output"] = (accept.stdout + accept.stderr).strip()[-2000:]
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

    results = []
    for task in tasks:
        print(f"[eval] {task.name} ...", flush=True)
        result = run_task(task.resolve(), out, config, args.timeout)
        results.append(result)
        print(
            f"[eval] {task.name}: {'PASS' if result['accepted'] else 'FAIL'} "
            f"status={result['status']} exit={result['exit_code']} "
            f"tokens={result['tokens_used']} reviews={result['review_passes']} "
            f"{result['seconds']}s",
            flush=True,
        )

    passed = sum(r["accepted"] for r in results)
    summary = {"passed": passed, "total": len(results), "results": results}
    (out / "results.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"[eval] {passed}/{len(results)} accepted; details in {out / 'results.json'}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
