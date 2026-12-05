"""PostToolUse hook: flag paper citations in comments and docstrings.

rules/code.md forbids "from paper X, Definition Y" in comments and docstrings.
Exit 2 (feedback Claude must act on) when the edited lines hold one; otherwise
list the citations elsewhere in the file as context, without blocking.
"""

import ast
import io
import json
import re
import sys
import tokenize
from pathlib import Path

CODE_SUFFIXES = {".py", ".ts", ".tsx", ".rs", ".ml", ".mli", ".sh"}
# Common computer-science venues; add the ones of your field.
VENUES = (
    "NeurIPS|ICML|ICLR|ACL|EMNLP|CVPR|AAAI|IJCAI|KDD|SIGMOD|VLDB|OSDI|SOSP|"
    "PLDI|POPL|ICSE|FSE|CAV|LICS|JACM"
)
CITATION = re.compile(
    rf"\b(?:{VENUES})\s?'?\d{{2,4}}[a-z]?\b"
    r"|\b(?:Definition|Def\.|Theorem|Lemma|Proposition|Corollary|Algorithm|Eq\.)\s*\d"
    r"|\bp\.\s?\d+\b"
    r"|\bet al\."
)
LINE_COMMENT = re.compile(r"(#|//|\(\*|/\*|^\s*\*)(.*)")


def python_comment_spans(text: str) -> list[tuple[int, int]]:
    """Line ranges (1-based, inclusive) of comments and docstrings."""
    spans = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                spans.append((tok.start[0], tok.end[0]))
        for node in ast.walk(ast.parse(text)):
            body = getattr(node, "body", None)
            if isinstance(body, list) and body:
                first = body[0]
                if (
                    isinstance(first, ast.Expr)
                    and isinstance(getattr(first, "value", None), ast.Constant)
                    and isinstance(first.value.value, str)
                ):
                    spans.append((first.lineno, first.end_lineno or first.lineno))
    except (SyntaxError, tokenize.TokenError):
        return [(i, i) for i, line in enumerate(text.splitlines(), 1) if "#" in line]
    return spans


def citation_lines(path: Path, text: str) -> list[tuple[int, str]]:
    lines = text.splitlines()
    found = []
    if path.suffix == ".py":
        for start, end in python_comment_spans(text):
            for n in range(start, end + 1):
                if CITATION.search(lines[n - 1]):
                    found.append((n, lines[n - 1].strip()))
    else:
        for n, line in enumerate(lines, 1):
            m = LINE_COMMENT.search(line)
            if m and CITATION.search(m.group(2)):
                found.append((n, line.strip()))
    return sorted(set(found))


def format_lines(path: Path, items: list[tuple[int, str]]) -> str:
    return "\n".join(f"  {path}:{n}: {line}" for n, line in items)


def edited_range(text: str, tool_input: dict) -> tuple[int, int]:
    new = tool_input.get("new_string")
    if new is None:
        return 1, len(text.splitlines())
    at = text.find(new)
    if at < 0:
        return 1, len(text.splitlines())
    start = text.count("\n", 0, at) + 1
    return start, start + new.count("\n")


def main() -> int:
    event = json.load(sys.stdin)
    tool_input = event.get("tool_input", {})
    path = Path(tool_input.get("file_path", ""))
    if path.suffix not in CODE_SUFFIXES or not path.is_file():
        return 0
    text = path.read_text(errors="replace")
    found = citation_lines(path, text)
    if not found:
        return 0
    lo, hi = edited_range(text, tool_input)
    inside = [f for f in found if lo <= f[0] <= hi]
    outside = [f for f in found if not lo <= f[0] <= hi]
    if inside:
        print(
            "Paper citation in a comment or docstring you just wrote "
            "(rules/code.md: say what the code does, no paper, definition or "
            f"page). Rewrite it:\n{format_lines(path, inside)}",
            file=sys.stderr,
        )
        return 2
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PostToolUse",
                    "additionalContext": "Paper citations in comments or docstrings "
                    "of this file. Rewrite those in functions you touch; list the "
                    f"others for the user:\n{format_lines(path, outside)}",
                }
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
