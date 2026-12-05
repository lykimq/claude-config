"""Ask the user before a command that runs delegate.sh, unless the consent file exists.

The prompt is the agreement, not Claude's own DELEGATE_ONCE=yes; a name built from parts is not caught."""

import json
import sys
from pathlib import Path

CONSENT = Path.home() / ".claude" / "delegation-consent"
REASON = (
    "delegate.sh sends HEAD, the uncommitted diff and every untracked file that git does not ignore "
    "to the tool's provider. codex and agy are not confined to that copy for reading, so they may read "
    "other files your account can read, and what they read goes to the provider too. "
    f"Allow this run, or create {CONSENT} to agree to all runs."
)


def main() -> None:
    try:
        command = json.load(sys.stdin)["tool_input"].get("command")
        if not isinstance(command, str):
            return
        mentions = "delegate.sh" in command
    except Exception as err:  # noqa: BLE001  any failure must ask: exit 1 lets the command run
        print(
            json.dumps(
                _ask(
                    f"delegate consent hook could not read its input ({err!r}). {REASON}"
                )
            )
        )
        return
    if mentions and not CONSENT.is_file():
        print(json.dumps(_ask(REASON)))


def _ask(reason: str) -> dict[str, object]:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason,
        }
    }


if __name__ == "__main__":
    main()
