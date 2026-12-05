"""PreToolUse hook on Bash: deny git calls that rewrite or publish history.

Deny rules match only a command's start; this guards against mistakes, not a hostile command.
"""

import json
import os
import posixpath
import re
import sys

BLOCKED_SUBCOMMANDS = {"push", "merge", "rebase", "reset", "tag"}
BLOCKED_LONG = {
    "commit": ("--amend", "--no-verify", "--author", "--all"),
    "add": ("--all", "--no-ignore-removal", "--update"),
}
BLOCKED_SHORT = {"commit": "an", "add": "Au"}
# Short commit options with a value: letters after them are the value, not flags.
VALUE_SHORT = {"commit": "mFcCtSu"}
# Of those, the ones whose value may be the next word (-S and -u take it only attached).
NEXT_WORD_VALUE = {"commit": "mFcCt"}
VALUE_LONG = {
    "commit": {
        "--message", "--file", "--reuse-message", "--reedit-message", "--template",
        "--trailer", "--date", "--cleanup", "--fixup", "--squash", "--pathspec-from-file",
    },
}  # fmt: skip
# Normalised paths that take every change, as `add -A` or `commit -a` do.
BLOCKED_PATHSPECS = {".", "*", "/"}
PATHSPEC_SUBCOMMANDS = {"add", "commit"}
# Global options of git that take the next word as their value.
GLOBAL_WITH_VALUE = {
    "-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix",
    "--config-env", "--attr-source",
}  # fmt: skip
# Programs that run a script given as an argument; `script -c` runs one too.
SHELLS = {
    "sh", "bash", "zsh", "dash", "ksh", "mksh", "ash", "fish", "csh", "tcsh", "script",
}  # fmt: skip
# Stands for the output of `$(...)`, backticks or `<(...)`, which the hook cannot know.
SUBSTITUTED = "\0substituted\0"
WRAPPERS = {
    "sudo", "env", "nohup", "timeout", "xargs", "nice", "ionice", "time", "command",
    "exec", "stdbuf", "uv", "uvx", "find", "parallel", "flock", "watch",
}  # fmt: skip
# Words that may come before a command's program.
KEYWORDS = {"do", "then", "else", "elif", "if", "while", "until", "!", "{"}
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=.*", re.DOTALL)
# Long options git accepts by a unique prefix, so a prefix this long counts as the option.
MIN_PREFIX = 4
WORD_END = " \t\r\n;&|()<>"


def is_long(name: str, option: str) -> bool:
    """True when `name` is the long option or a prefix git accepts for it."""
    return name == option or (len(name) >= MIN_PREFIX and option.startswith(name))


def blocked_option(sub: str, word: str) -> tuple[str | None, bool]:
    """The rule a word after `git <sub>` breaks, and whether the next word is its value."""
    if word.startswith("--"):
        name = word.split("=", 1)[0]
        for option in BLOCKED_LONG.get(sub, ()):
            if is_long(name, option):
                return f"git {sub} {option}", False
        takes_value = any(is_long(name, o) for o in VALUE_LONG.get(sub, ()))
        return None, "=" not in word and takes_value
    letters = word[1:]
    for k, letter in enumerate(letters):
        if letter in BLOCKED_SHORT.get(sub, ""):
            return f"git {sub} -{letter}", False
        if letter in VALUE_SHORT.get(sub, ""):
            ends_word = k == len(letters) - 1
            return None, ends_word and letter in NEXT_WORD_VALUE.get(sub, "")
    return None, False


def check_git_call(args: list[str], cwd: str) -> str | None:
    """The rule broken by `git <args>` run in cwd, or None."""
    i = 0
    skips_hooks = False
    while i < len(args) and args[i].startswith("-"):
        if args[i] == "--":
            return None
        if args[i] == "-C" and i + 1 < len(args):
            cwd = posixpath.join(cwd, expand(args[i + 1], cwd))
        if args[i] in ("-c", "--config-env") and i + 1 < len(args):
            skips_hooks |= redirects_hooks(args[i + 1])
        elif args[i].startswith("--config-env="):
            skips_hooks |= redirects_hooks(args[i].split("=", 1)[1])
        i += 2 if args[i] in GLOBAL_WITH_VALUE else 1
    if i >= len(args):
        return None
    sub, rest = args[i], args[i + 1 :]
    sub = "add" if sub == "stage" else sub  # git's own synonym
    if sub in BLOCKED_SUBCOMMANDS:
        return f"git {sub}"
    if sub == "commit" and skips_hooks:
        return "git -c core.hooksPath commit"  # same effect as --no-verify
    paths: list[str] = []
    is_value = False
    for k, word in enumerate(rest):
        if is_value:
            is_value = False
        elif word == "--":
            paths += rest[k + 1 :]
            break
        elif word.startswith("-") and len(word) > 1:
            reason, is_value = blocked_option(sub, word)
            if reason:
                return reason
        else:
            paths.append(word)
    if sub in PATHSPEC_SUBCOMMANDS:
        return next((f"git {sub} {p}" for p in paths if is_whole_tree(p, cwd)), None)
    return None


def redirects_hooks(setting: str) -> bool:
    """True for a `-c` or `--config-env` value that sets core.hooksPath (git config names ignore case)."""
    return setting.lower().startswith("core.hookspath")


def is_whole_tree(path: str, cwd: str) -> bool:
    """True for a path that takes a whole tree: `.`, `../..`, `./*`, `:/`, cwd or above it."""
    if path.startswith(":"):
        return True
    # `$(...)/src/a.py` names a file; `$(...)` or `$(...)/..` may name any tree.
    if SUBSTITUTED in path and path.rsplit(SUBSTITUTED, 1)[1].strip("/") in (
        "",
        ".",
        "..",
    ):
        raise ValueError(
            f"the path {path!r} comes from a substitution git-safety cannot see"
        )
    path = expand(path, cwd)
    norm = posixpath.normpath(posixpath.join(cwd, path))
    if posixpath.basename(norm) in ("*", "**"):
        norm = posixpath.dirname(norm) or "."
    if posixpath.isabs(norm) and cwd:
        here = posixpath.normpath(cwd)
        return here == norm or here.startswith(norm.rstrip("/") + "/")
    return norm in BLOCKED_PATHSPECS or all(part == ".." for part in norm.split("/"))


def expand(path: str, cwd: str) -> str:
    """The path with a leading `~`, `$HOME` or `$PWD` replaced, when that value is known."""
    home = os.environ.get("HOME", "")
    for prefix, value in (
        ("${PWD}", cwd),
        ("$PWD", cwd),
        ("${HOME}", home),
        ("$HOME", home),
    ):
        if value and path.startswith(prefix):
            return value + path[len(prefix) :]
    if home and (path == "~" or path.startswith("~/")):
        return home + path[1:]
    return path


class Scanner:
    """Splits shell text into simple commands, including those inside `$(...)` and backticks."""

    def __init__(self, text: str) -> None:
        self.text: str = text
        self.commands: list[list[str]] = []
        # Heredoc bodies, each with the command (by identity) that reads it on stdin.
        self.stdin: list[tuple[list[str], str]] = []
        # Ids of commands the outer shell runs itself: only their `cd` moves later commands.
        self.top_level: set[int] = set()

    def script(self, i: int, stop: str) -> int:
        """Scan commands from i up to an unmatched `stop` (or the end); return the index after it."""
        text = self.text
        words: list[str] = []
        word: list[str] | None = None
        heredocs: list[tuple[list[str], str, bool, bool]] = []
        depth = 0
        target = (
            ""  # "redirect" or "herestring": what the next word is, if not an argument
        )

        def add(part: str) -> None:
            nonlocal word
            if word is None:
                word = []
            word.append(part)

        def end_word() -> None:
            nonlocal word, target
            if word is not None:
                if target == "herestring":
                    self.stdin.append((words, "".join(word)))
                elif not target:
                    words.append("".join(word))
                word, target = None, ""

        def end_command() -> None:
            nonlocal words
            end_word()
            if words:
                self.commands.append(words)
                if not stop and depth == 0:
                    self.top_level.add(id(words))
            words = []

        while i < len(text):
            c = text[i]
            if stop and depth == 0 and text.startswith(stop, i):
                end_command()
                return i + len(stop)
            if stop == "`" and text.startswith("\\`", i):
                # Backticks nested in backticks are written escaped.
                i = self.script(i + 2, "\\`")
                add(SUBSTITUTED)
            elif text.startswith("$'", i):  # ANSI-C quoting: backslash escapes a quote
                end = i + 2
                while end < len(text) and text[end] != "'":
                    end += 2 if text[end] == "\\" else 1
                if end >= len(text):
                    raise ValueError(f"unclosed $' at {i}")
                add(text[i + 2 : end])
                i = end + 1
            elif c == "\\":
                if text[i + 1 : i + 2] != "\n":
                    add(text[i + 1 : i + 2])
                i += 2
            elif c == "'":
                end = text.find("'", i + 1)
                if end < 0:
                    raise ValueError(f"unclosed ' at {i}")
                add(text[i + 1 : end])
                i = end + 1
            elif c == '"':
                i, part = self.quoted(i + 1, '"', len(text))
                add(part)
            elif text.startswith("$(", i):
                i = self.script(i + 2, ")")
                add(SUBSTITUTED)
            elif c == "`":
                i = self.script(i + 1, "`")
                add(SUBSTITUTED)
            elif c == "#" and word is None:
                end = text.find("\n", i)
                i = len(text) if end < 0 else end
            elif c == "\n":
                end_command()
                i += 1
                for owner, delimiter, quoted, dash in heredocs:
                    i, body = self.heredoc(i, delimiter, quoted, dash)
                    self.stdin.append((owner, body))
                heredocs.clear()
            elif text.startswith("<<<", i):
                end_word()
                target = "herestring"
                i += 3
            elif text.startswith("<<", i):
                end_word()
                i, (delimiter, quoted, dash) = self.heredoc_opener(i + 2)
                heredocs.append((words, delimiter, quoted, dash))
            elif c in "<>" and text.startswith("(", i + 1):  # process substitution
                i = self.script(i + 2, ")")
                add(SUBSTITUTED)
            elif c in "<>" or text.startswith("&>", i):
                # A redirection: its fd (`2>`) and target are no arguments; `&` in it is no separator.
                if word is not None and "".join(word).isdigit():
                    word = None
                end_word()
                i += 1
                while text[i : i + 1] in ("<", ">", "&"):
                    i += 1
                target = "redirect"
            elif c in ";&|()":
                end_command()
                if c == "(":
                    depth += 1
                elif c == ")" and depth:
                    depth -= 1
                i += 1
            elif c in " \t\r":
                end_word()
                i += 1
            else:
                add(c)
                i += 1
        if stop:
            raise ValueError(f"unclosed {stop!r}")
        end_command()
        return i

    def quoted(self, i: int, end: str, limit: int) -> tuple[int, str]:
        """Scan double-quoted text (end '"') or an unquoted heredoc body (end '') up to limit."""
        text = self.text
        out: list[str] = []
        while i < limit:
            c = text[i]
            if end and c == end:
                return i + 1, "".join(out)
            if c == "\\":
                out.append(text[i + 1 : i + 2])
                i += 2
            elif text.startswith("$(", i):
                i = self.script(i + 2, ")")
                out.append(SUBSTITUTED)
            elif c == "`":
                i = self.script(i + 1, "`")
                out.append(SUBSTITUTED)
            else:
                out.append(c)
                i += 1
        if end:
            raise ValueError(f"unclosed {end} ")
        return i, "".join(out)

    def heredoc_opener(self, i: int) -> tuple[int, tuple[str, bool, bool]]:
        """Read `-WORD`, `'WORD'` or `\\WORD` after `<<`: (index after, (word, quoted, dash))."""
        text = self.text
        dash = text.startswith("-", i)
        i += 1 if dash else 0
        while text[i : i + 1] in (" ", "\t"):
            i += 1
        delimiter, quoted = "", False
        while i < len(text) and text[i] not in WORD_END:
            if text[i] in "'\"":
                end = text.find(text[i], i + 1)
                if end < 0:
                    raise ValueError(f"unclosed heredoc delimiter at {i}")
                delimiter, quoted, i = delimiter + text[i + 1 : end], True, end + 1
            elif text[i] == "\\":
                delimiter, quoted, i = delimiter + text[i + 1 : i + 2], True, i + 2
            else:
                delimiter, i = delimiter + text[i], i + 1
        if not delimiter:
            raise ValueError(f"heredoc without a delimiter at {i}")
        return i, (delimiter, quoted, dash)

    def heredoc(
        self, i: int, delimiter: str, quoted: bool, dash: bool
    ) -> tuple[int, str]:
        """Skip a heredoc body at i: (index after, body); an unquoted one runs substitutions."""
        text, start = self.text, i
        body_end = after = -1
        while i < len(text):
            end = text.find("\n", i)
            end = len(text) if end < 0 else end
            line = text[i:end]
            if (line.lstrip("\t") if dash else line) == delimiter:
                body_end, after = i, min(end + 1, len(text))
                break
            i = end + 1
        # `((x<<1))` also looks like an opener; the lines after it must not be skipped.
        if after < 0:
            raise ValueError(f"heredoc {delimiter!r} has no end line")
        if not quoted:
            _ = self.quoted(start, "", body_end)
        return after, text[start:body_end]


def basename(word: str) -> str:
    return word.rsplit("/", 1)[-1]


def nested_scripts(words: list[str], stdin: str | None) -> list[str]:
    """Scripts a simple command runs through a shell (`bash -lc '...'`, `bash <<EOF`) or `eval`."""
    start = 0
    while start < len(words) and (
        words[start] in KEYWORDS or ASSIGNMENT.fullmatch(words[start])
    ):
        start += 1
    words = words[start:]
    if not words:
        return []
    if basename(words[0]) not in WRAPPERS:
        return runs(program_name(words[0]), words[1:], stdin, is_program=True)
    # A wrapper's own options and values come first: take the first shell or eval after it.
    for at, word in enumerate(words[1:], 1):
        if program_name(word) in SHELLS or word == "eval":
            return runs(program_name(word), words[at + 1 :], stdin, is_program=False)
    return []


def program_name(word: str) -> str:
    """The program a word names; a relative path such as `tools/script` is a local file."""
    return word if "/" in word and not word.startswith("/") else basename(word)


def runs(name: str, args: list[str], stdin: str | None, is_program: bool) -> list[str]:
    """Scripts that `name args` runs, when it is `eval` or a shell."""
    if name == "eval":
        return [" ".join(args)]
    if name not in SHELLS:
        return []
    k = 0
    while k < len(args):
        word, short = args[k], not args[k].startswith("--")
        if word in ("--version", "--help"):
            return []
        if not word.startswith(("-", "+")):
            return []  # a script file: its own words are data, what it runs is not seen
        if short and "c" in word:
            return args[k + 1 : k + 2]  # later words are $0, $1...: data
        if short and "s" in word:
            break
        k += 2 if short and word[-1] in "oO" else 1  # `-euo pipefail`: o takes a value
    if stdin is not None:
        return [stdin]
    if is_program:
        raise ValueError(
            f"{name} reads a script from stdin, which git-safety cannot see"
        )
    return []


def check(command: str, cwd: str = "") -> str | None:
    """The first rule the command breaks, or None; ValueError when it cannot be parsed."""
    scanner = Scanner(command)
    _ = scanner.script(0, "")
    for words in scanner.commands:
        if words[0] == "cd" and len(words) > 1 and id(words) in scanner.top_level:
            cwd = posixpath.join(cwd, expand(words[1], cwd))
        stdin = next((body for owner, body in scanner.stdin if owner is words), None)
        for script in nested_scripts(words, stdin):
            reason = check(script, cwd)
            if reason:
                return reason
        for i, word in enumerate(words):
            if basename(word) == "git":
                reason = check_git_call(words[i + 1 :], cwd)
                if reason:
                    return reason
    return None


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


def main() -> None:
    shown = ""
    try:
        shown = raw = sys.stdin.read()
        payload = json.loads(raw)
        command = payload["tool_input"].get("command")
        if command is None:  # a Monitor on a WebSocket runs no command
            return
        if not isinstance(command, str):
            raise TypeError(f"command is not a string: {command!r}")
        shown = command
        reason = check(command, str(payload.get("cwd") or ""))
    except Exception as err:  # noqa: BLE001  any failure must ask: exit 1 lets the command run
        print(decision("ask", f"git-safety could not check ({err!r}): {shown[:500]}"))
        return
    if reason:
        note = "is not allowed (CLAUDE.md, Git); leave history changes to the user."
        print(decision("deny", f"git-safety: `{reason}` {note}"))


if __name__ == "__main__":
    main()
