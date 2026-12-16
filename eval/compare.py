"""Compare two eval results.json files task by task.

    python eval/compare.py eval/results/<base>/results.json eval/results/<candidate>/results.json
    python eval/compare.py --gate eval/baseline.json eval/results/<candidate>/results.json
    python eval/compare.py --promote eval/baseline.json eval/results/<candidate>/results.json
"""

import json
import sys
from pathlib import Path

from run_eval import aggregate


def compare(base: dict, candidate: dict) -> list[str]:
    # Re-aggregated from the runs, so results written before a summary field existed compare too.
    base, candidate = aggregate(base["results"]), aggregate(candidate["results"])
    lines = [f"{'task':<16} {'accepted':>11} {'reviews min/med/max':>23} {'tokens median':>21}"]
    for name in sorted(set(base) | set(candidate)):
        a, b = base.get(name), candidate.get(name)
        if a is None or b is None:
            lines.append(f"{name:<16} only in {'candidate' if a is None else 'base'}")
            continue

        def spread(row: dict) -> str:
            return "/".join(str(row["reviews"][k]) for k in ("min", "median", "max"))

        lines.append(
            f"{name:<16} {a['accepted']}/{a['runs']} -> {b['accepted']}/{b['runs']}"
            f" {spread(a):>9} -> {spread(b):<9}"
            f" {a['tokens']['median']} -> {b['tokens']['median']}"
        )
    return lines


# Tokens are only warned about: at three runs, a bimodal task moves its median this much.
TOKEN_WARNING = 1.25


def gate(base: dict, candidate: dict) -> tuple[list[str], list[str]]:
    """Release gate: failures for a task that lost accepted runs, warnings for cost."""
    failures, warnings = [], []
    if not candidate.get("complete"):
        failures.append("the eval run did not finish; its results are partial")
    base, candidate = aggregate(base["results"]), aggregate(candidate["results"])
    for name, a in sorted(base.items()):
        b = candidate.get(name)
        if b is None:
            failures.append(f"{name}: in the baseline but not run")
            continue
        # Rates, not counts, so a gate run with another --repeat still compares.
        if b["accepted"] / b["runs"] < a["accepted"] / a["runs"]:
            failures.append(
                f"{name}: accepted {b['accepted']}/{b['runs']}, "
                f"baseline {a['accepted']}/{a['runs']}"
            )
        before, after = a["tokens"]["median"], b["tokens"]["median"]
        if before and after and after > before * TOKEN_WARNING:
            warnings.append(f"{name}: median tokens {after} vs baseline {before}")
    return failures, warnings


def promotion_error(base: dict, candidate: dict) -> str | None:
    """Why the candidate must not become the baseline, or None."""
    if not candidate.get("complete"):
        return "the run did not finish; its results are partial"
    # The gate only checks tasks in the baseline: a narrower one would drop coverage for good.
    missing = {r["task"] for r in base["results"]} - {r["task"] for r in candidate["results"]}
    if missing:
        return f"the run misses baseline tasks: {', '.join(sorted(missing))}"
    return None


def main(argv: list[str]) -> int:
    mode = argv[0] if argv[:1] in (["--gate"], ["--promote"]) else None
    paths = argv[1:] if mode else argv
    if len(paths) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    base, candidate = (json.loads(Path(path).read_text()) for path in paths)
    if mode == "--promote":
        error = promotion_error(base, candidate)
        if error:
            print(f"[baseline] not promoting {paths[1]}: {error}", file=sys.stderr)
            return 1
        Path(paths[0]).write_text(Path(paths[1]).read_text())
        print(f"[baseline] {paths[0]} <- {paths[1]}")
        return 0
    print("\n".join(compare(base, candidate)))
    if mode != "--gate":
        return 0
    failures, warnings = gate(base, candidate)
    for line in warnings:
        print(f"[gate] warning: {line}")
    for line in failures:
        print(f"[gate] FAIL: {line}")
    print(f"[gate] {'FAILED' if failures else 'passed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
