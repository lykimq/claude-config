"""PreToolUse hook on Bash: deny shell writes from the read-only plugin agents.

Guards against mistakes, not a hostile command, like git_safety.py.
"""

import json
import os
import re
import shlex
import sys

sys.path.insert(
    0, os.path.dirname(os.path.abspath(__file__))
)  # -I drops the script folder
from git_safety import answer

# Plugin agents with a Bash tool that must not write, by `agent_type` without its `plugin:` prefix.
# `doc-writer` edits docs; `codebase-guide` and `researcher` have no Bash; qa `explorer` edits only through Edit.
READ_ONLY_AGENTS = {
    "code-auditor", "design-auditor", "docs-auditor", "invariant-finder", "perf-auditor",
    "security-auditor", "test-auditor", "doc-reviewer", "verifier", "statistician",
    "commit-planner", "explorer",
}  # fmt: skip
# Build and cache folders a profiler or test run fills; the perf-auditor prompt allows them.
BUILD_DIRS = {"target", ".pytest_cache", "build"}
BUILD_WRITERS = {"perf-auditor"}
DEVICES = {"/dev/null", "/dev/stderr", "/dev/stdout", "/dev/tty"}
WRITERS = {
    "rm", "rmdir", "mv", "cp", "touch", "mkdir", "truncate", "chmod", "chown", "ln", "tee",
    "install", "shred", "unlink", "rsync", "patch",
}  # fmt: skip
GIT_WRITES = {"add", "commit", "rm", "mv", "restore", "apply", "stash"}
FIND_WRITES = {"-delete", "-fprint", "-fprint0", "-fprintf", "-fls"}
FIND_RUNS = {"-exec", "-execdir", "-ok", "-okdir"}
LAUNCHERS = {"env", "sudo", "time", "nice", "command", "xargs", "timeout", "nohup"}
LAUNCHER_VALUE_OPTIONS = {"-u", "-g", "-n", "-C", "-s", "-k", "-U", "-I"}
KEYWORDS = {"then", "do", "else", "elif", "if", "while", "until", "{", "}", "!"}
SHELLS = {"bash", "sh", "zsh", "dash"}
PYTHON_WRITES = re.compile(
    r"write_text|write_bytes|unlink|rmtree|shutil\.|subprocess|\.mkdir\(|\.touch\("
    + r"|os\.(remove|rename|replace|truncate|mkdir|makedirs|system)"
    + r"|open\([^)]*['\"][^'\"]*[wax+]|mode\s*=\s*['\"][wax+]"
)
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*\+?=")
SEPARATOR_CHARS = set(";&|()")
OPERATOR_CHARS = SEPARATOR_CHARS | set("<>")
MAX_DEPTH = 3


def allowed_path(path: str, agent: str) -> bool:
    if path in DEVICES:
        return True
    clean = os.path.normpath(path)
    parts = clean.split(os.sep)
    return (
        agent in BUILD_WRITERS
        and not clean.startswith(("..", os.sep))
        and len(parts) > 1
        and parts[0] in BUILD_DIRS
    )


def word_of(token: str) -> str:
    """The token without its quotes; a quoted `>` gets a `\\` so it is not read as an operator."""
    body = token[1:-1] if len(token) > 1 and token[0] == token[-1] in "'\"" else token
    quoted_operator = body != token and body and set(body) <= OPERATOR_CHARS
    return "\\" + body if quoted_operator else body


def split_words(script: str) -> list[str]:
    # Quotes are kept by posix=False so word_of can tell `'>'` from `>`; comments are
    # off because the shell runs the next line after a `#` comment.
    lexer = shlex.shlex(script.replace("\n", ";"), posix=False, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    return [word_of(token) for token in lexer]


def commands(words: list[str]) -> list[list[str]]:
    found: list[list[str]] = [[]]
    for word in words:
        if set(word) <= SEPARATOR_CHARS:
            found.append([])
        else:
            found[-1].append(word)
    return [c for c in found if c]


def redirect_target(words: list[str], i: int) -> str | None:
    """The file written by the redirect operator at words[i], or None for `2>&1` and the like."""
    op = words[i]
    if ">" not in op or set(op) - OPERATOR_CHARS:
        return None
    if op.endswith("&") and i + 1 < len(words) and re.fullmatch(r"\d+|-", words[i + 1]):
        return None  # a descriptor copy, not a file
    return words[i + 1] if i + 1 < len(words) else "(nothing)"


def strip_launchers(words: list[str]) -> list[str]:
    while words and (
        ASSIGNMENT.match(words[0])
        or words[0] in KEYWORDS
        or os.path.basename(words[0]) in LAUNCHERS
    ):
        is_launcher = os.path.basename(words[0]) in LAUNCHERS
        words = words[1:]
        while (
            is_launcher and words and (words[0].startswith("-") or words[0].isdigit())
        ):
            takes_value = words[0] in LAUNCHER_VALUE_OPTIONS
            words = words[2:] if takes_value else words[1:]
    return words


def git_subcommand(args: list[str]) -> str:
    skip = False
    for arg in args:
        if skip:
            skip = False
        elif arg in ("-C", "-c"):
            skip = True
        elif not arg.startswith("-"):
            return arg
    return ""


def is_git_read_form(sub: str, args: list[str]) -> bool:
    rest = args[args.index(sub) + 1 :]
    if sub == "stash":
        return bool(rest) and rest[0] in ("list", "show")
    if sub == "apply":
        return bool({"--check", "--stat", "--numstat", "--summary"} & set(rest))
    return False


def c_script(args: list[str], flag: str) -> str | None:
    """The script given to a `-c` style flag (`-c`, `-lc`), or None."""
    for i, arg in enumerate(args[:-1]):
        if re.fullmatch(flag, arg):
            return args[i + 1]
    return None


def write_in_command(words: list[str], agent: str, depth: int) -> str | None:
    words = strip_launchers(words)
    if not words:
        return None
    program, args = os.path.basename(words[0]), words[1:]
    operands = [a for a in args if not a.startswith("-")]
    if program in WRITERS:
        if (
            agent in BUILD_WRITERS
            and operands
            and all(allowed_path(a, agent) for a in operands)
        ):
            return None
        return program
    if program == "dd" and any(a.startswith("of=") for a in args):
        return "dd of="
    if program in ("sed", "perl") and any(
        re.fullmatch(r"-[a-zA-Z]*i\S*|--in-place\S*", a) for a in args
    ):
        return f"{program} -i"
    if program == "find":
        written = FIND_WRITES & set(args)
        if written:
            return f"find {min(written)}"
        for i, arg in enumerate(args):
            if arg in FIND_RUNS:
                return write_in_command(args[i + 1 :], agent, depth)
    sub = git_subcommand(args) if program == "git" else ""
    if sub in GIT_WRITES and not is_git_read_form(sub, args):
        return f"git {sub}"
    if program in SHELLS:
        script = c_script(args, r"-[a-zA-Z]*c[a-zA-Z]*")
        return find_write(script, agent, depth + 1) if script else None
    if program.startswith("python"):
        code = c_script(args, "-c")
        return "python -c" if code and PYTHON_WRITES.search(code) else None
    return None


def find_write(script: str, agent: str, depth: int = 0) -> str | None:
    """The first write in a shell script, as a short name, or None."""
    if depth > MAX_DEPTH:
        raise ValueError("shell -c nested too deeply")
    words = split_words(script)
    for i in range(len(words)):
        target = redirect_target(words, i)
        if target is not None and not allowed_path(target, agent):
            return f"redirect to {target}"
    for command in commands(words):
        found = write_in_command(command, agent, depth)
        if found:
            return found
    return None


def main() -> None:
    shown = ""
    mode = None
    try:
        shown = raw = sys.stdin.read()
        payload = json.loads(raw)
        mode = payload.get("permission_mode")
        agent = str(payload.get("agent_type") or "").rpartition(":")[2]
        command = payload["tool_input"].get("command")
        if agent not in READ_ONLY_AGENTS or command is None:
            return
        if not isinstance(command, str):
            raise TypeError(f"command is not a string: {command!r}")
        shown = command
        found = find_write(command, agent)
    except Exception as err:  # noqa: BLE001  any failure must ask: exit 1 lets the command run
        answer("ask", f"readonly-agents could not check ({err!r}): {shown[:500]}", mode)
        return
    if found:
        answer(
            "deny",
            f"readonly-agents: `{found}` writes files, and {agent} is a read-only agent. "
            + "Report the finding instead, or ask the main session to run it.",
            mode,
        )


if __name__ == "__main__":
    main()
