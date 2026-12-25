"""PostToolUse hook: block docstrings and comment blocks over two lines.

Only lines inside the edit block (exit 2), as rules/code.md asks for one line, two at most.
"""

import ast
import io
import json
import re
import sys
import tokenize
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

MAX_LINES = 2


class Comment(NamedTuple):
    first: int
    last: int
    alone: bool  # no code on its first or last line
    lines: list[str]


class Syntax(NamedTuple):
    literals: str  # regex of the strings, where a comment marker is only text
    line: str = r"(?!)"
    opener: str = r"(?!)"
    nested: bool = False
    literals_in_comments: bool = False
    heredoc: str = r"(?!)"
    rust_sections: bool = False


CLOSERS = {"/*": "*/", "(*": "*)", "<!--": "-->"}

DOUBLE_QUOTED = r'"(?:\\.|[^"\\\n])*"'
SINGLE_QUOTED = r"'(?:\\.|[^'\\\n])*'"
MULTILINE_QUOTED = r'"(?:\\.|[^"\\])*"'
CHARACTER = r"'(?:\\.|[^'\\\n])'"

# A slash after one of these tokens starts a regex; elsewhere it divides or closes a tag.
JS_REGEX = (
    r"(?:[=(,:\[!&|?;{>]|\breturn)[ \t]*"
    r"/(?![/*\s])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/"
)
JS_LITERALS = rf"{JS_REGEX}|`(?:\\.|[^`\\])*`|{DOUBLE_QUOTED}|{SINGLE_QUOTED}"
# In markup text, image/* and src/**/*.ts are not comments.
JS_OPENER = r"(?<![\w.*])/\*"
JS = Syntax(JS_LITERALS, "//", JS_OPENER)
ASTRO = Syntax(JS_LITERALS, "//", rf"{JS_OPENER}|<!--")
C = Syntax(rf"{DOUBLE_QUOTED}|{CHARACTER}", "//", r"/\*")
KOTLIN_QUOTED = rf'"(?:\\.|\$\{{(?:[^{{}}"\n]|{DOUBLE_QUOTED})*\}}|\$(?!\{{)|[^"\\\n$])*"'
KOTLIN = Syntax(rf'""".*?"""|{KOTLIN_QUOTED}|{CHARACTER}', "//", r"/\*", nested=True)
RUST = Syntax(
    rf'\b(?:b|c)?r(?P<hashes>#*)".*?"(?P=hashes)|{MULTILINE_QUOTED}|{CHARACTER}',
    "//", r"/\*", nested=True, rust_sections=True,
)  # fmt: skip
OCAML = Syntax(
    rf"\{{(?P<tag>\w*)\|.*?\|(?P=tag)\}}|{MULTILINE_QUOTED}|{CHARACTER}",
    opener=r"\(\*(?!\))", nested=True, literals_in_comments=True,
)  # fmt: skip
# "$(cat <<EOF ... EOF)": the body may hold quotes that do not end the string.
QUOTED_HEREDOC = (
    r"\$\([^\n\"]*<<-?[ \t]*(?P<quote>\\|['\"]?)(?P<word>[\w-]+)[^\n]*\n"
    r"(?:[^\n]*\n)*?\t*(?P=word)\n"
)
SHELL = Syntax(
    rf"\\[^\n]|\$'(?:\\.|[^'\\])*'|'[^']*'|\"(?:\\.|{QUOTED_HEREDOC}|[^\"\\])*\"",
    r"(?<![^\s;()])#",
    heredoc=r"(?<!<)<<-?[ \t]*(?:\\?[\w-]+|'[^'\n]+'|\"[^\"\n]+\")",
)

# A tool reads these lines, so they cannot be shortened.
DIRECTIVE = re.compile(
    r"/// *<(?:reference|amd-)"
    r"|\W*(?:eslint-|@ts-|prettier-ignore|biome-ignore|shellcheck |noinspection |clang-format )"
)
RUST_DOC = re.compile(r"\s*//[/!]\s*(.*)")
# rules/rust.md asks for these sections, so they do not count towards the limit.
RUST_SECTION = re.compile(r"# (?:Errors|Panics|Safety|Examples?)\b")


def without_rust_sections(lines: list[str]) -> list[str]:
    """The lines outside the exempt doc sections; a # line inside a ``` fence is code."""
    kept, exempt, fenced = [], False, False
    for line in lines:
        doc = RUST_DOC.match(line)
        if not doc:
            exempt = fenced = False
        elif doc[1].startswith("```"):
            fenced = not fenced
        elif doc[1].startswith("# ") and not fenced:
            exempt = bool(RUST_SECTION.match(doc[1]))
        if not exempt:
            kept.append(line)
    return kept


def has_text(line: str) -> bool:
    text = line.replace("<!--", "").replace("-->", "").strip("/*!()# \t")
    return bool(text) and not DIRECTIVE.match(line.strip())


def merge_adjacent(comments: list[Comment]) -> list[Comment]:
    """Blocks of comments that stand alone on the same or on consecutive lines."""
    blocks: list[Comment] = []
    for c in comments:
        prev = blocks[-1] if blocks else None
        if not (prev and prev.alone and c.alone and c.first <= prev.last + 1):
            blocks.append(c)
            continue
        lines = [*prev.lines, *c.lines]
        if c.first == prev.last:
            lines = [*prev.lines[:-1], f"{prev.lines[-1]} {c.lines[0]}", *c.lines[1:]]
        blocks[-1] = Comment(prev.first, c.last, True, lines)
    return blocks


def long_blocks(comments: list[Comment], rust_sections: bool = False) -> list[tuple[int, int]]:
    spans = []
    for block in merge_adjacent(comments):
        lines = without_rust_sections(block.lines) if rust_sections else block.lines
        # A block on line 1 is a shebang plus header or a licence.
        if block.first > 1 and sum(map(has_text, lines)) > MAX_LINES:
            spans.append((block.first, block.last))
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
    try:
        comments = [
            Comment(tok.start[0], tok.start[0], True, [tok.string])
            for tok in tokenize.generate_tokens(io.StringIO(text).readline)
            if tok.type == tokenize.COMMENT and not tok.line[: tok.start[1]].strip()
        ]
        return docstring_spans(ast.parse(text)) + long_blocks(comments)
    except (SyntaxError, tokenize.TokenError):
        return []


def block_end(text: str, start: int, opener: str, syntax: Syntax) -> int | None:
    """Offset after the closer of the comment opened at start, or None if it never closes."""
    skip = syntax.literals if syntax.literals_in_comments else r"(?!)"
    marker = re.compile(
        rf"(?P<skip>{skip})|(?P<open>{re.escape(opener)})|(?P<close>{re.escape(CLOSERS[opener])})",
        re.DOTALL,
    )
    depth = 1
    for m in marker.finditer(text, start + len(opener)):
        if m["open"] and syntax.nested:
            depth += 1
        elif m["close"]:
            depth -= 1
            if depth == 0:
                return m.end()
    return None


def after_heredocs(text: str, at: int, words: list[str]) -> int:
    """Offset after the bodies that start at a line end; a word with no end line is no heredoc."""
    for word in words:
        if end := re.compile(rf"^\t*{re.escape(word)}$", re.MULTILINE).search(text, at):
            at = end.end()
    return at


def comment_ranges(text: str, syntax: Syntax) -> Iterator[tuple[int, int]]:
    """Start and end offsets of the comments, leaving out strings and heredoc bodies."""
    token = re.compile(
        rf"(?P<literal>{syntax.literals})|(?P<line>{syntax.line})|(?P<open>{syntax.opener})"
        rf"|(?P<heredoc>{syntax.heredoc})|(?P<newline>\n)",
        re.DOTALL,
    )
    at, heredocs = 0, []
    while m := token.search(text, at):
        at = m.end()
        if m["line"]:
            newline = text.find("\n", at)
            at = newline if newline >= 0 else len(text)
            yield m.start(), at
        elif m["open"]:
            # An opener that never closes is text, such as a glob in markup.
            if end := block_end(text, m.start(), m["open"], syntax):
                at = end
                yield m.start(), at
        elif m["heredoc"]:
            heredocs.append(m["heredoc"].lstrip("<").removeprefix("-").strip(" \t\\'\""))
        elif m["newline"] and heredocs:
            at = after_heredocs(text, at, heredocs)
            heredocs = []


def comment_spans(text: str, syntax: Syntax) -> list[tuple[int, int]]:
    ranges = list(comment_ranges(text, syntax))
    code, at = "", 0
    for start, end in ranges:
        code += text[at:start] + "\n" * text.count("\n", start, end)
        at = end
    code_lines = ["".join(line.split()) for line in (code + text[at:]).split("\n")]
    comments = []
    for start, end in ranges:
        first = text.count("\n", 0, start) + 1
        last = first + text.count("\n", start, end)
        before, after = code_lines[first - 1], code_lines[last - 1]
        # The braces are those of a JSX comment.
        alone = before in ("", "{}") if first == last else before in ("", "{") and after in ("", "}")
        comments.append(Comment(first, last, alone, text[start:end].split("\n")))
    return long_blocks(comments, syntax.rust_sections)


SYNTAXES = {
    ".kt": KOTLIN, ".kts": KOTLIN, ".rs": RUST, ".ml": OCAML, ".mli": OCAML,
    ".ts": JS, ".tsx": JS, ".js": JS, ".jsx": JS, ".mjs": JS, ".cjs": JS,
    ".astro": ASTRO, ".sh": SHELL, ".c": C, ".h": C,
}  # fmt: skip


def find_spans(suffix: str, text: str) -> list[tuple[int, int]]:
    return python_spans(text) if suffix == ".py" else comment_spans(text, SYNTAXES[suffix])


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
    if path.suffix not in {".py", *SYNTAXES} or not path.is_file():
        return 0
    text = path.read_text(errors="replace")
    spans = find_spans(path.suffix, text)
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
