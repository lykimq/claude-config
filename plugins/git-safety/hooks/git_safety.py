"""PreToolUse hook on Bash: deny git and gh calls that lose work, ask about unknown ones.

Deny rules match only a command's start; this guards against mistakes, not a hostile command.
"""

import glob
import json
import os
import posixpath
import re
import shlex
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass

# ("deny" or "ask", the rule that decided it)
Verdict = tuple[str, str]
# An option as given (`--am` stays `--am`) and its value, if it takes one.
Option = tuple[str, str | None]

READ_ONLY = {
    "status", "log", "diff", "show", "blame", "grep", "shortlog", "describe", "rev-parse",
    "rev-list", "ls-files", "ls-tree", "cat-file", "merge-base", "for-each-ref", "show-ref",
    "check-ignore", "check-attr", "name-rev", "whatchanged", "range-diff", "count-objects",
    "var", "help", "version", "show-branch",
}  # fmt: skip
ALWAYS_DENIED = {
    "push", "merge", "rebase", "reset", "tag", "pull", "cherry-pick", "revert", "am",
    "update-ref", "symbolic-ref", "filter-branch", "filter-repo", "replace", "prune", "gc",
    "repack", "maintenance", "clean", "checkout", "notes",
}  # fmt: skip
# `-c` keys that change who commits, which hooks run, what program git starts, or
# when auto gc prunes (`gc.pruneExpire`); names ignore case.
GUARDED_KEYS = (
    "core.hookspath", "core.worktree", "core.fsmonitor", "core.sshcommand", "core.pager",
    "core.editor", "core.gitproxy", "sequence.editor", "diff.external", "credential.",
    "protocol.", "gpg.", "pager.", "filter.", "user.", "author.", "committer.", "alias.",
    "include.", "includeif.", "interactive.difffilter", "core.askpass",
    "core.alternaterefscommand", "uploadpack.packobjectshook", "gc.pruneexpire",
    "gc.reflogexpire", "gc.worktreepruneexpire", "gc.rerere", "maintenance.",
    "fetch.prune",
)  # fmt: skip
# Keys that make an allowed `git fetch` delete refs or force them (`+refs/*:refs/*`).
GUARDED_REMOTE_KEY = re.compile(
    r"remote\..+\.(prune|prunetags|fetch|mirror)", re.DOTALL
)
# Endings of per-name keys that run a program: `remote.origin.uploadpack`, `diff.x.command`.
GUARDED_KEY_ENDS = (
    ".uploadpack",
    ".receivepack",
    ".command",
    ".driver",
    ".textconv",
    ".helper",
    ".cmd",
)
GUARDED_NAMES = (
    r"(GIT_AUTHOR_\w*|GIT_COMMITTER_\w*|GIT_CONFIG\w*|GIT_DIR|GIT_WORK_TREE|GIT_INDEX_FILE"
    + r"|GIT_EXEC_PATH|GIT_EXTERNAL_DIFF|GIT_SSH\w*|GIT_EDITOR|GIT_SEQUENCE_EDITOR"
    + r"|GIT_ASKPASS|GIT_PAGER|GIT_PROXY_COMMAND|GIT_COMMON_DIR|GIT_OBJECT_DIRECTORY"
    + r"|GIT_ALTERNATE_OBJECT_DIRECTORIES)"
)
GUARDED_ENV = re.compile(GUARDED_NAMES + r"(\+?=.*)?", re.DOTALL)
# An arithmetic expression that sets a guarded name: `GIT_DIR=1`, `GIT_DIR+=1`, `++GIT_DIR`.
NAME = "(?P<name>" + GUARDED_NAMES + ")"
SETS_IN_ARITHMETIC = (
    r"\b" + NAME + r"\s*([-+*/%&|^]|<<|>>)?=(?!=)",
    r"(\+\+|--)\s*" + NAME + r"\b",
    r"\b" + NAME + r"\s*(\+\+|--)",
)
LET_SETS = tuple(re.compile(body) for body in SETS_IN_ARITHMETIC)
# Arithmetic opened by `((`, `$((` or `$[`, up to the end of the command.
ARITHMETIC = r"(\(\(|\$\[)[^;\n]*?"
# Assignments found in the text, not as words: `${GIT_DIR:=x}`, arithmetic such as
# `((GIT_DIR=1))` or `$[GIT_DIR++]`, and the fd variable of `exec {GIT_DIR}>f`.
GUARDED_TEXT = (
    re.compile(r"\$\{" + NAME + r":?="),
    *(re.compile(ARITHMETIC + body) for body in SETS_IN_ARITHMETIC),
    re.compile(r"\{" + NAME + r"\}[<>]"),
)
# Config left out, as tests do: nothing is added, but `user.*` and `core.hooksPath` go too.
ISOLATED_CONFIG = re.compile(r"GIT_CONFIG_(GLOBAL=/dev/null|NOSYSTEM(=.*)?)", re.DOTALL)
# Programs git falls back to; denied only when set for a git call (`PAGER=cat journalctl`).
FALLBACK_ENV = re.compile(r"(PAGER|EDITOR|VISUAL)\+?=.*", re.DOTALL)
# Words between a launcher and its program: `timeout 5`, `uv run`, `taskset 0x1`.
LAUNCHER_ARG = re.compile(
    r"-.*|\d+(\.\d+)?[smhd]?|infinity|0x[0-9a-fA-F]+|run|exec", re.DOTALL
)
# Builtins whose arguments set shell variables, with or without a value.
DECLARE = {"export", "declare", "typeset", "readonly", "local", "setenv"}
# Normalised paths that take every change, as `add -A` or `commit -a` do.
BLOCKED_PATHSPECS = {".", "*", "/"}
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
GLOB = re.compile(r"[*?]|\[[^\]]*\]")
# Bracket classes of bash globs as ranges Python's glob takes; ASCII is enough for paths
# the hook looks for.
POSIX_CLASSES = {
    "lower": "a-z", "upper": "A-Z", "alpha": "a-zA-Z", "digit": "0-9",
    "alnum": "a-zA-Z0-9", "xdigit": "0-9A-Fa-f", "word": "a-zA-Z0-9_",
}  # fmt: skip
WRAPPERS = {
    "sudo", "env", "nohup", "timeout", "xargs", "nice", "ionice", "time", "command",
    "exec", "stdbuf", "uv", "uvx", "find", "parallel", "flock", "watch", "setsid",
    "taskset", "chrt", "builtin",
}  # fmt: skip
# Launchers that add words from stdin or inputs to the command: `xargs git` may push.
ARGUMENT_LAUNCHERS = {"xargs", "parallel"}
# Words that may come before a command's program.
KEYWORDS = {"do", "then", "else", "elif", "if", "while", "until", "!", "{", "coproc"}
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*\+?=.*", re.DOTALL)
# git takes any unique prefix of a long option (`git add --a` is `--all`), so a prefix of
# one letter after the dashes counts as the option.
MIN_PREFIX = 3
WORD_END = " \t\r\n;&|()<>"
# An unquoted `{a,b}` or `{a..c}` expands to several words (`g{i,}t` gives `git gt`).
BRACE = re.compile(r"\{[^{}]*(,|\.\.)[^{}]*\}")
# A parameter expansion (`${x,,}`, `${x/{a,b}/c}`), cut before BRACE is searched.
PARAMETER = re.compile(r"\$\{[^}]*\}")
# Escapes of `$'...'`, as bash decodes them.
ANSI_C = re.compile(
    r"\\(x[0-9A-Fa-f]{1,2}|u[0-9A-Fa-f]{1,4}|U[0-9A-Fa-f]{1,8}|[0-7]{1,3}|c.|.)",
    re.DOTALL,
)
ANSI_C_LETTERS = {
    "a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "n": "\n", "r": "\r",
    "t": "\t", "v": "\v", "\\": "\\", "'": "'", '"': '"', "?": "?",
}  # fmt: skip
# Characters a backslash escapes inside double quotes, and in an unquoted heredoc body;
# before any other it stays.
DOUBLE_QUOTE_ESCAPES = '$`"\\'
HEREDOC_ESCAPES = "$`\\"
# Script files that are stdin or an fd a heredoc may feed (`/dev/stdin`, `/dev/fd/3`).
STDIN_FILE = re.compile(r"/+(dev/stdin|dev/fd/[^/]+|proc/[^/]+/fd/[^/]+)", re.DOTALL)
# Variables naming a file a shell runs at start (`BASH_ENV=/dev/stdin bash -c x`).
STARTUP = re.compile(r"(BASH_ENV|ENV)\+?=(.*)", re.DOTALL)
# Variables whose value bash runs or expands as shell text: prompts (`PS4` under `-x`),
# exported functions (`BASH_FUNC_f%%=() {...}`) and aliases (`BASH_ALIASES[x]=...`).
SHELL_TEXT = re.compile(
    r"(PROMPT_COMMAND|PS[0-4]|BASH_FUNC_[^=]*%%|BASH_ALIASES\[[^\]]*\])\+?=(.*)",
    re.DOTALL,
)
# A `PATH=` set for a command, whose directories a shell or `source` looks a script up in.
PATH_SET = re.compile(r"PATH\+?=(.*)", re.DOTALL)


def is_long(name: str, option: str) -> bool:
    """True when `name` is the long option or a prefix git accepts for it."""
    return name == option or (len(name) >= MIN_PREFIX and option.startswith(name))


@dataclass(frozen=True)
class Grammar:
    """The options of one command that take a value, so a value is never read as an option."""

    short: str = ""  # value attached (`-mx`) or the next word
    attached: str = ""  # value only attached (`-Skey`); alone it takes none
    long: frozenset[str] = frozenset()  # value after `=` or the next word


def grammar(short: str = "", attached: str = "", long: str = "") -> Grammar:
    return Grammar(short, attached, frozenset(long.split()))


def parse(
    words: list[str], spec: Grammar, stop_at_operand: bool = False
) -> tuple[list[Option], list[str]]:
    """The options and operands of `words`; bundles split (`-am`), `--` ends the options,
    and so does the first operand with stop_at_operand (`watch -n 5 git -C x log`)."""
    options: list[Option] = []
    operands: list[str] = []
    k = 0
    while k < len(words):
        word = words[k]
        following = words[k + 1] if k + 1 < len(words) else None
        if word == "--":
            operands += words[k + 1 :]
            break
        if stop_at_operand and not word.startswith("-"):
            operands += words[k:]
            break
        if word.startswith("--"):
            name, eq, value = word.partition("=")
            takes_value = any(is_long(name, o) for o in spec.long)
            options.append((name, value if eq else following if takes_value else None))
            if takes_value and not eq:
                k += 1
        elif word.startswith("-") and len(word) > 1:
            for j, letter in enumerate(word[1:], 2):
                if letter in spec.short + spec.attached:
                    if j < len(word):
                        options.append(("-" + letter, word[j:]))
                    elif letter in spec.short:
                        options.append(("-" + letter, following))
                        k += 1
                    else:
                        options.append(("-" + letter, None))
                    break
                options.append(("-" + letter, None))
        else:
            operands.append(word)
        k += 1
    return options, operands


def has(options: list[Option], *names: str) -> str | None:
    """The first of `names` given among the options; a long name also matches a prefix git accepts."""
    for given, _ in options:
        for name in names:
            if given == name or (name.startswith("--") and is_long(given, name)):
                return name
    return None


def values(options: list[Option], *names: str) -> list[str]:
    """The values given to any of `names`, matched as `has` matches them."""
    return [v for n, v in options if v is not None and has([(n, v)], *names)]


def deny(rule: str) -> Verdict:
    return "deny", rule


def ask(rule: str) -> Verdict:
    return "ask", rule


def classify(
    action: str, allowed: set[str], denied: set[str], label: str
) -> Verdict | None:
    """Deny an action in `denied`, pass one in `allowed`, ask about any other."""
    rule = f"{label} {action}".rstrip()
    if action in denied:
        return deny(rule)
    return None if action in allowed else ask(rule)


COMMIT = grammar(
    short="mFcCt",
    attached="Su",
    long="--message --file --reuse-message --reedit-message --template --trailer --date "
    + "--cleanup --fixup --squash --pathspec-from-file",
)
ADD = grammar(long="--pathspec-from-file")
# Options of `watch` (procps-ng 4) that take a value; `-x` runs the command without a shell.
WATCH = grammar(short="nq", attached="d", long="--interval --equexit")
# Options of `flock` (util-linux) that take a value.
FLOCK = grammar(short="wEc", long="--wait --timeout --conflict-exit-code --command")
# Options of `fish` that take a value; `-c` and `-C` (init command) are scripts it runs.
FISH = grammar(
    short="cCfdopD",
    long="--command --init-command --features --debug --debug-output --profile "
    + "--profile-startup --debug-stack-frames",
)
# Options of `script` (util-linux) that take a value; `-c` is the command it runs.
SCRIPT = grammar(
    short="cEIOBTm",
    attached="t",  # `-t[file]`: `-th` names the timing file `h`
    long="--command --echo --log-in --log-out --log-io --log-timing --logging-format",
)
# Options of `env` (GNU, uutils) that take a value; `-S` is a command line it splits into
# words, `-f` a file of variables the hook cannot see.
ENV = grammar(short="uCSaf", long="--unset --chdir --split-string --argv0 --file")
# What `env -S` splits on, and its escapes outside single quotes (`\_` and `\c` aside).
ENV_BLANKS = " \t\n\v\f\r"
ENV_ESCAPES = {
    "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v", "#": "#", "$": "$",
    '"': '"', "'": "'", "\\": "\\",
}  # fmt: skip
ENV_VARIABLE = re.compile(r"\$\{[A-Za-z_]\w*\}")
# Long options of launchers that take the next word as their value (`env --unset FOO`);
# a long flag such as `uv run --frozen` takes none, so the next word is the program.
LAUNCHER_LONG_VALUES = ENV.long | {
    "--user", "--group", "--signal", "--kill-after", "--adjustment", "--with",
    "--python", "--directory", "--project", "--package", "--env-file",
}  # fmt: skip
# Options of the builtins `read` and `mapfile` that take a value.
READ = grammar(short="adinNptu")
MAPFILE = grammar(short="dnOsuCc")
BIND = grammar(short="mfqurx")
# Builtins whose option of this letter names a variable they set.
SETTER_OPTIONS = {"printf": "v", "wait": "p"}
READ_ONLY_GRAMMAR = grammar(attached="O")  # `git grep -Oless`: the pager is attached
RESTORE = grammar(short="s", long="--source --pathspec-from-file --conflict")
WORKTREE = grammar(short="bB", long="--reason --expire")
CONFIG = grammar(
    short="f", long="--file --blob --type --default --comment --value --url"
)
APPLY = grammar(short="pC", long="--exclude --include --directory")
FETCH = grammar(
    short="jo",
    long="--depth --deepen --shallow-since --shallow-exclude --jobs --negotiation-tip "
    + "--server-option --filter --upload-pack --refmap --recurse-submodules-default",
)
SWITCH = grammar(short="cC", long="--create --force-create --orphan --conflict")
BRANCH = grammar(
    short="u",
    long="--contains --no-contains --merged --no-merged --points-at --sort --format "
    + "--set-upstream-to",
)
# Per subcommand that takes paths: its grammar and the options that take every change or force.
PATHSPEC = {
    "commit": (COMMIT, ("-a", "-n", "--amend", "--no-verify", "--author", "--all")),
    "add": (ADD, ("-A", "-u", "--all", "--no-ignore-removal", "--update")),
    "rm": (ADD, ("-f", "--force")),
}  # fmt: skip


def check_pathspec(sub: str, args: list[str], cwd: str) -> Verdict | None:
    """`add`, `commit`, `rm`: no option taking every change or forcing, no whole tree."""
    spec, blocked_options = PATHSPEC[sub]
    options, paths = parse(args, spec)
    blocked = has(options, *blocked_options)
    if blocked:
        return deny(f"git {sub} {blocked}")
    if has(options, "--pathspec-from-file"):
        return ask(f"git {sub} --pathspec-from-file")
    whole = next((p for p in paths if is_whole_tree(p, cwd)), None)
    return deny(f"git {sub} {whole}") if whole else None


def check_commit(sub: str, args: list[str], cwd: str) -> Verdict | None:
    """Reusing another commit's message (`-C x`) copies its author unless `--reset-author`."""
    options, _ = parse(args, COMMIT)
    reused = has(options, "-C", "-c", "--reuse-message", "--reedit-message")
    # The last of `--reset-author` and `--no-reset-author` wins.
    resets = [is_long(n, "--reset-author") for n, _ in options]
    resets = [
        r for r, (n, _) in zip(resets, options) if r or is_long(n, "--no-reset-author")
    ]
    if reused and not (resets and resets[-1]):
        return deny(f"git commit {reused} without --reset-author")
    return check_pathspec(sub, args, cwd)


def denied_options(
    spec: Grammar, *names: str
) -> Callable[[str, list[str], str], Verdict | None]:
    """A check that denies `names` and passes every other form."""

    def check_options(sub: str, args: list[str], _cwd: str) -> Verdict | None:
        blocked = has(parse(args, spec)[0], *names)
        return deny(f"git {sub} {blocked}") if blocked else None

    return check_options


def check_action(
    spec: Grammar, allowed: set[str], denied: set[str], default: str = ""
) -> Callable[[str, list[str], str], Verdict | None]:
    """A check on the first operand (`stash drop`), decided by `classify`."""

    def check_first_operand(sub: str, args: list[str], _cwd: str) -> Verdict | None:
        # Words after `--` are paths (`git stash -- a.py`), never the action.
        operands = parse(args[: args.index("--")] if "--" in args else args, spec)[1]
        return classify(
            operands[0] if operands else default, allowed, denied, f"git {sub}"
        )

    return check_first_operand


def check_restore(_sub: str, args: list[str], _cwd: str) -> Verdict | None:
    """Unstaging is safe; restoring the working tree discards edits."""
    options, _ = parse(args, RESTORE)
    if has(options, "-S", "--staged") and not has(options, "-W", "--worktree"):
        return None
    return deny("git restore (the working tree)")


def check_worktree(_sub: str, args: list[str], _cwd: str) -> Verdict | None:
    """`add`, `list` and `prune` pass; `add -B` resets a branch; a forced `remove` loses edits."""
    options, operands = parse(args, WORKTREE)
    action = operands[0] if operands else ""
    if action == "add" and has(options, "-B"):
        return deny("git worktree add -B")
    if action == "remove" and has(options, "-f", "--force"):
        return deny("git worktree remove --force")
    return classify(action, {"add", "list", "prune"}, set(), "git worktree")


def check_fetch(_sub: str, args: list[str], _cwd: str) -> Verdict | None:
    """A plain fetch only adds; pruning, forcing and `+` refspecs delete or move refs."""
    options, operands = parse(args, FETCH)
    blocked = has(
        options, "-p", "-P", "-f", "-u", "--prune", "--prune-tags", "--force",
        "--update-head-ok", "--refmap", "--upload-pack",
    )  # fmt: skip
    if blocked:
        return deny(f"git fetch {blocked}")
    forced = next((o for o in operands if o.startswith("+")), None)
    if forced:
        return deny(f"git fetch {forced}")
    if has(options, "--stdin"):  # refspecs the hook cannot see, `+` ones among them
        return ask("git fetch --stdin")
    # `src:dst` writes a ref the hook cannot judge; the remote's own refspec is the safe default.
    mapped = next((o for o in operands if ":" in o), None)
    return ask(f"git fetch {mapped}") if mapped else None


CONFIG_WRITES = (
    "-e", "--add", "--unset", "--unset-all", "--unset-regexp", "--replace-all",
    "--rename-section", "--remove-section", "--edit",
)  # fmt: skip
CONFIG_READS = (
    "-l", "--get", "--get-all", "--get-regexp", "--get-urlmatch", "--get-color",
    "--get-colorbool", "--list",
)  # fmt: skip
# The subcommand forms of git 2.46 and later.
CONFIG_WRITE_VERBS = {"set", "unset", "rename-section", "remove-section", "edit"}


def check_config(_sub: str, args: list[str], _cwd: str) -> Verdict | None:
    """Reads pass (`get`, `--get`, `--list`, one key); every write is denied."""
    options, operands = parse(args, CONFIG)
    write = has(options, *CONFIG_WRITES)
    if write:
        return deny(f"git config {write}")
    if has(options, *CONFIG_READS):  # `git config --get set` reads the key `set`
        return None
    verb = operands[0] if operands else ""
    if verb in CONFIG_WRITE_VERBS:
        return deny(f"git config {verb}")
    if verb in ("get", "list") or len(operands) <= 1:
        return None
    return deny(f"git config {verb}")


def check_apply(_sub: str, args: list[str], _cwd: str) -> Verdict | None:
    """Only a check or a summary of a patch passes."""
    options, _ = parse(args, APPLY)
    only_reads = not has(options, "--apply")
    if only_reads and has(options, "--check", "--stat", "--numstat", "--summary"):
        return None
    return ask("git apply")


def check_reflog(_sub: str, args: list[str], _cwd: str) -> Verdict | None:
    """`expire`, `delete`, `drop` and `write` change the reflog; other forms show a ref's."""
    operands = parse(args, grammar(short="n", long="--max-count"))[1]
    action = operands[0] if operands else ""
    changes = action in ("expire", "delete", "drop", "write")
    return deny(f"git reflog {action}") if changes else None


def check_submodule(_sub: str, args: list[str], cwd: str) -> Verdict | None:
    """`status` and `summary` pass; `foreach` runs its words as a script, checked like `bash -c`."""
    operands = parse(args, Grammar())[1]
    action = operands[0] if operands else "status"
    if action in ("status", "summary"):
        return None
    if action == "foreach":
        # One word is shell text; several are a command and its arguments.
        words = args[args.index("foreach") + 1 :]
        while words and words[0].startswith("-"):  # `--recursive`, `-q`, `--`
            words = words[1:]
        script = words[0] if len(words) == 1 else shlex.join(words)
        inner = check(script, cwd)
        if inner and inner[0] == "deny":
            return inner
    return ask(f"git submodule {action}")


SWITCH_DENIED = ("-C", "-f", "--force-create", "--force", "--discard-changes", "--orphan")  # fmt: skip
BRANCH_DENIED = (
    "-d", "-D", "-f", "-m", "-M", "-c", "-C", "-u", "--delete", "--force", "--move",
    "--copy", "--set-upstream-to", "--unset-upstream", "--edit-description",
)  # fmt: skip

CHECKED: dict[str, Callable[[str, list[str], str], Verdict | None]] = {
    "add": check_pathspec,
    "commit": check_commit,
    "rm": check_pathspec,
    "mv": denied_options(Grammar(), "-f", "--force"),
    "switch": denied_options(SWITCH, *SWITCH_DENIED),
    "branch": denied_options(BRANCH, *BRANCH_DENIED),
    "stash": check_action(
        grammar(short="m", long="--message --pathspec-from-file"),
        allowed={"push", "save", "list", "show", "apply", "create", "store"},
        denied={"drop", "clear", "pop", "branch"},
        default="push",
    ),
    "reflog": check_reflog,
    "remote": check_action(Grammar(), {"", "show", "get-url"}, set()),
    "submodule": check_submodule,
    "restore": check_restore,
    "worktree": check_worktree,
    "fetch": check_fetch,
    "config": check_config,
    "apply": check_apply,
}


def config_key(word: str, following: str) -> str:
    """The key a global `-c` or `--config-env` option sets, lower case, or ''."""
    if word in ("-c", "--config-env"):
        setting = following
    elif word.startswith("--config-env="):
        setting = word.split("=", 1)[1]
    elif word.startswith("-c"):
        setting = word[2:]
    else:
        return ""
    return setting.split("=", 1)[0].lower()


def check_git_call(args: list[str], cwd: str) -> Verdict | None:
    """The verdict on `git <args>` run in cwd: None when it passes."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        word = args[i]
        if word == "--":
            return None
        following = args[i + 1] if i + 1 < len(args) else ""
        if word == "-C":
            cwd = posixpath.join(cwd, expand(following, cwd))
        key = config_key(word, following)
        if (
            key.startswith(GUARDED_KEYS)
            or key.endswith(GUARDED_KEY_ENDS)
            or GUARDED_REMOTE_KEY.fullmatch(key)
        ):
            return deny(f"git -c {key}")
        if word.startswith("--exec-path="):  # runs every subcommand from another folder
            return deny("git --exec-path")
        # Point git at another repository, as `GIT_DIR` and `GIT_WORK_TREE` do.
        for moved in ("--git-dir", "--work-tree"):
            if word == moved or word.startswith(moved + "="):
                return deny(f"git {moved}")
        i += 2 if word in GLOBAL_WITH_VALUE else 1
    if i >= len(args):
        return None
    sub, rest = args[i], args[i + 1 :]
    sub = "add" if sub == "stage" else sub  # git's own synonym
    if sub in ALWAYS_DENIED:
        return deny(f"git {sub}")
    if sub in READ_ONLY:
        # `--output=f` overwrites f; `-O`, `--open-files-in-pager` and
        # `--ext-diff` run another program on the output.
        options = parse(rest, READ_ONLY_GRAMMAR)[0]
        runs = has(options, "--output", "-O", "--open-files-in-pager", "--ext-diff")
        return ask(f"git {sub} {runs}") if runs else None
    checker = CHECKED.get(sub)
    return checker(sub, rest, cwd) if checker else ask(f"git {sub}")


GH = grammar(
    short="RXfFHqtpbBO",
    long="--repo --method --field --raw-field --header --input --jq --template --hostname "
    + "--cache --preview --title --body --body-file --base --head --output --pattern",
)
GH_READ = {
    "pr": {"view", "list", "status", "diff", "checks"},
    "issue": {"view", "list", "status"},
    "repo": {"view", "list"},
    "run": {"view", "list", "watch"},
    "release": {"view", "list", "download"},
    "auth": {"status"},
}
GH_DENIED = {
    "pr": {"merge", "create", "new", "update-branch"},  # `new` is gh's alias of create
    "repo": {"delete", "archive", "rename", "sync", "edit"},
    "release": {"create", "new", "delete", "edit", "upload"},
}
GH_READ_GROUPS = {"help", "version", "status", "search"}


def check_gh_call(args: list[str]) -> Verdict | None:
    """The verdict on `gh <args>`: reads pass, publishing and deleting are denied."""
    options, operands = parse(args, GH)
    if not operands:
        return None
    group = operands[0]
    action = operands[1] if len(operands) > 1 else ""
    if group == "api":
        return check_gh_api(options, action)
    overwrites = has(options, "--clobber", "-O", "--output")
    chosen_by = group if group in GH_READ_GROUPS else action
    if group in GH_READ_GROUPS:
        verdict = None
    elif group == "release" and action == "download" and overwrites:
        verdict = ask(f"gh release download {overwrites}")
    else:
        read, denied = GH_READ.get(group, set()), GH_DENIED.get(group, set())
        verdict = classify(action, read, denied, f"gh {group}")
    if verdict and verdict[0] == "deny":
        return verdict
    # An option GH does not list may take the next word as its value, so the action
    # may be another word (`gh pr -A view merge 1`).
    before = args[: args.index(chosen_by)] if chosen_by else args
    if any(w.startswith("-") and not in_grammar(w, GH) for w in before):
        return ask(f"gh {group} with an option before {chosen_by or 'the action'}")
    return verdict


def in_grammar(option: str, spec: Grammar) -> bool:
    """True when `spec` knows the option, so `parse` read its value right (`-R a/b`)."""
    if option.startswith("--"):
        return any(is_long(option.partition("=")[0], o) for o in spec.long)
    return len(option) > 1 and option[1] in spec.short + spec.attached


def check_gh_api(options: list[Option], endpoint: str) -> Verdict | None:
    """Only GET passes; gh sends POST when fields are given without a method."""
    if has(options, "--input"):
        return deny("gh api --input")
    if endpoint == "graphql":  # always POST, for a query as for a mutation
        return ask("gh api graphql")
    methods = [v for v in values(options, "-X", "--method") if v]
    sends = has(options, "-f", "-F", "--field", "--raw-field")
    method = (methods[-1] if methods else "POST" if sends else "GET").upper()
    return None if method == "GET" else deny(f"gh api --method {method}")


def set_names(builtin: str, args: list[str]) -> list[str]:
    """Variables a builtin sets (`read X`, `printf -v X`, `declare -n ref=X`), which reach
    later git calls under `set -a` or when already exported."""
    if builtin in ("for", "select"):
        return args[:1]
    if builtin == "getopts":
        return args[1:2]
    if builtin == "let":
        return [m["name"] for w in args for p in LET_SETS if (m := p.search(w))]
    if builtin in SETTER_OPTIONS:  # `printf -v X`, `wait -p X`
        letter = SETTER_OPTIONS[builtin]
        return values(parse(args, grammar(short=letter))[0], "-" + letter)
    if builtin == "read":
        options, names = parse(args, READ)
        return names + values(options, "-a")
    if builtin in ("mapfile", "readarray"):
        return parse(args, MAPFILE)[1]
    if builtin in ("declare", "typeset", "local"):
        options, names = parse(args, Grammar(), stop_at_operand=True)
        return [n.partition("=")[2] for n in names] if has(options, "-n") else []
    return []


def declared(builtin: str, args: list[str]) -> list[str]:
    """The words `export`, `declare` and the like put in the environment, with or without
    a value; `declare -p` only prints (`export -p X` still exports), `export -n` unexports."""
    if builtin not in DECLARE:
        return []
    flags = parse(args, Grammar(), stop_at_operand=True)[0]
    prints = builtin in ("declare", "typeset") and has(flags, "-p")
    unexports = builtin == "export" and has(flags, "-n")
    return [] if prints or unexports else args


def is_git(name: str) -> bool:
    """True for git and for `git-<sub>`, which runs `git <sub>` (`git-core/git-push`)."""
    return name == "git" or name.startswith("git-")


def check_assignments(words: list[str]) -> Verdict | None:
    """Deny setting git's identity, config or repository through the environment."""
    k = b = program_index(words)
    # `command -p -- read X`, `time read X`: the builtin still runs in this shell.
    prefixed = False
    while b < len(words):
        if words[b] in ("command", "builtin", "time"):
            prefixed = True
        elif not (prefixed and words[b] in ("-p", "--")):
            break
        b += 1
    builtin, args = (words[b], words[b + 1 :]) if b < len(words) else ("", [])
    names = set_names(builtin, args)
    named_by = next((n for n in names if GUARDED_ENV.fullmatch(n)), None)
    if named_by:
        return deny(f"{named_by} set by {builtin}")
    # `VAR=x` before the program or after a launcher (`timeout 5 env VAR=x`, `sudo VAR=x`).
    # Only words before the launched program: `find . -name GIT_DIR=x` sets nothing.
    assigned = words[:k]
    launched = end = launched_index(words)
    if k < len(words) and basename(words[k]) in WRAPPERS:
        # Up to a git program that a launcher after an argument the hook does not know
        # runs (`timeout infinity env GIT_DIR=x git`); `make PAGER=cat git` is no such call.
        later = range(launched, len(words))
        git_at = next((at for at in later if is_git(basename(words[at]))), launched)
        if any(basename(w) in WRAPPERS for w in words[launched:git_at]):
            end = git_at
        assigned += [w for w in words[k + 1 : end] if ASSIGNMENT.fullmatch(w)]
    # As the program, any path to git runs it (`tools/git`), as in tool_calls.
    runs_git = end < len(words) and is_git(basename(words[end]))
    if runs_git:
        fallback = next((w for w in assigned if FALLBACK_ENV.fullmatch(w)), None)
        if fallback:
            return deny(f"{fallback.split('=', 1)[0].rstrip('+')} for a git call")
    named = declared(builtin, args)
    asked: Verdict | None = None
    envs = (words[at + 1 :] for at in range(k, end) if basename(words[at]) == "env")
    env_options = (parse(w, ENV, stop_at_operand=True)[0] for w in envs)
    env_file = any(has(options, "-f", "--file") for options in env_options)
    uv_file = any(w.partition("=")[0] == "--env-file" for w in words[k:end]) or any(
        re.match(r"UV_ENV_FILE\+?=|UV_ENV_FILE$", w) for w in assigned + named
    )
    if env_file or uv_file:
        asked = ask("variables from a file the hook cannot see (env -f, uv --env-file)")
    for word in assigned + named:
        match = GUARDED_ENV.fullmatch(word)
        if not (match and (match.group(2) or word in named)):
            continue
        # Without its config a git call may lose `core.hooksPath`, as with --no-verify;
        # an exported one reaches the git calls after it.
        if ISOLATED_CONFIG.fullmatch(word) and not (runs_git or word in named):
            reason = f"{match.group(1)} (git runs without part of its config)"
            asked = asked or ask(reason)
        else:
            return deny(f"{match.group(1)} in the environment")
    return asked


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
        # Words whose meaning the hook cannot tell, such as a brace expansion: each asks.
        self.unsure: list[str] = []

    def script(self, i: int, stop: str) -> int:
        """Scan commands from i up to an unmatched `stop` (or the end); return the index after it."""
        text = self.text
        words: list[str] = []
        word: list[tuple[str, bool]] | None = None  # (part, quoted)
        heredocs: list[tuple[list[str], str, bool, bool]] = []
        depth = 0
        target = (
            ""  # "redirect" or "herestring": what the next word is, if not an argument
        )

        def add(part: str, quoted: bool = True) -> None:
            nonlocal word
            if word is None:
                word = []
            word.append((part, quoted))

        def end_word() -> None:
            nonlocal word, target
            if word is not None:
                joined = "".join(part for part, _ in word)
                unquoted = "".join("\0" if quoted else part for part, quoted in word)
                unquoted = PARAMETER.sub("", unquoted)
                # Bash does not expand braces in an assignment (`x={a,b}`) or in `${...}`.
                first = program_index(words) == len(words)  # no program yet
                if BRACE.search(unquoted) and not (
                    first and ASSIGNMENT.fullmatch(joined)
                ):
                    self.unsure.append(f"{joined} (brace expansion)")
                if target == "herestring":
                    self.stdin.append((words, joined))
                elif not target:
                    words.append(joined)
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
                add(ansi_c(text[i + 2 : end]))
                i = end + 1
            elif text.startswith('$"', i):  # a translated string: the `$` goes
                i += 1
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
                if word is not None and "".join(p for p, _ in word).isdigit():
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
                add(c, quoted=False)
                i += 1
        if stop:
            raise ValueError(f"unclosed {stop!r}")
        end_command()
        return i

    def quoted(self, i: int, end: str, limit: int) -> tuple[int, str]:
        """Scan double-quoted text (end '"') or an unquoted heredoc body (end '') up to limit."""
        text = self.text
        escapes = DOUBLE_QUOTE_ESCAPES if end else HEREDOC_ESCAPES
        out: list[str] = []
        while i < limit:
            c = text[i]
            if end and c == end:
                return i + 1, "".join(out)
            if c == "\\":
                following = text[i + 1 : i + 2]
                if following != "\n":  # a backslash-newline joins the lines
                    escaped = following in escapes
                    out.append(following if escaped else c + following)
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
        """Skip a heredoc body at i: (index after, body as the reader gets it); an unquoted
        one runs substitutions and loses the backslash of `\\$`."""
        text, start = self.text, i
        body_end = after = -1
        while i < len(text):
            end = text.find("\n", i)
            end = len(text) if end < 0 else end
            line = text[i:end]
            # In an unquoted body bash joins a backslash-newline before it looks for the end.
            while not quoted and continues(line) and end < len(text):
                following = text.find("\n", end + 1)
                following = len(text) if following < 0 else following
                line, end = line[:-1] + text[end + 1 : following], following
            if (line.lstrip("\t") if dash else line) == delimiter:
                body_end, after = i, min(end + 1, len(text))
                break
            i = end + 1
        # `((x<<1))` also looks like an opener; the lines after it must not be skipped.
        if after < 0:
            raise ValueError(f"heredoc {delimiter!r} has no end line")
        if quoted:
            return after, text[start:body_end]
        _, body = self.quoted(start, "", body_end)
        return after, body


def continues(line: str) -> bool:
    """True when the line ends in a backslash that is not itself escaped."""
    return line.endswith("\\") and (len(line) - len(line.rstrip("\\"))) % 2 == 1


def ansi_c(body: str) -> str:
    """The text of `$'body'`: `\\x67`, `\\147` and `\\u0067` are all `g`."""

    def decode(match: re.Match[str]) -> str:
        escape = match.group(1)
        if escape[0] in "xuU" and len(escape) > 1:
            code = int(escape[1:], 16)
            return chr(code) if code <= 0x10FFFF else ""  # past Unicode: nothing
        if escape[0] in "01234567":
            return chr(int(escape, 8) & 0xFF)  # bash keeps the low byte: `\564` is `t`
        if escape[0] == "c" and len(escape) > 1:
            return chr(ord(escape[1]) & 0x1F)
        return ANSI_C_LETTERS.get(escape, "\\" + escape)

    return ANSI_C.sub(decode, body).split("\0", 1)[0]  # bash ends the string at a NUL


def basename(word: str) -> str:
    return word.rsplit("/", 1)[-1]


def program_index(words: list[str]) -> int:
    """The index of a simple command's program, after shell keywords and `VAR=1` words."""
    start = 0
    while start < len(words) and (
        words[start] in KEYWORDS or ASSIGNMENT.fullmatch(words[start])
    ):
        start += 1
    return start


@dataclass(frozen=True)
class Inputs:
    """What a command's scripts may come from: heredoc bodies on its stdin, the directory
    it runs in, and the directories of a `PATH=` set for it, where a script name is looked up."""

    stdin: tuple[str, ...]
    cwd: str
    path: tuple[str, ...] = ()


def nested_scripts(words: list[str], stdin: tuple[str, ...], cwd: str) -> list[str]:
    """Scripts a simple command runs through a shell (`bash -lc '...'`, `bash <<EOF`), a
    builtin that runs text (`eval`, `trap`, `source`) or a shell startup file (`BASH_ENV`)."""
    start, launched = program_index(words), launched_index(words)
    assigned = [w for w in words[:launched] if ASSIGNMENT.fullmatch(w)]
    path = [m[1] for w in assigned if (m := PATH_SET.fullmatch(w))]
    inputs = Inputs(stdin, cwd, tuple(d for p in path for d in p.split(":")))
    # `export X=1`, also after `builtin` or `command`, sets X for every later command.
    ran = words[launched : launched + 1]
    exported = declared(ran[0], words[launched + 1 :]) if ran else []
    scripts = [m[2] for w in words if (m := SHELL_TEXT.fullmatch(w))]
    scripts += startup_scripts(assigned + exported, inputs)
    if start >= len(words):
        return scripts
    program = words[start]
    if basename(program) not in WRAPPERS:
        name, args = program_name(program), words[start + 1 :]
        return scripts + runs(name, args, inputs, is_program=True)
    scripts += launcher_scripts(words[start:])
    if only_describes(words[start:launched]):
        return scripts
    # `builtin source /dev/stdin`, `command trap '...' X`: a builtin the shell itself runs.
    if launched < len(words) and words[launched] in BUILTIN_SCRIPTS:
        name, args = words[launched], words[launched + 1 :]
        return scripts + runs(name, args, inputs, is_program=True)
    # A wrapper's own options and values come first: take the first shell or eval after it.
    for at in range(start + 1, len(words)):
        name = program_name(words[at])
        if name in SHELLS or words[at] == "eval":
            args = words[at + 1 :]
            return scripts + runs(name, args, inputs, is_program=at == launched)
    return scripts


def only_describes(launchers: list[str]) -> bool:
    """True for `command -v bash` and `command -V bash`, which print and run nothing."""
    # Only command's own options, with command first: in `command timeout -v 5 bash` and
    # `env -u command -v bash`, -v is not command's.
    options = parse(launchers[1:], Grammar(), stop_at_operand=True)[0]
    return launchers[:1] == ["command"] and has(options, "-v", "-V") is not None


def startup_scripts(words: list[str], inputs: Inputs) -> list[str]:
    """Scripts in the files that `BASH_ENV=` or `ENV=` among the words name; ValueError
    for `export BASH_ENV`, whose value the hook does not track."""
    unseen = next((w for w in words if w in ("BASH_ENV", "ENV")), None)
    if unseen:
        raise ValueError(f"{unseen} is exported with a value git-safety cannot see")
    return file_scripts([m[2] for w in words if (m := STARTUP.fullmatch(w))], inputs)


def launcher_scripts(words: list[str]) -> list[str]:
    """Scripts of `env -S` and `flock -c` anywhere, and of `watch` and `parallel` as launchers."""
    launched = launched_index(words)
    for at, word in enumerate(words):
        if tool_name(word) in ("git", "gh"):  # `env git log -S x`: -S is git's
            return []
        rest = words[at + 1 :]
        # `watch` runs its words joined through `sh -c`; with `-x` they are a command.
        if at < launched and basename(word) == "watch":
            options, command = parse(rest, WATCH, stop_at_operand=True)
            if not has(options, "-x", "--exec"):
                return [" ".join(command)]
        if at < launched and basename(word) == "parallel":
            # Any word may be the command (inputs run as commands when none is given);
            # one with no blank or separator names one program, so it runs no git call.
            return [w for w in rest if w[:1] != "-" and re.search(r"[\s;&|]", w)]
        if basename(word) == "env":
            options = parse(rest, ENV, stop_at_operand=True)[0]
            # env reads each string as more of its own arguments (`-S '-i X=1 git'`) and
            # adds every word after it, options too (`env -S 'git commit' --amend`).
            scripts: list[str] = []
            for split in values(options, "-S", "--split-string"):
                at = next(j for j, w in enumerate(rest) if w.endswith(split))
                scripts.append(shlex.join(["env", *env_words(split), *rest[at + 1 :]]))
            if scripts:
                return scripts
        if basename(word) == "flock":  # `-c` may follow the lock file
            command = values(parse(rest, FLOCK)[0], "-c", "--command")
            if command:
                return command[-1:]
    return []


def env_words(text: str) -> list[str]:
    """The words `env -S` splits text into (GNU env, uutils); `${NAME}` is SUBSTITUTED."""
    words: list[str] = []
    word: str | None = None  # None between words; `''` makes an empty one
    quote = ""

    def end_word() -> None:
        nonlocal word
        if word is not None:
            words.append(word)
        word = None

    i = 0
    while i < len(text):
        c, following = text[i], text[i + 1 : i + 2]
        part: str | None = None
        if quote == "'":  # only `\\` and `\'` are escapes in single quotes
            if c == "'":
                quote = ""
            elif c == "\\" and following in ("\\", "'"):
                part, i = following, i + 1
            else:
                part = c
        elif c == "\\":
            i += 1
            if following == "c":  # ends the string
                break
            if following == "_" and quote:  # a blank in double quotes
                part = " "
            elif following == "_":  # a word break
                end_word()
            elif following in ENV_ESCAPES:
                part = ENV_ESCAPES[following]
            else:
                raise ValueError(
                    f"env -S stops at the escape \\{following} in {text!r}"
                )
        elif c == "$":
            variable = ENV_VARIABLE.match(text, i)
            if not variable:
                raise ValueError(f"env -S stops at a $ without {{NAME}} in {text!r}")
            part, i = SUBSTITUTED, variable.end() - 1
        elif quote and c == '"':
            quote = ""
        elif quote:
            part = c
        elif c in "'\"":
            quote, word = c, word or ""
        elif c == "#" and word is None:  # a comment; uutils splits again after the line
            line_end = text.find("\n", i)
            i = len(text) if line_end < 0 else line_end
        elif c in ENV_BLANKS:
            end_word()
        else:
            part = c
        if part is not None:
            word = (word or "") + part
        i += 1
    if quote:
        raise ValueError(f"env -S stops at an unclosed {quote} in {text!r}")
    end_word()
    return words


def glob_runs_watched(word: str, cwd: str) -> bool:
    """True when a glob as the program matches a WATCHED program or a `git-<sub>` on disk."""
    if not GLOB.search(basename(word)):
        return False
    try:
        paths = on_disk(posixpath.join(cwd, expand(word, cwd)))
    except ValueError:  # a glob it cannot match may name git all the same
        return True
    return any(
        (basename(p) in WATCHED or is_git(basename(p)))
        and os.path.isfile(p)
        and os.access(p, os.X_OK)
        for p in paths
    )


def on_disk(path: str) -> list[str]:
    """The paths a bash glob matches on disk, or [path] for no glob; ValueError for a class
    Python's glob does not know."""
    if not GLOB.search(path):
        return [path]
    if GLOB.search(
        posixpath.dirname(path)
    ):  # `/*/*/*/x` may walk the disk past the timeout
        raise ValueError(
            f"the glob {path!r} has a directory git-safety does not search"
        )
    pattern = path.replace("[^", "[!")  # bash negates with `^` too
    for name, letters in POSIX_CLASSES.items():
        pattern = pattern.replace(f"[:{name}:]", letters)
    if "[:" in pattern:
        raise ValueError(f"the glob {path!r} uses a class git-safety cannot match")
    return glob.glob(pattern)


def tool_name(word: str) -> str:
    """Like program_name, but `./git`, `../bin/git`, `~/bin/git` and `$HOME/bin/git` are git."""
    rooted = word.startswith(("./", "../", "~", "$"))
    return basename(word) if rooted else program_name(word)


def program_name(word: str) -> str:
    """The program a word names; a relative path such as `tools/script` is a local file."""
    return word if "/" in word and not word.startswith("/") else basename(word)


def eval_scripts(args: list[str], _inputs: Inputs) -> list[str] | None:
    return [" ".join(args)]


def trap_scripts(args: list[str], _inputs: Inputs) -> list[str] | None:
    """`trap 'cmd' SIG...` runs cmd later; one operand alone names a signal to reset."""
    options, operands = parse(args, Grammar(), stop_at_operand=True)
    listed = has(options, "-l", "-p", "-P")
    return operands[:1] if len(operands) > 1 and not listed else []


def source_scripts(args: list[str], inputs: Inputs) -> list[str] | None:
    """`source FILE`; a name without `/` is looked up in `-p PATH` or else in PATH."""
    options, files = parse(args, grammar(short="p"), stop_at_operand=True)
    dirs = [d for given in values(options, "-p") for d in given.split(":")]
    return script_file(files[0], inputs.cwd, dirs or inputs.path) if files else []


def callback_scripts(args: list[str], _inputs: Inputs) -> list[str] | None:
    """`mapfile -C 'cmd' -c N` runs cmd every N lines."""
    return values(parse(args, MAPFILE)[0], "-C")


def bind_scripts(args: list[str], _inputs: Inputs) -> list[str] | None:
    """`bind -x '"keys": cmd'` runs cmd when the keys are pressed."""
    bindings = values(parse(args, BIND)[0], "-x")
    keys_end = [b.find('"', 1) + 1 if b.startswith('"') else 0 for b in bindings]
    commands = [b[end:].partition(":")[2].strip() for b, end in zip(bindings, keys_end)]
    # bash drops one pair of quotes around the command: `"\C-x": "git push"`.
    quoted = [len(c) > 1 and c[0] == c[-1] and c[0] in "'\"" for c in commands]
    return [c[1:-1] if q else c for c, q in zip(commands, quoted)]


def fc_scripts(args: list[str], _inputs: Inputs) -> list[str] | None:
    """`fc -l` lists the history; any other form runs commands from it."""
    if has(parse(args, grammar(short="e"))[0], "-l"):
        return []
    raise ValueError("fc runs commands from the history, which git-safety cannot see")


def alias_scripts(args: list[str], _inputs: Inputs) -> list[str] | None:
    """`alias x='cmd'` runs cmd where x is used, once `expand_aliases` is set."""
    return [w.partition("=")[2] for w in args if "=" in w and not w.startswith("-")]


# Builtins that run text as commands, now or later: the scripts, None for a script read
# from stdin, ValueError for text the hook cannot see (`fc`).
BUILTIN_SCRIPTS: dict[str, Callable[[list[str], Inputs], list[str] | None]] = {
    "eval": eval_scripts,
    "trap": trap_scripts,
    "source": source_scripts,
    ".": source_scripts,
    "mapfile": callback_scripts,
    "readarray": callback_scripts,
    "bind": bind_scripts,
    "fc": fc_scripts,
    "alias": alias_scripts,
}
# Programs the hook reads the words of; a glob or an option value must not hide one.
WATCHED = {"git", "gh", *BUILTIN_SCRIPTS, *SHELLS, *WRAPPERS}


def runs(name: str, args: list[str], inputs: Inputs, is_program: bool) -> list[str]:
    """Scripts a shell or a BUILTIN_SCRIPTS builtin runs; every stdin body is checked, since
    the hook does not track which one wins."""
    startup: list[str] = []
    builtin = BUILTIN_SCRIPTS.get(name)
    if builtin:
        scripts = builtin(args, inputs)
    elif name == "script":
        # getopt finds `-c` among all its words; without it, the shell it starts reads stdin.
        options = parse(args, SCRIPT)[0]
        if has(options, "-h", "--help", "-V", "--version"):
            return []
        scripts = values(options, "-c", "--command") or None
    elif name == "fish":
        options, operands = parse(args, FISH, stop_at_operand=True)
        if has(options, "-v", "--version", "-h", "--help"):
            return []
        scripts = values(options, "-c", "--command", "-C", "--init-command")
        scripts = scripts or ([] if operands else None)  # a script file, or stdin
    elif name in SHELLS:
        rcfiles, scripts = shell_scripts(args, inputs)
        startup = file_scripts(rcfiles, inputs)
    else:
        return []
    if scripts is None:
        scripts = stdin_scripts(name, inputs, required=is_program)
    return startup + scripts


def stdin_scripts(name: str, inputs: Inputs, required: bool) -> list[str]:
    """The stdin bodies; ValueError when there are none and `name` surely reads stdin."""
    if inputs.stdin or not required:
        return list(inputs.stdin)
    raise ValueError(f"{name} reads a script from stdin, which git-safety cannot see")


def file_scripts(paths: list[str], inputs: Inputs) -> list[str]:
    """The scripts startup files run: none for a file on disk, the stdin bodies for stdin."""
    scripts: list[str] = []
    for path in paths:
        found = script_file(path, inputs.cwd, ())
        scripts += (
            stdin_scripts(path, inputs, required=True) if found is None else found
        )
    return scripts


def shell_scripts(
    args: list[str], inputs: Inputs
) -> tuple[list[str], list[str] | None]:
    """The files of `--rcfile` and `--init-file`, and the script of a shell's `-c`: [] for
    a script file, None when it reads stdin."""
    command = reads_stdin = False
    rcfiles: list[str] = []
    k = 0
    while k < len(args):
        word = args[k]
        if word in ("--version", "--help"):
            return [], []
        if word in ("-", "--"):
            k += 1
            break
        if word.startswith("--"):
            flag, eq, value = word.partition("=")
            if flag in ("--rcfile", "--init-file"):
                if not eq:
                    k += 1
                    value = args[k] if k < len(args) else ""
                rcfiles.append(value)
            k += 1
            continue
        if not word.startswith(("-", "+")):
            break
        # `-c` only says the first word after the options is the script (`-co pipefail x`).
        command = command or "c" in word
        reads_stdin = reads_stdin or "s" in word
        k += 1 + word.count("o") + word.count("O")  # `-euo pipefail`: o takes a value
    if command:
        return rcfiles, args[k : k + 1]  # later words are $0, $1...: data
    if k < len(args) and "{}" in args[k]:  # `find -exec bash {}` may run /dev/stdin
        return rcfiles, list(inputs.stdin)
    if k < len(args) and not reads_stdin:
        return rcfiles, script_file(args[k], inputs.cwd, inputs.path)
    return rcfiles, None


def script_file(path: str, cwd: str, dirs: Sequence[str]) -> list[str] | None:
    """[] for a script file, whose commands are not seen; None when it is stdin, also through
    `~`, `..`, a glob or a name without `/` found in dirs; ValueError for `<(...)`."""
    if path == SUBSTITUTED:
        raise ValueError(
            "a script comes from a substitution, which git-safety cannot see"
        )
    path = expand(path, cwd)
    places = [cwd, *dirs] if "/" not in path else [cwd]
    for place in places:
        found = on_disk(posixpath.join(place, path))
        if any(STDIN_FILE.fullmatch(posixpath.normpath(f)) for f in found):
            return None
    return []


def launched_index(words: list[str]) -> int:
    """The index of the program, past launchers and their arguments (`timeout 5 uv run x`)."""
    k = program_index(words)
    while k < len(words) and basename(words[k]) in WRAPPERS:
        if basename(words[k]) == "flock":
            # `flock -w 5 /tmp/l git x`: the lock file comes before the program.
            operands = parse(words[k + 1 :], FLOCK, stop_at_operand=True)[1]
            k = len(words) - len(operands) + min(1, len(operands))
            continue
        k += 1
        while k < len(words) and basename(words[k]) not in WRAPPERS:
            word = words[k]
            if ASSIGNMENT.fullmatch(word):  # `env GIT_PAGER=cat git x`
                k += 1
            elif LAUNCHER_ARG.fullmatch(word):
                k += 1
                # `sudo -u root`, `env --unset FOO`: an option's value, never a tool.
                value = words[k] if k < len(words) else ""
                if (
                    (re.fullmatch(r"-[A-Za-z]", word) or word in LAUNCHER_LONG_VALUES)
                    and not value.startswith("-")
                    and not ASSIGNMENT.fullmatch(value)
                    and tool_name(value) not in WATCHED  # `command -p trap '...' X`
                    and basename(value) not in WRAPPERS
                ):
                    k += 1
            else:
                break
    return min(k, len(words))  # a trailing option skips a value that is not there


def find_exec_starts(words: list[str]) -> list[int]:
    """Where the commands of `find ... -exec cmd \\;` (also -execdir, -ok, -okdir) start."""
    launched = launched_index(words)
    if not any(basename(w) == "find" for w in words[:launched]):
        return []
    execs = ("-exec", "-execdir", "-ok", "-okdir")
    return [at + 1 for at, w in enumerate(words) if at >= launched and w in execs]


def launch_spans(words: list[str]) -> list[tuple[int, int]]:
    """(start, program index) of the command and of each `find -exec` command in it."""
    starts = [0, *find_exec_starts(words)]
    return [(at, at + launched_index(words[at:])) for at in starts]


def tool_calls(words: list[str], cwd: str) -> list[Verdict]:
    """Verdicts on the git and gh calls in a simple command; only a program may ask."""
    spans = launch_spans(words)
    programs = {program for _, program in spans}
    launchers = [at for start, program in spans for at in range(start, program)]
    verdicts: list[Verdict] = []
    for start, program in spans:
        # `xargs -I{} env -S '{}'`: the script of a later launcher comes from the inputs.
        names = [basename(w) for w in words[start:program]]
        fed = next((n for n in names if n in ARGUMENT_LAUNCHERS), "")
        if not fed:
            continue
        try:
            scripted = bool(launcher_scripts(words[start + names.index(fed) + 1 :]))
        except ValueError:  # an `env -S` string env would refuse; ask all the same
            scripted = True
        if scripted:
            verdicts.append(ask(f"a launcher script with arguments added by {fed}"))
    for i, word in enumerate(words):
        program = i in programs
        # `$(command -v git) push`, `$(printf gi)t push`; `"$(pwd)/x.sh"` names its file.
        if program and SUBSTITUTED in basename(word):
            verdicts.append(ask("a program named by a substitution"))
            continue
        # As the program, any path to git runs it (`tools/git push`).
        name = basename(word) if program else tool_name(word)
        # The subcommand or script may come from the inputs: `echo push | xargs git`.
        feeders = [basename(words[at]) for at in launchers if at < i]
        feeder = next((w for w in feeders if w in ARGUMENT_LAUNCHERS), "")
        if name == "git":
            verdict = check_git_call(words[i + 1 :], cwd)
        elif program and is_git(name):  # `git-core/git-push` is `git push`
            verdict = check_git_call([name[len("git-") :], *words[i + 1 :]], cwd)
        elif name == "gh":
            verdict = check_gh_call(words[i + 1 :])
        elif program and feeder and (name in SHELLS or name == "eval"):
            verdict = None  # `xargs -I{} sh -c '{}'`
        else:
            if program and glob_runs_watched(word, cwd):
                verdicts.append(ask(f"a program named by a glob: {word}"))
            continue
        if program and feeder and not (verdict and verdict[0] == "deny"):
            verdict = ask(f"{name} with arguments added by {feeder}")
        # `echo git push` is denied, but `grep git docs` is no call to ask about.
        if verdict and (verdict[0] == "deny" or program):
            verdicts.append(verdict)
    return verdicts


def unchecked(err: ValueError) -> Verdict:
    """An ask for a script the hook cannot read, so that a deny elsewhere still wins."""
    return ask(f"git-safety could not check: {err}")


def checked(script: str, cwd: str) -> Verdict | None:
    """check() on a nested script; one it cannot parse asks."""
    try:
        return check(script, cwd)
    except ValueError as err:
        return unchecked(err)


def check(command: str, cwd: str = "") -> Verdict | None:
    """The first deny in the command, else the first ask; ValueError when unparsable."""
    # Searched in the whole text: here-strings and redirection targets expand them too.
    found = next((m for p in GUARDED_TEXT if (m := p.search(command))), None)
    if found:
        return deny(f"{found['name']} set in {found.group(0)!r}")
    scanner = Scanner(command)
    _ = scanner.script(0, "")
    asked: Verdict | None = None
    for words in scanner.commands:
        if words[0] == "cd" and len(words) > 1 and id(words) in scanner.top_level:
            cwd = posixpath.join(cwd, expand(words[1], cwd))
        stdin = tuple(body for owner, body in scanner.stdin if owner is words)
        starts = [0, *find_exec_starts(words)]
        verdicts = [check_assignments(words[at:]) for at in starts]
        for at in starts:  # a `find -exec` command inherits the stdin of find
            try:
                scripts = nested_scripts(words[at:], stdin, cwd)
            except ValueError as err:
                verdicts.append(unchecked(err))
                continue
            verdicts += [checked(script, cwd) for script in scripts]
        verdicts += tool_calls(words, cwd)
        for verdict in verdicts:
            if verdict and verdict[0] == "deny":
                return verdict
            asked = asked or verdict
    return asked or (ask(scanner.unsure[0]) if scanner.unsure else None)


NOTES = {
    "deny": "is not allowed: it can lose work, change history or identity, or publish "
    + "(CLAUDE.md, Git); leave it to the user.",
    "ask": "is not on git-safety's list of safe git and gh calls; check it before it runs.",
}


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


def answer(kind: str, reason: str, mode: object) -> None:
    """Print the hook's decision; in auto mode an ask stays silent, because Claude Code's own
    check then judges the command without stopping the user."""
    if kind != "ask" or mode != "auto":
        print(decision(kind, reason))


def main() -> None:
    shown = ""
    mode = None
    try:
        shown = raw = sys.stdin.read()
        payload = json.loads(raw)
        mode = payload.get("permission_mode")
        command = payload["tool_input"].get("command")
        if command is None:  # a Monitor on a WebSocket runs no command
            return
        if not isinstance(command, str):
            raise TypeError(f"command is not a string: {command!r}")
        shown = command
        verdict = check(command, str(payload.get("cwd") or ""))
    except Exception as err:  # noqa: BLE001  any failure must ask: exit 1 lets the command run
        answer("ask", f"git-safety could not check ({err!r}): {shown[:500]}", mode)
        return
    if verdict:
        kind, rule = verdict
        answer(kind, f"git-safety: `{rule}` {NOTES[kind]}", mode)


if __name__ == "__main__":
    main()
