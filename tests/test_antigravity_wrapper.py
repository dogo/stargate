"""Antigravity soft denials must never become successful plans or reviews."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

from tests.harness import ROOT, fake_bin


def _wrapper(root: Path, result: object, *, status: int = 0, mode: str = 'read'):
    bindir = Path(fake_bin(root, 'agy'))
    payload = root / 'result.json'
    payload.write_text(json.dumps(result))
    (bindir / 'agy').write_text(
        f'#!/bin/sh\nprintf "%s\\n" "$@" > "$ARGV"\ncat "$RESULT"\nexit {status}\n'
    )
    answer = root / 'answer'
    answer.write_text('stale successful answer')
    proc = subprocess.run(
        [str(ROOT / 'examples/antigravity/antigravity-stargate'), mode, str(answer), 'prompt'],
        env=dict(os.environ, PATH=f'{bindir}{os.pathsep}{os.environ["PATH"]}',
                 RESULT=str(payload), ARGV=str(root / 'argv')),
        capture_output=True, text=True,
    )
    return proc, answer.read_text(), (root / 'argv').read_text()


def test_soft_denial_with_exit_zero_cannot_become_a_plan(root: Path) -> None:
    proc, answer, _ = _wrapper(root, {
        'status': 'SUCCESS', 'response': 'I will inspect the file.',
        'denied_actions': [{'action': 'command'}],
    })
    assert proc.returncode != 0, proc.stdout + proc.stderr
    assert answer == '', answer
    assert 'denied' in proc.stderr, proc.stdout + proc.stderr


def test_json_metadata_stays_in_trace_and_only_response_reaches_review(root: Path) -> None:
    review = '{"verdict":"APPROVED","findings":[]}'
    result = {'status': 'SUCCESS', 'response': review, 'usage': {'total_tokens': 42}}
    proc, answer, argv = _wrapper(root, result)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert answer == review, answer
    assert json.loads(proc.stdout) == result, proc.stdout
    assert '--dangerously-skip-permissions' not in argv, argv
    settings = json.loads(argv.splitlines()[argv.splitlines().index('--settings') + 1])
    assert settings['permissions']['deny'] == ['write_file(*)', 'mcp(*)'], argv
    assert 'git diff --no-ext-diff --no-textconv' in argv, argv
    rules = [rule[len('command(regex:'):-1] for rule in settings['permissions']['allow']]
    for unsafe in (
        'git diff --no-ext-diff --no-textconv HEAD --output=hello.py',
        'git diff --no-ext-diff --no-textconv --output=hello.py',
        'git --no-optional-locks status --short; touch hello.py',
        'git commit -am changed',
    ):
        assert not any(re.search(rule, unsafe) for rule in rules), unsafe


def test_writer_permission_bypass_does_not_hide_the_cli_exit_status(root: Path) -> None:
    proc, answer, argv = _wrapper(root, {'status': 'SUCCESS', 'response': 'done'},
                                 status=17, mode='write')
    assert proc.returncode == 17, proc.stdout + proc.stderr
    assert answer == '', answer
    assert '--dangerously-skip-permissions' in argv, argv


def test_incomplete_or_failed_json_cannot_reuse_a_stale_answer(root: Path) -> None:
    for index, result in enumerate(([], {}, {'status': 'ERROR', 'response': 'failed'},
                                    {'status': 'SUCCESS', 'response': ''})):
        case = root / str(index)
        case.mkdir()
        proc, answer, _ = _wrapper(case, result)
        assert proc.returncode != 0, proc.stdout + proc.stderr
        assert answer == '', answer
