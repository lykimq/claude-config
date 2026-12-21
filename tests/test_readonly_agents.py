"""Run the git-safety plugin's read-only agent hook as Claude Code does."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = (
    Path(__file__).resolve().parent.parent
    / "plugins"
    / "git-safety"
    / "hooks"
    / "readonly_agents.py"
)


def run_hook(command: str, agent_type: str | None = "auditors:code-auditor") -> str:
    payload: dict[str, object] = {"tool_input": {"command": command}}
    if agent_type is not None:
        payload["agent_type"] = agent_type
    return subprocess.run(
        [sys.executable, "-I", str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def verdict(out: str) -> str:
    return (
        json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "pass"
    )


WRITES = [
    "echo x > notes.txt",
    "echo x >> notes.txt",
    "uv run pytest -q | tee out.txt",
    "sed -i 's/a/b/' src/a.py",
    "sed -ni 's/a/b/p' src/a.py",
    "rm -rf build",
    "cp a b && ls",
    "touch x; ls",
    "git add src/a.py",
    "git -C repo commit -m x",
    "dd if=a of=b",
    "bash -c 'echo x > y'",
    "FOO=1 env rm file",
    "timeout 5 rm file",
    "sudo -u root rm file",
    "for f in a b; do rm $f; done",
    "if true; then rm x; fi",
    "(ls); rm x",
    "ls # list\nrm x",
    "bash -lc 'rm -rf build'",
    "find . -name '*.pyc' -delete",
    "find . -exec rm {} +",
    "git apply fix.patch",
    "git stash",
    "python3 -c \"open('f', mode='w').write('x')\"",
    "python3 -c \"open('f', 'w').write('x')\"",
]
READS = [
    "ls -la",
    "git log -1 --format=%cs -- src",
    "git diff --stat",
    "uv run pytest -q 2>&1",
    "uvx vulture src > /dev/null 2>&1",
    "echo hi 2>/dev/null",
    "cat a | grep b",
    "cargo clippy --all-targets -- -W clippy::pedantic",
    "python3 -c 'print(1)'",
    "grep -rn '>' src",
    "echo x > /dev/stderr",
    "git stash list",
    "git apply --check fix.patch",
    "find . -name '*.py' -exec grep -l x {} +",
]


@pytest.mark.parametrize("command", WRITES)
def test_denies_writes_from_a_read_only_agent(command: str) -> None:
    assert verdict(run_hook(command)) == "deny"


@pytest.mark.parametrize("command", READS)
def test_passes_reads_from_a_read_only_agent(command: str) -> None:
    assert verdict(run_hook(command)) == "pass"


@pytest.mark.parametrize("agent_type", [None, "docs:doc-writer", "Explore"])
def test_ignores_callers_that_may_write(agent_type: str | None) -> None:
    assert verdict(run_hook("echo x > notes.txt", agent_type)) == "pass"


# The qa explorer reruns probes and diffs them with its baseline, but may not write by shell.
def test_qa_explorer_reads_only() -> None:
    probe = "diff <(python3 -I .claude/qa/probes/p.py) .claude/qa/probes/p.expected"
    assert verdict(run_hook(probe, "qa:explorer")) == "pass"
    assert verdict(run_hook("echo x >> .claude/qa/bugs.md", "qa:explorer")) == "deny"


def test_perf_auditor_may_fill_build_folders_only() -> None:
    perf = "auditors:perf-auditor"
    assert verdict(run_hook("cargo bench > target/bench.txt", perf)) == "pass"
    assert verdict(run_hook("echo x > src/a.py", perf)) == "deny"
    assert verdict(run_hook("cargo bench > target/bench.txt")) == "deny"
    assert verdict(run_hook("cp a target/../src/a.rs", perf)) == "deny"


def test_asks_on_unparseable_command() -> None:
    assert verdict(run_hook("echo 'unclosed")) == "ask"
