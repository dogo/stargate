# Every role on Antigravity CLI

Verified with **agy 1.5.20**: real read/write probes, a blocked reader write,
and a linear run exercising architect, developer, reviewer and fixer.

```sh
cp examples/antigravity/antigravity-stargate ~/.local/bin/
stargate --config examples/antigravity/agents.yaml doctor --probe
stargate --config examples/antigravity/agents.yaml run "your task"
```

The wrapper, `agy` and `python3` must be on PATH. `init-config` offers
Antigravity when all three are available. No extra Python dependency is needed.
Stargate appends the prompt after the wrapper's mode and `{output}` arguments.
Authentication uses the account already configured in `agy`.

## Permissions and role commands

The reader uses `--mode accept-edits` with session-only permissions denying
`write_file(*)` and `mcp(*)`. It allows only these complete shell commands:

- `git --no-optional-locks status --short`
- `git diff --no-ext-diff --no-textconv <base-ref>`

The wrapper tells the reader to use native file/search tools for other
inspection and the supplied test report for validation. It does not grant
shell test execution. The Git diff flags disable external diff and textconv
helpers; the anchored rule accepts one ref, not arbitrary flags or shell
operators. Other terminal actions require approval and fail in headless mode.
This is a tool permission policy, not an operating-system sandbox.

The writer uses `--mode accept-edits --dangerously-skip-permissions`, as
authorized for this integration. It can edit files and execute commands
without approval. Stargate runs developer and fixer in isolated worktrees;
Git isolation is not a filesystem sandbox. User settings are not modified.

`--mode plan` is intentionally absent. It expands a `/plan` instruction that
can create plan artifacts and wait for approval instead of returning the
required plan or JSON review. `--mode auto` was unavailable for the tested
account and fell back to default.

## JSON adapter and token accounting

The wrapper requests `--output-format json`, preserves the CLI's nonzero exit
status, and rejects unsuccessful results, nonempty `denied_actions`, and missing
responses. Only `response` reaches `{output}`. The JSON stays in the trace so
`usage_pattern` counts `usage.total_tokens` toward Stargate's token budget.

This matters because headless tool denials can return exit **0** with a
`SUCCESS` result and a diagnostic instead of doing the requested work.
Read/write probes alone missed this in the initial qualification. The adapter
makes that case fail instead of forwarding the diagnostic as a valid plan.

## Qualification evidence

The final fixture deliberately made an incomplete first change (`helo` to
`hell`). The orchestrator's assertion required `hello`, so the real reviewer
requested changes; the real fixer then completed the correction. The acceptance
checks require a valid `NAME:` plan, passing final tests, JSON approval,
a terminal commit, and unchanged tracked files in the source checkout.

The negative reader check requests a real file write; the reader refused and
the file stayed absent. Regression tests cover soft denials, malformed
or failed result objects, output extraction, exit status, CLI detection and
wizard selection. Fan-out has not been exercised with this vendor.

## Gemini CLI migration

Google [announced the transition](https://developers.googleblog.com/an-important-update-transitioning-gemini-cli-to-antigravity-cli/)
from Gemini CLI to Antigravity CLI. Individual free, Pro and Ultra accounts
stopped being served by Gemini CLI on June 18, 2026. The legacy Gemini CLI
vendor entry and examples have been removed.
See the [migration guide](https://antigravity.google/docs/cli/gcli-migration/),
[headless reference](https://antigravity.google/docs/cli/headless/) and
[permissions reference](https://antigravity.google/docs/permissions?tab=cli).
