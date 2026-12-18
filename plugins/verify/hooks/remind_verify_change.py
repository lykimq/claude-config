"""Stop hook: block stopping when code was edited after the last finished /verify:verify-change.

Reads the session transcript; counts only main-session edits to code files inside the project.
"""

import json
import sys
from collections.abc import Iterator
from pathlib import Path

CODE_SUFFIXES = {
    ".py", ".kt", ".kts", ".rs", ".ml", ".mli", ".ts", ".tsx", ".js", ".jsx",
    ".sh", ".go", ".java", ".c", ".h", ".cpp", ".gradle", ".sql",
}  # fmt: skip
CODE_NAMES = {"Makefile", "Dockerfile"}
EDIT_TOOLS = ("Edit", "Write")
# The verify-change skill ends its report with this line; a run counts only once it ends.
DONE = "verify-change: done"
REASON = (
    "Code was edited after the last finished /verify:verify-change. Run that skill now, "
    "on the fix alone when a full run came before (its section 'After a fix'), "
    "or, if the task is not finished (you are asking the user something or waiting on them), "
    "say so in one line and stop."
)


def is_project_code(path: str, root: Path) -> bool:
    """True for a code file under the project root."""
    file = Path(path).resolve()
    is_code = file.suffix.lower() in CODE_SUFFIXES or file.name in CODE_NAMES
    return is_code and file.is_relative_to(root)


def is_done_marker(text: str) -> bool:
    """True when a line of the text is exactly the done marker."""
    return any(line.strip() == DONE for line in text.splitlines())


def assistant_blocks(transcript: Path) -> Iterator[dict[str, object]]:
    """Yield the content blocks of main-session assistant entries that can matter."""
    with transcript.open("rb") as lines:
        for line in lines:
            if b'"tool_use"' not in line and DONE.encode() not in line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:  # the last line may still be half written
                continue
            if entry.get("type") != "assistant" or entry.get("isSidechain"):
                continue
            content = (entry.get("message") or {}).get("content")
            if isinstance(content, list):
                yield from (block for block in content if isinstance(block, dict))


def code_edits(transcript: Path, root: Path) -> Iterator[bool]:
    """Yield True for each project code edit and False for each finished verify."""
    for block in assistant_blocks(transcript):
        text, args = block.get("text"), block.get("input")
        if isinstance(text, str) and is_done_marker(text):
            yield False
        elif block.get("name") in EDIT_TOOLS and isinstance(args, dict):
            path = args.get("file_path")
            if isinstance(path, str) and is_project_code(path, root):
                yield True


def main() -> None:
    payload = json.load(sys.stdin)
    if payload.get("stop_hook_active"):
        return
    transcript = Path(payload.get("transcript_path", ""))
    root = Path(payload.get("cwd") or Path.cwd()).resolve()
    pending = False
    if transcript.is_file():
        for pending in code_edits(transcript, root):
            pass
    if pending:
        print(json.dumps({"decision": "block", "reason": REASON}))


if __name__ == "__main__":
    main()
