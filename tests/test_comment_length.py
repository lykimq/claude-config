"""Run the comment-limit hook as Claude Code does after a Write."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = (
    Path(__file__).resolve().parent.parent
    / "plugins"
    / "comment-limit"
    / "hooks"
    / "check_comment_length.py"
)


def exit_code(path: Path, text: str) -> int:
    path.write_text(text)
    payload = {"tool_input": {"file_path": str(path), "content": text}}
    return subprocess.run(
        [sys.executable, "-I", str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
    ).returncode


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("a.py", 'def f():\n    """a\n    b\n    c\n    """\n'),
        ("a.kt", "val x = 1\n/**\n * a\n * b\n * c\n */\n"),
        ("a.rs", "use x;\n/// a\n/// b\n/// c\nfn f() {}\n"),
        ("a.ml", "let x = 1\n(* a\n   b (* nested *)\n   c *)\n"),
        ("a.ml", "let x = 1\n(* a\n\n   b\n   c *)\n"),
        ("a.mli", "val x : int\n(** a *)\n(** b *)\n(** c *)\n"),
        ("a.ts", "let x = 1;\n// a\n// b\n// c\n"),
        ("a.tsx", "<p>\n  {/* a\n  b\n  c */}\n</p>\n"),
        ("a.js", "let x = 1;\n/**\n * a\n * b\n * c\n */\n"),
        ("a.astro", "---\n// a\n// b\n// c\n---\n"),
        ("a.sh", "x=1\n# a\n# b\n# c\n"),
        ("a.c", "int x;\n/* a\n * b\n * c */\n"),
        ("a.kt", "val x = 1\n/* a /* n */ x\nb\nc\n*/\n"),
        ("a.rs", "use x;\n/// # Errors\n/// a\n/// # Notes\n/// b\n/// c\n"),
        ("a.mli", "type t = {\n  a : int; (** a\n    b\n    c *)\n}\n"),
        ("a.astro", "---\n---\n<!-- a\nb\nc -->\n"),
        ("a.sh", "x=$((1 << FOO))\n# a\n# b\n# c\n"),
        ("a.sh", "echo 'a <<EOF'\n# a\n# b\n# c\n"),
        ("a.sh", "# cat <<EOF\nx=1\n# a\n# b\n# c\ncat <<EOF\nz\nEOF\n"),
        ("a.sh", "x=$'it\\'s'\n# a\n# b\n# c\ny='z'\n"),
        ("a.js", 's.replace(/`/g, "");\n// a\n// b\n// c\nlet t = `x`;\n'),
        ("a.astro", "---\n---\n<!-- src/**/x\nb\nc\nd -->\n"),
        ("a.rs", 'let x = br"\\";\n// a\n// b\n// c\nlet y = "z";\n'),
        ("a.rs", "use x;\n/// # Errors\n/// a\n// b\n// c\n// d\nfn f() {}\n"),
        ("a.rs", "use x;\n/// <b>a</b>\n/// <i>b</i>\n/// <u>c</u>\n"),
        ("a.ts", "f();\n/// # Examples\n/// a\n/// b\n/// c\n"),
        ("a.ml", "let x = 1\n(* a *) (* b *)\n(* c *) (* d *)\n(* e *) (* f *)\n"),
    ],
)
def test_three_lines_are_blocked(tmp_path: Path, name: str, text: str) -> None:
    assert exit_code(tmp_path / name, text) == 2


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("a.rs", "use x;\n/// a\n/// b\n///\n/// # Errors\n///\n/// c\nfn f() {}\n"),
        ("a.ml", "(*\n  licence\n  licence\n  licence\n*)\nlet x = 1\n"),
        ("a.mli", "val x : int\n(** a\n    b *)\n"),
        ("a.js", "let x = 1;\n/** a */ f();\ng();\nh();\n/** b */\n"),
        ("a.sh", "cat <<'EOF'\n# a\n# b\n# c\nEOF\n"),
        ("a.sh", "cat <<\\EOF\n# a\n# b\n# c\nEOF\n"),
        ("a.sh", "cat <<A <<'B-X'\nA\n# a\n# b\n# c\nB-X\n"),
        ("a.sh", "awk '\n# a\n# b\n# c\n'\n"),
        ("a.sh", "x=1\n# a\n# b\n# shellcheck disable=SC1\ny=2\n"),
        (
            "a.ts",
            "f();\n/// <reference a />\n/// <reference b />\n/// <reference c />\n",
        ),
        ("a.ts", "const x = `\n// a\n// b\n// c\n`;\n"),
        ("a.rs", "use x;\n/// a\n///\n/// b\nfn f() {}\n"),
        ("a.rs", 'let x = r#"\n// a\n// b\n// c\n"#;\n'),
        ("a.ml", 'let x = 1\n(* glob "(*" *)\nlet a = 1\nlet b = 1\nlet c = 1\n'),
        (
            "a.ml",
            "let x = 1\n(* a *) let a = 1\n(* b *) let b = 1\n(* c *) let c = 1\n",
        ),
        ("a.sh", "#!/bin/sh\n# usage\n# usage\n"),
        ("a.ts", 'f();\nlet b = s.replace(/\\/*$/, "");\ng();\nh();\ni();\n'),
        ("a.js", 's.replace(/`/g, "");\nlet t = `\n// a\n// b\n// c\n`;\n'),
        ("a.tsx", "f();\n<p>image/* files</p>\n<p>a</p>\n<p>b</p>\n<p>c</p>\n"),
        ("a.astro", "---\n---\n<p>a /* b</p>\n<p>a</p>\n<p>b</p>\n<p>c</p>\n"),
        (
            "a.rs",
            "use x;\n/// a\n///\n/// # Examples\n/// ```\n/// # use a::b;\n/// c\n/// d\n/// e\n/// ```\n",
        ),
        ("a.rs", 'f();\nlet x = br#"say " x\n// a\n// b\n// c\n"#;\n'),
        ("a.kt", 'f()\nval s = "${m["/*"]}"\ng()\nh()\n/** a */\n'),
        ("a.sh", "cat <<EOF \\\n  | tee x\n# a\n# b\n# c\nEOF\n"),
        ("a.sh", 'm="$(cat <<\'EOF\'\n5" wide\n# a\n# b\n# c\nEOF\n)"\n'),
    ],
)
def test_allowed_comments_pass(tmp_path: Path, name: str, text: str) -> None:
    assert exit_code(tmp_path / name, text) == 0
