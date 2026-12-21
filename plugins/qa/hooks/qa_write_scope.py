"""PreToolUse hook on Edit and Write: the qa explorer agent may write only under .claude/qa/.

The tester records bugs; it never fixes code, tests or data. Guards against mistakes, not a hostile agent.
"""

import json
import sys
from pathlib import Path

AGENT = "explorer"
QA_DIR = Path(".claude") / "qa"


def decision(kind: str, reason: str) -> str:
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": kind,
                "permissionDecisionReason": reason,
            }
        }
    )


def is_in_qa_dir(file_path: str, cwd: str) -> bool:
    """True when the path, resolved against the session folder, lies under its .claude/qa/."""
    target = (Path(cwd) / file_path).resolve()
    return target.is_relative_to((Path(cwd) / QA_DIR).resolve())


def main() -> None:
    shown = ""
    try:
        shown = raw = sys.stdin.read()
        payload = json.loads(raw)
        if str(payload.get("agent_type") or "").rpartition(":")[2] != AGENT:
            return
        tool_input = payload["tool_input"]
        path = tool_input.get("file_path") or tool_input.get("notebook_path")
        if not isinstance(path, str) or not path:
            raise TypeError(f"no file path in {tool_input!r:.200}")
        shown = path
        allowed = is_in_qa_dir(path, str(payload["cwd"]))
    except Exception as err:  # noqa: BLE001  any failure must ask: exit 1 lets the edit run
        print(
            decision("ask", f"qa-write-scope could not check ({err!r}): {shown[:300]}")
        )
        return
    if not allowed:
        print(
            decision(
                "deny",
                f"qa-write-scope: {shown} is outside .claude/qa/. The explorer records bugs in "
                + ".claude/qa/bugs.md and never edits code, tests or data.",
            )
        )


if __name__ == "__main__":
    main()
