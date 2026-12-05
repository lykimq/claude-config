"""Run the delegate plugin's consent hook as Claude Code does."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = (
    Path(__file__).resolve().parent.parent
    / "plugins"
    / "delegate"
    / "hooks"
    / "ask_delegate.py"
)
RUN = 'bash "/x/skills/delegate/delegate.sh" review codex . brief.md'


def run_hook(stdin: str, home: Path) -> str:
    return subprocess.run(
        [sys.executable, "-I", str(HOOK)],
        input=stdin,
        capture_output=True,
        text=True,
        check=True,
        env={"HOME": str(home)},
    ).stdout


def payload(command: str) -> str:
    return json.dumps({"tool_input": {"command": command}})


def decision(out: str) -> str:
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"]


def test_asks_without_consent(tmp_path: Path) -> None:
    assert decision(run_hook(payload(RUN), tmp_path)) == "ask"


def test_asks_even_when_the_agent_sets_the_flag(tmp_path: Path) -> None:
    assert decision(run_hook(payload("DELEGATE_ONCE=yes " + RUN), tmp_path)) == "ask"


def test_passes_with_consent_file(tmp_path: Path) -> None:
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "delegation-consent").touch()
    assert run_hook(payload(RUN), tmp_path) == ""


@pytest.mark.parametrize("command", ["git status", "ls plugins/delegate"])
def test_ignores_other_commands(command: str, tmp_path: Path) -> None:
    assert run_hook(payload(command), tmp_path) == ""


def test_asks_on_unreadable_input(tmp_path: Path) -> None:
    assert decision(run_hook("not json", tmp_path)) == "ask"
