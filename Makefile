.PHONY: dev test lint install install-uv uninstall eval-gate eval-baseline

# Editable install into a local venv, for hacking on the orchestrator itself.
dev:
	python3 -m venv .venv
	.venv/bin/pip install -q -e ".[dev]"

test: dev
	.venv/bin/python test_stargate.py

lint: dev
	.venv/bin/ruff check .

# Release gate: billable (~190k tokens, ~40 min). Fault injection, 3 tasks x 3, against
# the committed eval/baseline.json. Run before tagging; CI has no agents to run it.
GATE_TASKS = --only csv-roundtrip --only ledger-cents --only duration-days
eval-gate: dev
	@out=eval/results/gate-$$(date +%Y%m%d-%H%M%S); \
	.venv/bin/python eval/run_eval.py --config eval/fault-injection.yaml $(GATE_TASKS) \
		--repeat 3 --out $$out; \
	.venv/bin/python eval/compare.py --gate eval/baseline.json $$out/results.json

# Promote the latest gate run to the baseline, on purpose, when a new level is intended.
eval-baseline:
	@latest=$$(ls -td eval/results/gate-*/ | head -1); \
	cp $${latest}results.json eval/baseline.json && echo "eval/baseline.json <- $$latest"

install:
	pipx install --force .

install-uv:
	uv tool install --force .

uninstall:
	-pipx uninstall stargate-cli
	-uv tool uninstall stargate-cli
