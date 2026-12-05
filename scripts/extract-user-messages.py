"""Write the user's prompts of the last days in the given folders to one Markdown file.

Usage: extract-user-messages.py <output.md> <days> <folder>...
"""

import json
import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

PROJECTS = Path.home() / ".claude" / "projects"
MAX_CHARS = 400
TAG_BLOCKS = re.compile(r"<(system-reminder|ide_[a-z_]+|task-notification)\b.*?</\1[^>]*>", re.DOTALL)
# Transcripts are written compactly, so this test skips parsing the large assistant and tool lines.
USER_LINE = '"type":"user"'


def human_text(entry: dict) -> str:
    if (entry.get("origin") or {}).get("kind") != "human":
        return ""
    content = entry["message"]["content"]
    if isinstance(content, list):
        content = "\n".join(b.get("text", "") for b in content if b.get("type") == "text")
    return TAG_BLOCKS.sub("", content).strip()


def in_folders(cwd: str, folders: list[Path]) -> bool:
    return any(Path(cwd).is_relative_to(folder) for folder in folders)


def prompt_row(line: str, path: Path, since: datetime, folders: list[Path]) -> tuple | None:
    try:
        entry = json.loads(line)
    except json.JSONDecodeError:  # a live session can leave a half-written last line
        return None
    if entry.get("type") != "user" or not in_folders(entry.get("cwd") or "/", folders):
        return None
    when = datetime.fromisoformat(entry["timestamp"])
    text = human_text(entry) if when >= since else ""
    return (when, path.parent.name, path.stem[:8], " ".join(text.split())[:MAX_CHARS]) if text else None


def main(out_path: Path, days: int, folder_args: list[str]) -> None:
    # Filter on each prompt's cwd, so sessions in a subfolder or worktree of a folder count too.
    folders = [Path(f).expanduser().resolve() for f in folder_args]
    since = datetime.now(UTC) - timedelta(days=days)
    rows = []
    for path in PROJECTS.glob("*/*.jsonl"):
        if path.stat().st_mtime < since.timestamp():  # nothing written since the window opened
            continue
        with path.open(errors="replace") as lines:
            rows += [r for line in lines if USER_LINE in line if (r := prompt_row(line, path, since, folders))]
    rows.sort()
    out = [f"# User prompts of the last {days} days ({len(rows)})", ""]
    out += [f"- {w:%Y-%m-%d %H:%M} {proj} {sess}: {text}" for w, proj, sess, text in rows]
    out_path.write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
