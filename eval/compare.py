"""Compare two eval results.json files task by task.

    python eval/compare.py eval/results/<base>/results.json eval/results/<candidate>/results.json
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


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    base, candidate = (json.loads(Path(path).read_text()) for path in argv)
    print("\n".join(compare(base, candidate)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
