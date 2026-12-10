"""PreToolUse hook on Bash: ask before risky in-place edits by script, deny gradlew beside
`make gradle` and adb steps the android-ui skill makes. Guards against habit, not attack."""

import itertools
import json
import os
import posixpath
import re
import shlex
import subprocess
import sys
from typing import NamedTuple

sys.path.insert(
    0, os.path.dirname(os.path.abspath(__file__))
)  # -I drops the script folder
from git_safety import (
    GLOB,
    SHELLS,
    SUBSTITUTED,
    Scanner,
    Verdict,
    ask,
    basename,
    decision,
    deny,
    expand,
    find_exec_starts,
    launched_index,
    nested_scripts,
)

MAX_DEPTH = 3
PYTHON = re.compile(r"python(3(\.\d+)?)?")
# Calls that write or move a file from Python.
PYTHON_WRITES = re.compile(
    r"write_text|write_bytes|inplace\s*=\s*(True|1)|os\.(replace|rename)|shutil\.(copy\w*|move)"
    + r"|open\([^)]*,\s*(mode\s*=\s*)?['\"][^'\"]*[wax+][^'\"]*['\"]"
    + r"|\.open\(\s*(mode\s*=\s*)?['\"][^'\"]*[wax+][^'\"]*['\"]"
)
# A string literal naming a source or doc file (also a glob such as `**/*.kt`).
SOURCE_PATH = re.compile(
    r"['\"]([^'\"\n]*\.(py|kt|kts|java|rs|ml|mli|md|json|toml|ya?ml|xml|gradle|sh|txt))['\"]"
)
SED_LONG_VALUES = ("--expression", "--file", "--line-length")
PERL_NUMBER = re.compile(r"(?<=0)(x[0-9a-fA-F]+|[0-7]+)|(?<=l)[0-7]+")
AWK_VALUE_OPTIONS = {"-i", "--include", "-f", "--file", "-e", "--source", "-v", "-F"}
GRADLE_TARGET = re.compile(r"^gradle:", re.MULTILINE)
# adb options before the subcommand that take a value.
ADB_VALUE_OPTIONS = {"-s", "-t", "-H", "-P", "-L"}
# `adb shell input <action>`: the android-ui step that does it, or None to ask.
INPUT_STEPS = {
    "text": "type:TEXT",
    "keyevent": "key:KEY",
    "press": "key:KEY",
    "swipe": "swipe:up (or down, left, right)",
    "tap": None,
}
INPUT_SOURCES = {
    "keyboard", "mouse", "joystick", "touchnavigation", "touchpad", "trackball",
    "stylus", "dpad", "gesture", "touchscreen", "gamepad", "rotaryencoder",
}  # fmt: skip
# An in-place edit of more files than this in one command asks (a bulk edit).
MAX_EDITED_FILES = 5
EDIT_REASON = (
    "Prefer the Edit or Write tool, so the change shows as a diff; edits of up to "
    + f"{MAX_EDITED_FILES} committed files git can restore, and files under /tmp/, run "
    + "without asking."
)
GRADLE_REASON = (
    "runs gradlew directly, and its Makefile has a gradle target that sets JAVA_HOME and "
    + 'ANDROID_HOME. Run `make gradle ARGS="<tasks>"` there instead (or `make verify`).'
)


def full_path(path: str, cwd: str) -> str:
    return posixpath.normpath(posixpath.join(cwd, expand(path, cwd)))


def in_tmp(path: str, cwd: str) -> bool:
    return full_path(path, cwd).startswith("/tmp/")


class Edit(NamedTuple):
    """An in-place edit: the tool, its files outside /tmp/ as full paths, and whether the
    hook cannot tell which files it edits."""

    tool: str
    files: list[str]
    unknown: bool


def edit(tool: str, files: list[str], cwd: str) -> Edit:
    # No file named means xargs or stdin adds them; `$x`, `$(...)`, globs and `{}` expand later.
    unknown = not files or any(
        SUBSTITUTED in f or "$" in f or "{}" in f or GLOB.search(f) for f in files
    )
    paths = [full_path(f, cwd) for f in files] if not unknown else []
    return Edit(tool, [p for p in paths if not p.startswith("/tmp/")], unknown)


def not_restorable(files: list[str]) -> str | None:
    """The first file git cannot bring back as it is now (untracked, ignored, changed since
    the last commit, or outside the repository), or None."""
    try:
        found = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "-C", posixpath.dirname(files[0])]
            + ["status", "--porcelain=v1", "--ignored", "-z", "--", *files],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
        )
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return files[0]
    if found.returncode != 0:
        return files[0]
    entry = found.stdout.split("\0")[0]
    return entry[3:] if entry else None


def edits_verdict(edits: list[Edit]) -> Verdict | None:
    """Ask when the edits of one command are risky; None when git can undo them all."""
    if not edits:
        return None
    tools = ", ".join(sorted({e.tool for e in edits}))
    files = sorted({f for e in edits for f in e.files})
    if any(e.unknown for e in edits):
        risk = "on files the hook cannot see (xargs, a variable, a substitution, a glob or find)"
    elif len(files) > MAX_EDITED_FILES:
        risk = f"on {len(files)} files in one command, a bulk edit (CLAUDE.md, Editing files)"
    elif files and (lost := not_restorable(files)):
        risk = f"on {lost}, which is untracked, ignored, outside the repository or has uncommitted changes, so git cannot undo the edit"
    else:
        return None
    return ask(f"{tools} edits in place {risk}. {EDIT_REASON}")


def short_options(
    args: list[str],
    value_letters: str,
    rest_letters: str = "",
    long_values: tuple[str, ...] = (),
    permute: bool = False,
) -> tuple[set[str], list[str]]:
    """The options and the operands; with permute (GNU sed) options may follow operands."""
    # value_letters and long_values take the next word when not attached; rest_letters
    # and `i` (a backup suffix) take only the rest of the word.
    letters: set[str] = set()
    operands: list[str] = []
    k = 0
    while k < len(args):
        word = args[k]
        if word == "--":
            k += 1
            break
        if not word.startswith("-") or word == "-":
            if not permute:
                break
            operands.append(word)
            k += 1
            continue
        k += 1
        if word.startswith("--"):
            name, eq, _ = word.partition("=")
            letters.add(name)
            k += 1 if name in long_values and not eq else 0
            continue
        for at, letter in enumerate(word[1:], start=1):
            letters.add(letter)
            if letter in value_letters:
                if at == len(word) - 1:
                    k += 1
                break
            if letter == "i" or letter in rest_letters:
                break
    return letters, operands + args[k:]


def check_sed(args: list[str], cwd: str) -> Edit | None:
    letters, operands = short_options(
        args, "efl", long_values=SED_LONG_VALUES, permute=True
    )
    if not ({"i", "--in-place"} & letters):
        return None
    has_script = bool({"e", "f", "--expression", "--file"} & letters)
    files = operands if has_script else operands[1:]
    return edit("sed -i", files, cwd)


def check_perl(args: list[str], cwd: str) -> Edit | None:
    # `-0777`, `-0x1F` and `-l0` take a number; `-F`, `-I`, `-M`, `-m`, `-x`, `-d` the rest.
    cleaned = [PERL_NUMBER.sub("", w) if w.startswith("-") else w for w in args]
    letters, operands = short_options(cleaned, "eE", "FIMmxdDC")
    if "i" not in letters:
        return None
    files = operands if {"e", "E"} & letters else operands[1:]
    return edit("perl -i", files, cwd)


def check_awk(args: list[str], cwd: str) -> Edit | None:
    inplace = False
    has_program = False
    k = 0
    while k < len(args) and args[k].startswith("-") and args[k] != "-":
        word = args[k]
        flag, _, attached = (
            word.partition("=") if word.startswith("--") else (word[:2], "", word[2:])
        )
        value = attached or (args[k + 1] if k + 1 < len(args) else "")
        k += 1 if attached or flag not in AWK_VALUE_OPTIONS else 2
        inplace = inplace or (
            flag in ("-i", "--include") and value in ("inplace", "inplace.awk")
        )
        has_program = has_program or flag in ("-f", "--file", "-e", "--source")
    if not inplace:
        return None
    files = args[k:] if has_program else args[k + 1 :]
    return edit("awk -i inplace", files, cwd)


def written_sources(code: str) -> list[str]:
    """The source paths named in code that writes files; empty when it writes none."""
    if not PYTHON_WRITES.search(code):
        return []
    return [m[1] for m in SOURCE_PATH.finditer(code)]


def check_python(args: list[str], heredocs: tuple[str, ...], cwd: str) -> Edit | None:
    """Inline code (`-c`, a heredoc) or a script under /tmp/ that writes a source file."""
    # Python reading stdin or a /tmp/ script is checked against every heredoc of the
    # command too: `cat > /tmp/f.py <<EOF ... python3 /tmp/f.py`, `cat <<EOF | python3`.
    code: list[str] = []
    k = 0
    while k < len(args) and args[k].startswith("-") and args[k] != "-":
        word = args[k]
        k += 1
        if word.startswith("--"):
            continue
        for at, letter in enumerate(word[1:], start=1):
            rest = word[at + 1 :]
            if letter in "cmWX":
                value = rest or (args[k] if k < len(args) else "")
                if not rest:
                    k += 1
                if letter == "m":
                    return None  # a module of the project or of a tool
                if letter == "c":
                    code.append(value)
                break
        if code:
            break
    if not code:
        operand = args[k] if k < len(args) else "-"
        if operand == "-":
            code = list(heredocs)
        elif operand != SUBSTITUTED and in_tmp(operand, cwd):
            code = list(heredocs)
            try:
                path = posixpath.join(cwd, expand(operand, cwd))
                with open(path, encoding="utf-8") as script:
                    code.append(script.read())
            except OSError:
                pass  # not written yet: a heredoc of this command may write it
    paths = [p for c in code for p in written_sources(c)]
    return edit("python that writes files", paths, cwd) if paths else None


def check_gradlew(path: str, cwd: str) -> Verdict | None:
    folder = posixpath.dirname(posixpath.join(cwd, expand(path, cwd))) or "."
    try:
        with open(posixpath.join(folder, "Makefile"), encoding="utf-8") as makefile:
            if GRADLE_TARGET.search(makefile.read()):
                return deny(f"{path} {GRADLE_REASON}")
    except OSError:
        pass
    return None


def adb_step(step: str) -> Verdict:
    return deny(
        "a hand-made adb call does what the android-ui skill does. Run "
        + '`python3 -I "${CLAUDE_SKILL_DIR}/ui.py" ...` (skill android-ui:android-ui) '
        + f"with the step {step}."
    )


def check_adb_shell(words: list[str]) -> Verdict | None:
    while words and words[0].startswith("-"):
        words = words[1:]
    if len(words) == 1:  # `adb shell 'input tap 1 2'`
        try:
            words = shlex.split(words[0])
        except ValueError as err:
            return ask(f"tool-routing could not read the adb shell command: {err}")
    if not words:
        return None
    program, rest = basename(words[0]), words[1:]
    if rest[:1] and rest[0] in INPUT_SOURCES:  # `input keyboard text x`
        rest = rest[1:]
    if program == "input" and rest:
        action = rest[0]
        if action not in INPUT_STEPS:
            return None
        step = INPUT_STEPS[action]
        if step is None:
            return ask(
                "adb input tap by coordinates: tap by label with the android-ui step "
                + "tap:LABEL; coordinates only for a node with no text or content-desc "
                + "(android-ui SKILL.md, rule 2)."
            )
        return adb_step(step)
    if program == "uiautomator" and rest[:1] == ["dump"]:
        return adb_step("texts")
    if program == "screencap":
        return adb_step("shot:PATH")
    if program == "am" and rest[:1] in (["start"], ["start-activity"]):
        return adb_step("start:PKG")
    if program == "am" and rest[:1] == ["force-stop"]:
        return adb_step("stop:PKG")
    return None


def check_adb(args: list[str]) -> Verdict | None:
    k = 0
    while k < len(args) and args[k].startswith("-"):
        k += 2 if args[k] in ADB_VALUE_OPTIONS else 1
    if k >= len(args):
        return None
    sub, rest = args[k], args[k + 1 :]
    if sub in ("shell", "exec-out"):
        return check_adb_shell(rest)
    if sub == "logcat" and "-c" not in rest:
        joined = " ".join(rest)
        if re.search(r"(-b\s*|--buffer[= ])crash\b", joined):
            return adb_step("crash")
    return None


def shell_script_file(args: list[str]) -> str:
    """The script file a shell runs (`sh -x gradlew`), or "" for `-c` and stdin."""
    options = list(itertools.takewhile(lambda w: w.startswith(("-", "+")), args))
    if any("c" in w for w in options if not w.startswith("--")):
        return ""
    return args[len(options)] if len(options) < len(args) else ""


def check_words(
    words: list[str], heredocs: tuple[str, ...], cwd: str
) -> Verdict | Edit | None:
    """A verdict on gradlew or adb, or the in-place edit the command makes."""
    k = launched_index(words)  # past launchers, `uv run` included
    if k >= len(words):
        return None
    name, args = basename(words[k]), words[k + 1 :]
    script = shell_script_file(args) if name in SHELLS else ""
    if basename(script) == "gradlew":
        return check_gradlew(script, cwd)
    if name == "gradlew":
        return check_gradlew(words[k], cwd)
    if name == "sed":
        return check_sed(args, cwd)
    if name == "perl":
        return check_perl(args, cwd)
    if name in ("awk", "gawk"):
        return check_awk(args, cwd)
    if PYTHON.fullmatch(name):
        return check_python(args, heredocs, cwd)
    if name == "adb":
        return check_adb(args)
    return None


def checked(script: str, cwd: str, depth: int) -> Verdict | None:
    """check() on a nested script; one it cannot parse asks, so a deny elsewhere still wins."""
    try:
        return check(script, cwd, depth)
    except ValueError as err:
        return ask(f"tool-routing could not check a nested script: {err}")


def check(command: str, cwd: str = "", depth: int = 0) -> Verdict | None:
    """The first deny in the command, else the first ask; ValueError when unparsable."""
    if depth > MAX_DEPTH:
        raise ValueError("shell scripts nested too deeply")
    scanner = Scanner(command)
    _ = scanner.script(0, "")
    asked: Verdict | None = None
    heredocs = tuple(body for _, body in scanner.stdin)
    edits: list[Edit] = []  # judged together: the bulk limit counts the whole command
    for words in scanner.commands:
        if words[0] == "cd" and len(words) > 1 and id(words) in scanner.top_level:
            cwd = posixpath.join(cwd, expand(words[1], cwd))
        stdin = tuple(body for owner, body in scanner.stdin if owner is words)
        verdicts: list[Verdict | None] = []
        for at in [0, *find_exec_starts(words)]:
            found = check_words(words[at:], heredocs, cwd)
            if isinstance(found, Edit):
                edits.append(found)
            else:
                verdicts.append(found)
        try:
            scripts = nested_scripts(words, stdin, cwd)
        except ValueError:
            scripts = []  # a shell reading a script the hook cannot see; git_safety asks
        verdicts += [checked(script, cwd, depth + 1) for script in scripts]
        for verdict in verdicts:
            if verdict and verdict[0] == "deny":
                return verdict
            asked = asked or verdict
    return asked or edits_verdict(edits)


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
        verdict = check(command, str(payload.get("cwd") or ""))
    except Exception as err:  # noqa: BLE001  any failure must ask: exit 1 lets the command run
        print(decision("ask", f"tool-routing could not check ({err!r}): {shown[:500]}"))
        return
    if verdict:
        kind, rule = verdict
        print(decision(kind, f"tool-routing: {rule}"))


if __name__ == "__main__":
    main()
