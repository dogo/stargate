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
