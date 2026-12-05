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
- Optional, for `delegate.sh`: `codex`, `agy` and `vibe`, each signed in and on the `PATH` of non-interactive shells (set it in `~/.profile`, not only `~/.bashrc`); the script stops when the tool is not found. Set the model names in `delegate.sh` to models your accounts offer. 
- A delegation run sends HEAD, your uncommitted changes and every untracked file that git does not ignore to that tool's provider, so a secrets file missing from `.gitignore` is sent too. To agree once for all runs, `touch ~/.claude/delegation-consent`; without it `delegate.sh` exits with code 3 and Claude asks you before each run.

## After installing

- Fill `~/.claude/audit-projects.txt` with the projects the daily audit should read.
- Each project keeps its own facts, commands and checks in its own `CLAUDE.md`; the global rules point to them ("the project checks").

## Daily audit

The daily audit is optional: `./install.sh --timer` enables it. The timer (`systemd/claude-config-audit.timer`) runs `scripts/daily-config-audit.sh` at 19:00, which starts one unattended Opus session that edits your config without asking. Read this before enabling it:

- Cost: one Opus session every day. The script writes the session's cost to `~/.claude/audits/<date>/wrapper.log` as `cost_usd:` when the session's output could be read.
- What it reads: `~/.claude`, and the `CLAUDE.md` and `.claude/` of each project in `~/.claude/audit-projects.txt`, plus your prompts of the last 7 days from sessions in those folders. List only projects whose config you wrote yourself: a file in a cloned repository could carry instructions to the session.
- What it may edit: it has only Read, Glob, Grep, Edit and Write. Deny rules block edits to `hooks/`, `scripts/`, `plugins/`, `.sh` and `.py` files and `settings*.json` under `~/.claude`, and to `.claude/settings*.json`, `.claude/hooks/`, `.claude/scripts/`, `.sh` and `.py` files and `.mcp.json` in each listed project. Other project files are protected only by the prompt; `outside-config.txt` lists any that changed.
- What it leaves: `~/.claude/audits/<date>/` holds `report.md`, `changes.diff` (everything the session changed), `backup.tar.gz` (the files before the session) and `new-hooks.txt` if the session added a hook line.
- Restore: `tar -C / -xzf ~/.claude/audits/<date>/backup.tar.gz` puts the files back as they were before that day's session. It also overwrites your later edits to those files, and it does not remove files the session created.
- Cleanup: at the start of each run, folders in `~/.claude/audits/` more than 30 days old are deleted. To change the 30, run `systemctl --user edit claude-config-audit.service` and add `Environment=AUDIT_KEEP_DAYS=<days>` under `[Service]`.
