"""Run the qa plugin's write-scope hook as Claude Code does."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = (
    Path(__file__).resolve().parent.parent
    / "plugins"
    / "qa"
    / "hooks"
    / "qa_write_scope.py"
)
CWD = "/work/repo"


def verdict(file_path: str, agent_type: str | None = "qa:explorer") -> str:
    payload: dict[str, object] = {"cwd": CWD, "tool_input": {"file_path": file_path}}
    if agent_type is not None:
        payload["agent_type"] = agent_type
    out = subprocess.run(
        [sys.executable, "-I", str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return (
        json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "pass"
    )


@pytest.mark.parametrize(
    "path",
    [
        ".claude/qa/bugs.md",
        f"{CWD}/.claude/qa/probes/people.py",
        ".claude/qa/x/../features.md",
    ],
)
def test_explorer_writes_under_qa(path: str) -> None:
    assert verdict(path) == "pass"


@pytest.mark.parametrize(
    "path",
    [
        "src/app.py",
        ".claude/rules/data.md",
        ".claude/qa/../rules/data.md",
        "/tmp/x.md",
        f"{CWD}/.claude/qa-old/x",
    ],
)
def test_explorer_is_denied_outside_qa(path: str) -> None:
    assert verdict(path) == "deny"


def test_other_agents_and_main_session_pass() -> None:
    assert verdict("src/app.py", "docs:doc-writer") == "pass"
    assert verdict("src/app.py", None) == "pass"


def test_missing_path_asks() -> None:
    assert verdict("") == "ask"
