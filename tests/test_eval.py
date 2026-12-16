"""The eval runner must judge the run's commit with a test the agents never saw."""

import json
import subprocess
import sys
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
        text=True, capture_output=True,
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    summary = json.loads((out / "results.json").read_text())
    by_task = {r["task"]: r for r in summary["results"]}
    assert summary["passed"] == 1, summary
    assert by_task["done"]["accepted"] is True, by_task["done"]
    assert by_task["done"]["status"] == "approved", by_task["done"]
    assert by_task["done"]["commit"], by_task["done"]
    assert by_task["wrong"]["accepted"] is False, by_task["wrong"]
