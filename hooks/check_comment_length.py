"""PostToolUse hook: block Python and Kotlin docstrings and comment blocks over two lines.

Only lines inside the edit block (exit 2), as rules/code.md asks for one line, two at most.
"""

import ast
import io
import json
import sys
import tokenize
from pathlib import Path

MAX_LINES = 2


def long_runs(line_numbers: set[int]) -> list[tuple[int, int]]:
    """Runs of more than MAX_LINES consecutive line numbers, except one that starts on line 1."""
    spans, start = [], None
    for n in range(1, max(line_numbers, default=0) + 2):
        if n in line_numbers:
            start = start or n
        elif start:
            if n - start > MAX_LINES and start > 1:  # a shebang plus header or licence is fine
                spans.append((start, n - 1))
            start = None
    return spans


def docstring_spans(tree: ast.AST) -> list[tuple[int, int]]:
    spans = []
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body:
            first = body[0]
            if (
                isinstance(first, ast.Expr)
                and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)
            ):
                text_lines = [ln for ln in first.value.value.strip().splitlines() if ln.strip()]
                if len(text_lines) > MAX_LINES:
                    spans.append((first.lineno, first.end_lineno or first.lineno))
    return spans


def python_spans(text: str) -> list[tuple[int, int]]:
    """Long docstrings and runs of full-line # comments; none if the file does not parse."""
    lines = text.splitlines()
    try:
        full_line = {
            tok.start[0]
            for tok in tokenize.generate_tokens(io.StringIO(text).readline)
            if tok.type == tokenize.COMMENT and lines[tok.start[0] - 1].lstrip().startswith("#")
        }
        return docstring_spans(ast.parse(text)) + long_runs(full_line)
    except (SyntaxError, tokenize.TokenError):
        return []


def kotlin_spans(text: str) -> list[tuple[int, int]]:
    """Block comments and KDoc with more than MAX_LINES text lines, and long runs of // comments."""
    lines = text.splitlines()
    spans, block_lines, start, text_lines = [], set(), None, 0
    for n, raw in enumerate(lines, start=1):
        line = raw.strip()
        if start is None and line.startswith("/*"):
            start, text_lines = n, 0
        if start is None:
            continue
        block_lines.add(n)
        text_lines += bool(line.strip("/* "))
        if line.endswith("*/"):
            if text_lines > MAX_LINES and start > 1:
                spans.append((start, n))
            start = None
    slashes = {n for n, raw in enumerate(lines, 1) if raw.strip().startswith("//") and n not in block_lines}
    return spans + long_runs(slashes)


SPAN_FINDERS = {".py": python_spans, ".kt": kotlin_spans, ".kts": kotlin_spans}


def edited_range(text: str, tool_input: dict) -> tuple[int, int]:
    new = tool_input.get("new_string")
    at = text.find(new) if new else -1
    if at < 0:
        return 1, len(text.splitlines())
    start = text.count("\n", 0, at) + 1
    return start, start + new.count("\n")


def main() -> int:
    tool_input = json.load(sys.stdin).get("tool_input", {})
    path = Path(tool_input.get("file_path", ""))
    find_spans = SPAN_FINDERS.get(path.suffix)
    if find_spans is None or not path.is_file():
        return 0
    text = path.read_text(errors="replace")
    spans = find_spans(text)
    lo, hi = edited_range(text, tool_input)
    hits = sorted(s for s in spans if s[0] <= hi and s[1] >= lo)
    if not hits:
        return 0
    where = "\n".join(f"  {path}:{a}-{b}" for a, b in hits)
    print(
        "Docstring or comment over two lines (rules/code.md: one short line, two at "
        "most; say what it returns or why, never the algorithm). Rewrite:\n" + where,
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
