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
| `hooks/` | Edit/Write hooks that flag paper citations and long comments in code; a Stop hook that reminds you to run `/verify-change`. |
| `settings.json` | Allows `git add` and `git commit`; denies push, merge, rebase, reset, tag, `--amend`, `--no-verify`, `add -A`. Desktop notifications through `notify-send`. |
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
- Optional, for `delegate.sh`: `codex`, `agy` and `vibe`, each signed in and on the `PATH` of non-interactive shells (set it in `~/.profile`, not only `~/.bashrc`); the script stops when the tool is not found. Set the model names in `delegate.sh` to models your accounts offer. Code you delegate is sent to that tool's provider.

## After installing

- Fill `~/.claude/audit-projects.txt` with the projects the daily audit should read.
- Each project keeps its own facts, commands and checks in its own `CLAUDE.md`; the global rules point to them ("the project checks").
