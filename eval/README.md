# Eval

Runs `stargate run` end to end on fixed tasks and judges each result with a hidden
acceptance test. **Each task is one real, billable run** with your effective agent config.

```bash
.venv/bin/python eval/run_eval.py                      # every task
.venv/bin/python eval/run_eval.py --only fix-slugify   # one task
.venv/bin/python eval/run_eval.py --config agents.yaml # a standalone config
.venv/bin/python eval/run_eval.py --repeat 3            # pass rate and spread
```

A task is a directory in `tasks/`:

- `task.md`: the prompt.
- `repo/`: the files committed into a fresh Git repository. Its `.stargate.yaml` sets the
  visible test command. `--config` replaces every config layer, so it is ignored then.
- `accept.py`: the acceptance test. It is copied in only after the run, at the run's commit,
  so no agent sees it. Exit 0 means accepted. It checks intent, including behavior that must
  not change, and it must fail on the unchanged fixture.
- `flags` (optional): extra `stargate run` arguments, such as `--fan-out`, for a task
  that covers another mode. `shop-fanout` is the fan-out task.

Runs happen in a fresh temporary directory outside any checkout, so agents load no
`CLAUDE.md`/`AGENTS.md` of this repository and cannot reach the acceptance tests.
Results go to `eval/results/<timestamp>/`: `results.json`, rewritten after every task,
holds per task the acceptance result, the verdict (`status`), exit code, `tokens_used`,
review passes, wall time and the `workspace` holding that run's repository, next to each
task's `stargate.log`. A task over `--timeout` gets SIGTERM, which makes stargate stop its
agents. With `--repeat N` each task runs N times (logs under `<task>.<n>/`) and
`tasks` in `results.json` gives, per task, how many runs were accepted and the min,
median and max tokens, review passes and seconds: one run cannot tell a flaky task from a solid one.
Exit 0 only when every run is accepted.

## Fault injection

`fault-injection.yaml` measures review and fix alone. Its architect and developer are
scripts: the developer applies the task's `developer.patch`, a plausible change that passes
the visible tests and fails `accept.py`. A task is accepted only if the real reviewer catches
the fault and the fixer repairs it. The patch is copied next to the run's repository and
reached through `$STARGATE_EVAL_WORK`, so it never sits beside `accept.py`.

```bash
.venv/bin/python eval/run_eval.py --config eval/fault-injection.yaml \
  --only csv-roundtrip --only ledger-cents --only duration-days
```

## Comparing configs

`compare.py` puts two runs side by side, per task: accepted runs, review passes
(min/median/max) and median tokens. It re-aggregates from each file's runs, so a baseline
written by an older `run_eval.py` still compares. Repeat both sides (`--repeat 3` or more):
a single run cannot tell a config change from noise.

```bash
.venv/bin/python eval/compare.py eval/results/<base>/results.json eval/results/<candidate>/results.json
```

## Release gate

`make eval-gate` runs fault injection on csv-roundtrip, ledger-cents and duration-days,
three times each (billable: about 190k tokens and 40 minutes), and compares the result with
the committed `eval/baseline.json`. It **fails** when a task's accepted rate drops below the
baseline, the regression that matters: a fault the reviewer or fixer used to catch now gets
through. It only **warns** when median tokens rise more than 25%, because at three runs a
bimodal task such as csv-roundtrip moves its median that much on its own. It also fails when
the eval did not finish (`results.json` lacks `"complete": true`), so a crash mid-way
cannot pass on the runs it saved before. Run it before
tagging a release; CI has no agents to run it.

When a change is meant to move the level, promote the latest gate run on purpose with
`make eval-baseline` and commit `eval/baseline.json`. It refuses a run that did not finish
or that misses a task of the current baseline, since the gate only checks baseline tasks.
