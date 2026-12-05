# claude-config

A Claude Code setup for careful, checked work: global working rules, review agents, skills for verification and audits, hooks, and a script that hands well-specified work to other AI coding CLIs in a scratch git worktree.

## What is here

| Path | What it does |
| :--- | :--- |
| `CLAUDE.md` | Global working rules, loaded in every session: how to report, git limits, editing, code quality. Written in the first person ("me" is you); edit "Talking to me" to taste. |
| `rules/` | Rules that load when a matching file is opened: `code`, `python`, `rust`, `ocaml`, `kotlin`, `docs-style`, `results`. |
| `guides/` | Read on demand: which agent to use (`agents.md`), handing work to other AI CLIs (`delegation.md`), verification tools, audit report format, signs of AI writing. |
| `agents/` | 14 subagents. All are read-only reviewers except `doc-writer`, which edits docs: code, design, security, perf, test and docs auditors, `invariant-finder`, `verifier`, `doc-reviewer`, `researcher`, `statistician`, `codebase-guide`, `commit-planner`. |
| `skills/` | `/verify-change` (checks before hand-off), `/audit` (whole-repo audit), `/harden` (stronger tests), `/speedup`, `/shrink`, `/config-audit`, `/grill-me`, `markitdown`. |
| `hooks/` | `git_safety.py`, a Bash and Monitor hook that denies git calls rewriting or publishing history (see [What git-safety enforces](#what-git-safety-enforces)); Edit/Write hooks that flag paper citations and long comments in code; a Stop hook that reminds you to run `/verify-change`. |
| `settings.json` | Allows `git add` and `git commit`; denies push, merge, rebase, reset, tag, `commit --amend`, `--no-verify`, `-n`, `--author`, `-a`, `add -A`, `add --all` and `add .` as a second layer behind `git_safety.py`. Desktop notifications through `notify-send`. |
| `tests/` | `python3 -I -B -m pytest -p no:cacheprovider tests/` (needs pytest) checks that sample commands are denied, allowed or put to you as a question by the git-safety hook. `install.sh` does not copy it. |
| `scripts/delegate.sh` | Runs `agy`, `codex` or `vibe` on a brief in a copy of the repo, in edit or review mode. See `guides/delegation.md`. |
| `scripts/daily-config-audit.sh`, `systemd/` | Optional daily run that audits `~/.claude` and the projects listed in `~/.claude/audit-projects.txt`, keeps a backup and writes a report and a diff to `~/.claude/audits/<date>/`. |

## Install

```bash
git clone <this repo> ~/claude-config
cd ~/claude-config
./install.sh            # add --timer to enable the daily audit (Linux, systemd)
```

`install.sh` copies the files into `~/.claude`. Before it replaces a file that differs, it saves the old one under `~/.claude/backups/claude-config-<time>/`. It never replaces an existing `settings.json`: it writes `settings.json.new` next to it, for you to merge by hand. At the end it lists the commands it could not find.

To take only part of the setup, copy single files instead: for example `cp agents/verifier.md ~/.claude/agents/`.

## Requirements

- Claude Code, `git`, `python3`.
- `jq` and `notify-send` for the notification hooks (Linux). On another OS, change or remove those two hooks.
- `markitdown` for the `markitdown` skill; `uv` if your projects use it.
- Optional, for `delegate.sh`: `codex`, `agy` and `vibe`, each signed in and on the `PATH` of non-interactive shells (set it in `~/.profile`, not only `~/.bashrc`); the script stops when the tool is not found. Set the model names in `delegate.sh` to models your accounts offer. 
- A delegation run sends HEAD, your uncommitted changes and every untracked file that git does not ignore to that tool's provider, so a secrets file missing from `.gitignore` is sent too. To agree once for all runs, `touch ~/.claude/delegation-consent`; without it `delegate.sh` exits with code 3 and Claude asks you before each run.

## After installing

- Fill `~/.claude/audit-projects.txt` with the projects the daily audit should read.
- Each project keeps its own facts, commands and checks in its own `CLAUDE.md`; the global rules point to them ("the project checks").

## What git-safety enforces

The git-safety hook, `hooks/git_safety.py`, runs before every Bash and Monitor command and denies it when any git call in it is one of:

- `git push`, `merge`, `rebase`, `reset` or `tag`, with any options;
- `git commit` with `--amend`, `--no-verify` or `-n`, `--author`, `--all` or `-a`;
- `git add` with `-A`, `--all`, `--no-ignore-removal`, `-u` or `--update`;
- `git add` or `git commit` with a path that covers a whole tree once normalised (`.`, `./`, `*`, `./*`, `/`, `..`, `../..`, `src/..`, `../repo` from inside `repo`), a path to the directory git runs in or a folder above it (absolute, or starting with `~`, `$HOME` or `$PWD`; the directory is the session's, changed by `cd dir &&` and `git -C dir`), or a path starting with `:` (`:/`, `:!x`).

`git stage` counts as `git add`.

It finds the call and the option in any position:

- after `cd x &&`, `;`, `|`, a new line (lines joined with a trailing `\` count as one), or a redirection (`2>&1`);
- after the options git takes before the subcommand (`git -C dir push`);
- inside `$(...)`, backticks (nested ones too), `<(...)`, `>(...)` and `eval`;
- in a script given to a shell with `-c`, as a heredoc or as a here-string (`bash -euo pipefail -c '...'`, `bash <<'EOF'`, `bash <<< '...'`, `fish -c`, `script -c`);
- with the shell or `eval` after `VAR=1` or a shell keyword (`KEYWORDS` in the hook: `do`, `then`, `if`, `{` ...), or as the first shell or `eval` after a launcher (`WRAPPERS`: `sudo`, `env`, `xargs`, `timeout`, `find`, `uv`, `uvx` ...);
- in bundled short options (`-nm`, `-am`) and in long options shortened to a prefix of at least 4 characters counting the two dashes (`--am`).

Any other heredoc body (the lines between `<<EOF` and `EOF`) is not read as commands, so a commit message may name these commands; with an unquoted `<<EOF` its `$(...)` and backticks are still checked, since the shell runs them. The hook reads words, not what git will do, so `echo git push` is denied too.

The hook asks you, instead of denying, when it cannot see enough: a command it cannot parse (unbalanced quotes, a heredoc with no end line), a shell run directly (not through a launcher) that reads its script from stdin (`echo ... | bash`, `bash < file`), a path for `git add` or `git commit` that a substitution may turn into a whole tree (`git add $(git diff --name-only)`; `"$(pwd)/src/a.py"` is fine), and any error the hook raises while checking. A hook that times out (20 s) or cannot start lets the command run.

What it does not catch: git aliases, scripts that call git (including `bash script.sh`), commands built from variables (`g=git; $g push`), git subcommands not listed above (`pull`, `branch -f`, `update-ref`), and identity changes through `-c user.*` or `GIT_AUTHOR_*`. Those are left to the rules in `CLAUDE.md`. The deny rules in `settings.json` stay as a second layer; a rule such as `Bash(git commit --amend*)` matches only a command that starts with that text, so `git commit -m x --amend` passes it.

## Daily audit

The daily audit is optional: `./install.sh --timer` enables it. The timer (`systemd/claude-config-audit.timer`) runs `scripts/daily-config-audit.sh` at 19:00, which starts one unattended Opus session that edits your config without asking. Read this before enabling it:

- Cost: one Opus session every day. The script writes the session's cost to `~/.claude/audits/<date>/wrapper.log` as `cost_usd:` when the session's output could be read.
- What it reads: `~/.claude`, and the `CLAUDE.md` and `.claude/` of each project in `~/.claude/audit-projects.txt`, plus your prompts of the last 7 days from sessions in those folders. List only projects whose config you wrote yourself: a file in a cloned repository could carry instructions to the session.
- What it may edit: it has only Read, Glob, Grep, Edit and Write. Deny rules block edits to `hooks/`, `scripts/`, `plugins/`, `.sh` and `.py` files and `settings*.json` under `~/.claude`, and to `.claude/settings*.json`, `.claude/hooks/`, `.claude/scripts/`, `.sh` and `.py` files and `.mcp.json` in each listed project. Other project files are protected only by the prompt; `outside-config.txt` lists any that changed.
- What it leaves: `~/.claude/audits/<date>/` holds `report.md`, `changes.diff` (everything the session changed), `backup.tar.gz` (the files before the session) and `new-hooks.txt` if the session added a hook line.
- Restore: `tar -C / -xzf ~/.claude/audits/<date>/backup.tar.gz` puts the files back as they were before that day's session. It also overwrites your later edits to those files, and it does not remove files the session created.
- Cleanup: at the start of each run, folders in `~/.claude/audits/` more than 30 days old are deleted. To change the 30, run `systemctl --user edit claude-config-audit.service` and add `Environment=AUDIT_KEEP_DAYS=<days>` under `[Service]`.
