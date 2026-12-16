"""The eval runner must judge the run's commit with a test the agents never saw."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import yaml

from tests.harness import ROOT, agent, write_config


def _task(tasks: Path, name: str, accept: str) -> None:
    (tasks / name / "repo").mkdir(parents=True)
    (tasks / name / "repo" / "app.py").write_text("x = 1\n")
    (tasks / name / "task.md").write_text("write ok into out.txt\n")
    (tasks / name / "accept.py").write_text(accept)


def test_eval_judges_the_commit_with_a_hidden_acceptance_test(root: Path) -> None:
    tasks = root / "tasks"
    check = "import pathlib, sys; sys.exit(pathlib.Path('out.txt').read_text() != {!r})\n"
    _task(tasks, "done", check.format("ok\n"))
    _task(tasks, "wrong", check.format("something else\n"))
    config = root / "agents.yaml"
    write_config(config, 'echo "VERDICT: APPROVED"', test_command="true")
    cfg = yaml.safe_load(config.read_text())
    # Seeing the acceptance test would let an agent overfit it: fail loudly if it leaks.
    cfg["agents"]["dev"]["command"] = agent(
        "test ! -e accept.py || exit 9; echo ok > out.txt; echo done"
    )
    config.write_text(yaml.safe_dump(cfg))

    out = root / "out"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "eval" / "run_eval.py"), "--config", str(config),
         "--tasks", str(tasks), "--out", str(out)],
        text=True, capture_output=True, env={**os.environ, "TMPDIR": str(root)},
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    summary = json.loads((out / "results.json").read_text())
    by_task = {r["task"]: r for r in summary["results"]}
    assert summary["passed"] == 1, summary
    assert by_task["done"]["accepted"] is True, by_task["done"]
    assert by_task["done"]["status"] == "approved", by_task["done"]
    assert by_task["done"]["commit"], by_task["done"]
    assert by_task["wrong"]["accepted"] is False, by_task["wrong"]
    # Agents load every ancestor CLAUDE.md: a run inside this checkout would read ours.
    workspace = Path(by_task["done"]["workspace"])
    assert ROOT not in workspace.parents, workspace
    assert (out / "done" / "stargate.log").is_file()


def test_eval_timeout_stops_the_agents_not_only_stargate(root: Path) -> None:
    # A SIGKILLed stargate cannot reap its agents, which keep spending after the eval
    # has moved on. The timeout must let stargate stop them.
    tasks = root / "tasks"
    _task(tasks, "slow", "raise SystemExit(1)\n")
    pidfile = root / "agent.pid"
    config = root / "agents.yaml"
    write_config(config, 'echo "VERDICT: APPROVED"', test_command="true")
    cfg = yaml.safe_load(config.read_text())
    cfg["agents"]["dev"]["command"] = agent(f"echo $$ > {pidfile}; exec sleep 120")
    config.write_text(yaml.safe_dump(cfg))

    out = root / "out"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "eval" / "run_eval.py"), "--config", str(config),
         "--tasks", str(tasks), "--out", str(out), "--timeout", "8"],
        text=True, capture_output=True, timeout=90, env={**os.environ, "TMPDIR": str(root)},
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    result = json.loads((out / "results.json").read_text())["results"][0]
    assert result["exit_code"] is None, result
    pid = int(pidfile.read_text())
    deadline = time.monotonic() + 15
    while _alive(pid) and time.monotonic() < deadline:
        time.sleep(0.2)
    assert not _alive(pid), f"agent {pid} outlived the eval"


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def test_fault_injection_developer_applies_the_patch_but_never_sees_accept(root: Path) -> None:
    # The fault-injection eval scripts the developer so only review and fix are
    # measured; its patch must reach the run while accept.py stays hidden.
    tasks = root / "tasks"
    accept = "import pathlib, sys; sys.exit('y = 2' not in pathlib.Path('app.py').read_text())\n"
    _task(tasks, "inject", accept)
    (tasks / "inject" / "developer.patch").write_text(
        "--- a/app.py\n+++ b/app.py\n@@ -1 +1,2 @@\n x = 1\n+y = 2\n"
    )
    config = root / "agents.yaml"
    write_config(config, 'echo "VERDICT: APPROVED"', test_command="true")
    cfg = yaml.safe_load(config.read_text())
    cfg["agents"]["dev"]["command"] = agent(
        'test ! -e "$STARGATE_EVAL_WORK/accept.py" || exit 9; '
        'git apply "$STARGATE_EVAL_WORK/developer.patch" && echo done'
    )
    config.write_text(yaml.safe_dump(cfg))

    out = root / "out"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "eval" / "run_eval.py"), "--config", str(config),
         "--tasks", str(tasks), "--out", str(out)],
        text=True, capture_output=True, env={**os.environ, "TMPDIR": str(root)},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    result = json.loads((out / "results.json").read_text())["results"][0]
    assert result["accepted"], result


def test_repeat_reports_how_often_a_task_passes_not_just_the_last_run(root: Path) -> None:
    # One run per task cannot tell a flaky task from a solid one; comparing configs
    # needs the pass rate over repetitions.
    tasks = root / "tasks"
    check = "import pathlib, sys; sys.exit(pathlib.Path('out.txt').read_text() != 'ok\\n')\n"
    _task(tasks, "flaky", check)
    counter = root / "count"
    config = root / "agents.yaml"
    write_config(config, 'echo "VERDICT: APPROVED"', test_command="true")
    cfg = yaml.safe_load(config.read_text())
    cfg["agents"]["dev"]["command"] = agent(
        f"echo x >> {counter}; "
        f'if [ "$(wc -l < {counter})" -eq 1 ]; then echo ok; else echo bad; fi > out.txt'
    )
    config.write_text(yaml.safe_dump(cfg))

    out = root / "out"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "eval" / "run_eval.py"), "--config", str(config),
         "--tasks", str(tasks), "--out", str(out), "--repeat", "2"],
        text=True, capture_output=True, env={**os.environ, "TMPDIR": str(root)},
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    summary = json.loads((out / "results.json").read_text())
    assert summary["complete"] is True, summary
    row = summary["tasks"]["flaky"]
    assert (row["accepted"], row["runs"]) == (1, 2), summary
    assert set(row["reviews"]) == {"min", "median", "max"}, row
    assert [r["accepted"] for r in summary["results"]] == [True, False], summary
    assert (out / "flaky.1" / "stargate.log").is_file()
    assert (out / "flaky.2" / "stargate.log").is_file()
    assert "flaky: 1/2 accepted" in proc.stdout, proc.stdout


def test_compare_reads_runs_so_older_results_still_compare(root: Path) -> None:
    # Deciding between configs means comparing against a baseline paid for earlier;
    # a summary field added since must not make that baseline unreadable.
    sys.path.insert(0, str(ROOT / "eval"))
    from compare import compare

    def run(task: str, accepted: bool, tokens: int, reviews: int) -> dict:
        return {"task": task, "accepted": accepted, "tokens_used": tokens,
                "review_passes": reviews, "seconds": 1.0}

    base = {"results": [run("csv", True, 23000, 2), run("csv", True, 54000, 3),
                        run("gone", True, 1, 1)]}
    candidate = {"results": [run("csv", False, 20000, 2), run("csv", True, 22000, 2)]}
    lines = compare(base, candidate)
    csv = next(line for line in lines if line.startswith("csv"))
    assert "2/2 -> 1/2" in csv and "2/2.5/3 -> 2/2.0/2" in csv, lines
    assert "38500.0 -> 21000.0" in csv, lines
    assert any(line.startswith("gone") and "only in base" in line for line in lines), lines


def test_task_flags_reach_stargate_run(root: Path) -> None:
    # Fan-out and other modes are switched on by `stargate run` flags; a task that
    # names one must actually run in that mode, not silently in the linear default.
    tasks = root / "tasks"
    _task(tasks, "flagged", "raise SystemExit(0)\n")
    (tasks / "flagged" / "flags").write_text("--no-commit\n")
    config = root / "agents.yaml"
    write_config(config, 'echo "VERDICT: APPROVED"', test_command="true")

    out = root / "out"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "eval" / "run_eval.py"), "--config", str(config),
         "--tasks", str(tasks), "--out", str(out)],
        text=True, capture_output=True, env={**os.environ, "TMPDIR": str(root)},
    )
    result = json.loads((out / "results.json").read_text())["results"][0]
    assert result["commit"] is None, result
    assert result["accept_output"] == "the run left no commit to judge", result
    assert proc.returncode == 1, proc.stdout + proc.stderr


def test_gate_fails_on_lost_acceptance_and_only_warns_on_cost(root: Path) -> None:
    # Before a release, a fault the reviewer used to catch and now misses is the
    # regression that matters; token cost is too noisy at three runs to block on.
    sys.path.insert(0, str(ROOT / "eval"))
    from compare import gate

    def run(task: str, accepted: bool, tokens: int) -> dict:
        return {"task": task, "accepted": accepted, "tokens_used": tokens,
                "review_passes": 2, "seconds": 1.0}

    base = {"results": [run("csv", True, 20000), run("csv", True, 20000),
                        run("ledger", True, 10000), run("gone", True, 1)]}
    candidate = {"complete": True, "results": [
        run("csv", True, 20000), run("csv", False, 20000), run("ledger", True, 30000)]}
    failures, warnings = gate(base, candidate)
    assert any(f.startswith("csv: accepted 1/2") for f in failures), failures
    assert any(f.startswith("gone:") for f in failures), failures
    assert not any(f.startswith("ledger") for f in failures), failures
    assert warnings == ["ledger: median tokens 30000 vs baseline 10000"], warnings

    # A gate run with another --repeat compares by rate: 3/3 holds a 2/2 baseline.
    more = {"complete": True, "results": [run("csv", True, 20000)] * 3 + [
        run("ledger", True, 10000), run("gone", True, 1)]}
    assert gate(base, more) == ([], []), gate(base, more)

    # A runner that crashed mid-way leaves good runs on disk; they must not pass.
    crashed = {**more, "complete": False}
    assert gate(base, crashed)[0] == ["the eval run did not finish; its results are partial"]


def test_baseline_promotion_refuses_runs_that_would_shrink_the_gate(root: Path) -> None:
    # The gate only checks the tasks in its baseline: promoting a crashed or narrower
    # run would silently stop gating the tasks it lacks, for every later release.
    sys.path.insert(0, str(ROOT / "eval"))
    from compare import promotion_error

    def run(task: str) -> dict:
        return {"task": task, "accepted": True, "tokens_used": 1, "review_passes": 2,
                "seconds": 1.0}

    base = {"results": [run("csv"), run("ledger")]}
    assert "did not finish" in promotion_error(base, {"results": [run("csv"), run("ledger")]})
    narrow = {"complete": True, "results": [run("csv")]}
    assert promotion_error(base, narrow) == "the run misses baseline tasks: ledger"
    wider = {"complete": True, "results": [run("csv"), run("ledger"), run("new")]}
    assert promotion_error(base, wider) is None

    baseline, candidate = root / "baseline.json", root / "candidate.json"
    baseline.write_text(json.dumps(base))
    candidate.write_text(json.dumps(narrow))
    proc = subprocess.run(
        [sys.executable, str(ROOT / "eval" / "compare.py"), "--promote", str(baseline),
         str(candidate)], text=True, capture_output=True,
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert json.loads(baseline.read_text()) == base, "a refused promotion must not write"
