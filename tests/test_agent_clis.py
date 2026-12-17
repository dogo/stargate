"""Required executables in agent environments and installed but unused CLIs."""
from __future__ import annotations

import os
import shutil
from pathlib import Path
from unittest.mock import patch

import yaml

from stargate.doctor import available_agent_clis
from stargate.wizard import load_vendors
from tests.harness import doctor, fake_bin, make_repo, run, write_config


def test_retired_gemini_cli_is_not_detected_or_offered_by_the_wizard(root: Path) -> None:
    with patch.dict(os.environ, {"PATH": fake_bin(root, "gemini")}):
        assert available_agent_clis(set()) == []
    assert "gemini" not in {vendor.name for vendor in load_vendors(
        Path(__file__).resolve().parents[1] / "stargate"
    )}


def test_antigravity_wrapper_counts_as_using_its_underlying_cli(root: Path) -> None:
    with patch.dict(os.environ, {"PATH": fake_bin(root, "agy", "antigravity-stargate")}):
        found = available_agent_clis(set())
        assert [name for name, _, _ in found] == ["agy"], found
        assert available_agent_clis({"antigravity-stargate"}) == []


def test_installed_agent_cli_is_reported_when_the_config_ignores_it(root: Path) -> None:
    # The machine running stargate need not have the vendors the packaged
    # config names. Naming what IS there is what turns "MISSING claude" from a
    # dead end into a config the user can write.
    with patch.dict(os.environ, {"PATH": fake_bin(root, "agy", "cursor-agent")}):
        found = available_agent_clis({"git", "claude", "codex"})
    assert [name for name, _, _ in found] == ["agy", "cursor-agent"], found


def test_configured_cli_is_not_offered_as_an_alternative(root: Path) -> None:
    # Listing an agent the config already drives would read as a suggestion to
    # change something that is already working.
    with patch.dict(os.environ, {"PATH": fake_bin(root, "codex", "agy")}):
        found = available_agent_clis({"git", "codex"})
    assert [name for name, _, _ in found] == ["agy"], found


def test_a_cli_configured_by_absolute_path_is_not_offered_as_an_alternative(
    root: Path,
) -> None:
    # An agent command is an argument list, and its first element may be a
    # path. Comparing it whole against the executable name reported the very
    # CLI the config drives as something the user could switch to.
    bindir = fake_bin(root, "agy")
    with patch.dict(os.environ, {"PATH": bindir}):
        found = available_agent_clis({"git", f"{bindir}/agy"})
    assert found == [], found


def test_an_installed_kiro_cli_is_named_by_the_executable_vendors_ship(root: Path) -> None:
    # examples/kiro is verified against the `kiro-cli` executable; keying the
    # table on `kiro` meant the one vendor the repository ships a wrapper for
    # was the one discovery never found.
    with patch.dict(os.environ, {"PATH": fake_bin(root, "kiro-cli")}):
        found = available_agent_clis({"git"})
    assert [name for name, _, _ in found] == ["kiro-cli"], found


def test_a_shipped_wrapper_counts_as_the_vendor_it_calls(root: Path) -> None:
    # examples/kiro drives Kiro through `kiro-stargate`, which execs kiro-cli.
    # Naming kiro-cli as an unused alternative there advises switching away
    # from the one configuration this repository verified against that vendor.
    with patch.dict(os.environ, {"PATH": fake_bin(root, "kiro-cli", "kiro-stargate")}):
        found = available_agent_clis({"git", "kiro-stargate"})
    assert found == [], found


def test_the_opencode_wrapper_does_not_offer_its_underlying_cli_as_an_unused_alternative(
    root: Path,
) -> None:
    # Replacing the verified wrapper with bare opencode would produce no output
    # under stargate, so doctor must recognize the vendor already being driven.
    with patch.dict(os.environ, {"PATH": fake_bin(root, "opencode", "opencode-stargate")}):
        found = available_agent_clis({"git", "opencode-stargate"})
    assert found == [], found


def test_a_configured_path_that_does_not_exist_still_points_at_the_cli_on_path(
    root: Path,
) -> None:
    # `MISSING /opt/agy/bin/agy` with a working `agy` one directory
    # away is exactly the dead end this report exists to end; the basename
    # match must not hide an alternative for a binary that is not there.
    bindir = fake_bin(root, "agy")
    with patch.dict(os.environ, {"PATH": bindir}):
        found = available_agent_clis({"git", "/opt/agy/bin/agy"})
    assert [(name, path) for name, path, _ in found] == [
        ("agy", f"{bindir}/agy")
    ], found


def test_doctor_reports_the_unused_clis_below_the_binary_report(root: Path) -> None:
    # The helper being right is not the feature: doctor has to call it, and
    # print it where a `MISSING` line sends the reader looking -- after the
    # FOUND/MISSING block, not among it.
    repo = make_repo(root)
    config = root / "agents.yaml"
    write_config(config, 'echo "VERDICT: APPROVED"', test_command="true")
    bindir = fake_bin(root, "agy")
    proc = doctor(repo, config, env={"PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}"})

    assert proc.returncode == 0, proc.stdout + proc.stderr
    header = "Other agent CLIs on PATH, not used by this config:"
    assert header in proc.stdout, proc.stdout
    assert f"agy          {bindir}/agy  -- Antigravity CLI" in proc.stdout, proc.stdout
    assert proc.stdout.index(header) > proc.stdout.rindex("FOUND    "), proc.stdout


def _wrapper_only_path(root: Path, wrapper: str) -> str:
    bindir = fake_bin(root, wrapper)
    git = shutil.which("git")
    assert git is not None, "the integration tests require git"
    (Path(bindir) / "git").symlink_to(git)
    return bindir


def test_a_wrapper_on_path_does_not_hide_the_missing_cli_it_runs(root: Path) -> None:
    repo = make_repo(root)
    config = root / "agents.yaml"
    write_config(config, 'echo "VERDICT: APPROVED"', test_command="true")
    cfg = yaml.safe_load(config.read_text())
    bindir = _wrapper_only_path(root, "claude-json-stargate")
    # Both a bare command and an absolute wrapper path imply the CLI dependency.
    for head in ("claude-json-stargate", str(Path(bindir) / "claude-json-stargate")):
        cfg["agents"]["noop"]["command"] = [head, "--print"]
        config.write_text(yaml.safe_dump(cfg))
        proc = doctor(repo, config, env={"PATH": bindir})

        assert proc.returncode == 1, proc.stdout
        assert any(
            line.split()[:2] == ["MISSING", "claude"]
            and "required by claude-json-stargate" in line
            for line in proc.stdout.splitlines()
        ), proc.stdout
        assert any(
            line.split()[:2] == ["FOUND", head] for line in proc.stdout.splitlines()
        ), proc.stdout


def test_a_direct_cli_requirement_is_not_attributed_only_to_a_wrapper(root: Path) -> None:
    repo = make_repo(root)
    config = root / "agents.yaml"
    write_config(config, 'echo "VERDICT: APPROVED"', test_command="true")
    cfg = yaml.safe_load(config.read_text())
    cfg["agents"]["noop"]["command"] = ["claude-json-stargate"]
    cfg["agents"]["direct"] = {"command": ["claude"]}
    cfg["workflow"]["developer"] = "direct"
    config.write_text(yaml.safe_dump(cfg))
    bindir = _wrapper_only_path(root, "claude-json-stargate")
    proc = doctor(repo, config, env={"PATH": bindir})

    assert proc.returncode == 1, proc.stdout
    assert any(
        line.split()[:2] == ["MISSING", "claude"]
        and "configured directly; also required by claude-json-stargate" in line
        for line in proc.stdout.splitlines()
    ), proc.stdout


def test_a_wrapper_that_resolves_its_own_cli_is_not_required_on_path(root: Path) -> None:
    repo = make_repo(root)
    config = root / "agents.yaml"
    write_config(config, 'echo "VERDICT: APPROVED"', test_command="true")
    cfg = yaml.safe_load(config.read_text())
    cfg["agents"]["noop"]["command"] = ["kiro-stargate"]
    config.write_text(yaml.safe_dump(cfg))
    bindir = _wrapper_only_path(root, "kiro-stargate")
    proc = doctor(repo, config, env={"PATH": bindir})

    assert proc.returncode == 0, proc.stdout
    assert "kiro-cli" not in proc.stdout, proc.stdout


def test_a_cli_only_on_the_agents_own_path_is_not_reported_missing(root: Path) -> None:
    # A private PATH can make an agent work even though doctor cannot see its
    # CLI. This applies to both the command head and a wrapper's dependency.
    repo = make_repo(root)
    config = root / "agents.yaml"
    write_config(config, 'echo "VERDICT: APPROVED"', test_command="true")
    cfg = yaml.safe_load(config.read_text())
    private = root / "private"
    private.mkdir()
    bindir = fake_bin(private, "vendor-cli", "claude-json-stargate", "claude")
    doctor_path = _wrapper_only_path(root, "unused-cli")
    cfg["agents"]["noop"]["env"] = {"PATH": bindir}
    for head, binary in (("vendor-cli", "vendor-cli"), ("claude-json-stargate", "claude")):
        cfg["agents"]["noop"]["command"] = [head, "--print"]
        config.write_text(yaml.safe_dump(cfg))
        proc = doctor(repo, config, env={"PATH": doctor_path})

        assert proc.returncode == 0, proc.stdout
        for required in (head, binary):
            assert any(
                line.split()[:2] == ["FOUND", required]
                for line in proc.stdout.splitlines()
            ), proc.stdout


def test_a_cli_removed_from_an_agents_environment_is_reported_missing(root: Path) -> None:
    # A working developer must not mask an architect that cannot reach the
    # same CLI, whether it names the CLI directly or uses a known wrapper.
    repo = make_repo(root)
    config = root / "agents.yaml"
    write_config(config, 'echo "VERDICT: APPROVED"', test_command="true")
    cfg = yaml.safe_load(config.read_text())
    bindir = _wrapper_only_path(root, "claude-json-stargate")
    fake_bin(root, "vendor-cli", "claude")
    empty = root / "empty"
    empty.mkdir()
    for head, binary in (
        ("vendor-cli", "vendor-cli"),
        (str(Path(bindir) / "claude-json-stargate"), "claude"),
    ):
        cfg["agents"]["noop"]["command"] = [head, "--print"]
        cfg["agents"]["dev"]["command"] = [binary]
        for search_path in (str(empty), None):
            cfg["agents"]["noop"]["env"] = {"PATH": search_path}
            config.write_text(yaml.safe_dump(cfg))
            proc = doctor(repo, config, env={"PATH": bindir})

            assert proc.returncode == 1, proc.stdout
            lines = [
                line for line in proc.stdout.splitlines()
                if line.split()[:2] == ["MISSING", binary]
            ]
            assert len(lines) == 1, proc.stdout
            assert lines[0].endswith("not on the PATH of: architect"), proc.stdout
            if binary == "claude":
                assert (
                    "configured directly; also required by claude-json-stargate" in lines[0]
                ), proc.stdout
                assert any(
                    line.split()[:2] == ["FOUND", head]
                    for line in proc.stdout.splitlines()
                ), proc.stdout


def test_doctor_requires_the_extra_executables_a_wrapper_declares(root: Path) -> None:
    """The wizard and doctor must agree on what "installed" means.

    `opencode-stargate` runs `python3` unconditionally, and `vendor_installed()`
    already refuses to offer the vendor without it. Doctor reported FOUND and
    exited 0 for the same machine, so an existing config looked healthy right up
    to the first call, which failed for every role.
    """
    repo = make_repo(root)
    config = root / "agents.yaml"
    write_config(config, 'echo "VERDICT: APPROVED"', test_command="true")
    cfg = yaml.safe_load(config.read_text())
    bindir = _wrapper_only_path(root, "opencode-stargate")
    (Path(bindir) / "opencode").write_text("#!/bin/sh\nexit 0\n")
    (Path(bindir) / "opencode").chmod(0o755)
    cfg["agents"]["noop"]["command"] = ["opencode-stargate", "{output}"]
    config.write_text(yaml.safe_dump(cfg))

    proc = doctor(repo, config, env={"PATH": bindir})

    assert proc.returncode == 1, proc.stdout
    assert any(
        line.split()[:2] == ["MISSING", "python3"]
        and "required by opencode-stargate" in line
        for line in proc.stdout.splitlines()
    ), proc.stdout
    # The CLI it runs is present, so only the declared extra may be missing.
    assert any(
        line.split()[:2] == ["FOUND", "opencode"] for line in proc.stdout.splitlines()
    ), proc.stdout


def test_codex_usage_is_read_whole_when_the_locale_groups_thousands_with_dots(
    root: Path,
) -> None:
    # codex prints "11.227" under a dot-grouping locale. A pattern that stops at
    # the dot charged 11 tokens for 11,227, silently disarming max_task_tokens.
    from stargate.config import parse_usage

    repo = Path(__file__).resolve().parents[1]
    sources = [repo / "stargate" / "agents.yaml", repo / "examples" / "codex" / "agents.yaml"]
    patterns = [
        entry["usage_pattern"]
        for source in sources
        for entry in yaml.safe_load(source.read_text())["agents"].values()
        if "tokens used" in entry.get("usage_pattern", "")
    ]
    vendors = yaml.safe_load((repo / "stargate" / "vendors.yaml").read_text())
    patterns += [
        entry["usage_pattern"]
        for vendor in vendors["vendors"].values()
        for entry in (vendor.get("agents") or {}).values()
        if "tokens used" in entry.get("usage_pattern", "")
    ]
    assert len(patterns) >= 6, patterns
    for pattern in patterns:
        assert parse_usage("tokens used\n11.227\n", pattern) == 11227, pattern
        assert parse_usage("tokens used\n11,227\n", pattern) == 11227, pattern



# What each vendor's CLI really prints, and what the budget must count. Keyed by
# (usage_pattern, usage_scale) as configured; a new pattern without samples fails below.
USAGE_SAMPLES = {
    (r"tokens used\s+([\d.,]+)", None): [  # codex: locale-grouped thousands
        ("tokens used\n11.227\n", 11227), ("tokens used\n11,227\n", 11227),
        ("tokens used\n842\n", 842),
    ],
    (r'"total_tokens"\s*:\s*([\d,]+)', None): [  # antigravity: JSON usage block
        ('{"usage": {"input_tokens": 40000, "total_tokens": 48213}}', 48213),
        ('"total_tokens":7', 7),
    ],
    (r"Credits:\s+([\d.,]+)", 100): [  # kiro: fractional credits, hundredths counted
        ("Credits: 0.9", 90), ("Credits: 0.09", 9), ("Credits: 1.5", 150),
        ("Credits: 1.50", 150), ("Credits: 0.21", 21), ("Credits: 1,234.5", 123450),
    ],
}


def test_every_configured_usage_pattern_reads_its_vendors_real_output(root: Path) -> None:
    # Each vendor prints usage its own way: Codex groups thousands with dots, Kiro
    # prints decimal credits. A pattern tested only after its own bug (0.9 and 0.09
    # both read as 9) is how the next vendor ships miscounting. Every pattern in
    # every config source must have samples of its CLI's real output.
    from stargate.config import parse_usage

    repo = Path(__file__).resolve().parents[1]
    entries = []
    for source in [repo / "stargate" / "agents.yaml",
                   *sorted((repo / "examples").glob("*/agents.yaml"))]:
        entries += [(f"{source.name}:{name}", entry) for name, entry in
                    yaml.safe_load(source.read_text())["agents"].items()]
    vendors = yaml.safe_load((repo / "stargate" / "vendors.yaml").read_text())["vendors"]
    for vendor, block in vendors.items():
        entries += [(f"vendors.yaml:{vendor}.{name}", entry)
                    for name, entry in (block.get("agents") or {}).items()]

    used = set()
    for where, entry in entries:
        if not entry.get("usage_pattern"):
            continue
        key = (entry["usage_pattern"], entry.get("usage_scale"))
        assert key in USAGE_SAMPLES, f"{where}: add real CLI output for {key} to USAGE_SAMPLES"
        used.add(key)
        for text, expected in USAGE_SAMPLES[key]:
            assert parse_usage(text, *key) == expected, (where, text, parse_usage(text, *key))
    stale = set(USAGE_SAMPLES) - used
    assert not stale, f"samples for patterns no config uses: {stale}"


def test_an_invalid_usage_scale_is_rejected_before_any_agent_runs(root: Path) -> None:
    # A scale that only fails when parsing usage would surface after the first paid call.
    repo = make_repo(root)
    config = root / "agents.yaml"
    write_config(config, 'echo "VERDICT: APPROVED"', test_command="true")
    data = yaml.safe_load(config.read_text())
    marker = root / "called"
    for bad in ("100", 0, True):
        data["agents"]["dev"]["usage_scale"] = bad
        data["agents"]["noop"]["command"] = ["/bin/sh", "-c", f"touch {marker}"]
        config.write_text(yaml.safe_dump(data))
        proc = run(repo, config, "usage scale")
        assert proc.returncode != 0, (bad, proc.stdout + proc.stderr)
        assert "agents.dev.usage_scale must be a positive number" in proc.stdout + proc.stderr
    assert not marker.exists(), "no agent may run with an invalid usage_scale"
