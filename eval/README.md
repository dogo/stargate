# Eval

Runs `stargate run` end to end on fixed tasks and judges each result with a hidden
acceptance test. **Each task is one real, billable run** with your effective agent config.

```bash
.venv/bin/python eval/run_eval.py                      # every task
.venv/bin/python eval/run_eval.py --only fix-slugify   # one task
.venv/bin/python eval/run_eval.py --config agents.yaml # a standalone config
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
agents. Exit 0 only when every task is accepted.
