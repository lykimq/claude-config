"""Write the user's own prompts of the last days to one Markdown file for the daily audit.

Usage: extract-user-messages.py <output.md> <days>
"""

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECTS = Path.home() / ".claude" / "projects"
MAX_CHARS = 400
TAG_BLOCKS = re.compile(r"<(system-reminder|ide_[a-z_]+|task-notification)\b.*?</\1[^>]*>", re.S)
# Transcripts are written compactly, so this test skips parsing the large assistant and tool lines.
USER_LINE = '"type":"user"'


def human_text(entry: dict) -> str:
    if (entry.get("origin") or {}).get("kind") != "human":
        return ""
    content = entry["message"]["content"]
    if isinstance(content, list):
        content = "\n".join(b.get("text", "") for b in content if b.get("type") == "text")
    return TAG_BLOCKS.sub("", content).strip()


def prompt_row(line: str, path: Path, since: datetime) -> tuple | None:
    try:
        entry = json.loads(line)
    except json.JSONDecodeError:  # a live session can leave a half-written last line
        return None
    if entry.get("type") != "user":
        return None
    when = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00"))
    text = human_text(entry) if when >= since else ""
    return (when, path.parent.name, path.stem[:8], " ".join(text.split())[:MAX_CHARS]) if text else None


def main(out_path: Path, days: int) -> None:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = []
    for path in PROJECTS.glob("*/*.jsonl"):
        if path.stat().st_mtime < since.timestamp():  # nothing written since the window opened
            continue
        with path.open(errors="replace") as lines:
            rows += [r for line in lines if USER_LINE in line if (r := prompt_row(line, path, since))]
    rows.sort()
    out = [f"# User prompts of the last {days} days ({len(rows)})", ""]
    out += [f"- {w:%Y-%m-%d %H:%M} {proj} {sess}: {text}" for w, proj, sess, text in rows]
    out_path.write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(Path(sys.argv[1]), int(sys.argv[2]))
