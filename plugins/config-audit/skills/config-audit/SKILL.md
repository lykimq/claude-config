---
name: config-audit
description: Audits Claude's own configuration (CLAUDE.md files, rules, guides, agents, skills, memory, settings) for size, stale or duplicated content, project facts in global files, broken references and contradictions, and proposes fixes. Use when the user types /config-audit:config-audit or asks to review, clean or optimize the Claude setup, or to install its weekly run. Do not use for the code of a repository (use /auditors:audit).
argument-hint: "[global|<project path>|all|timer]"
disable-model-invocation: true
---

# Config audit

Arguments: the scope (default `all`: `~/.claude` and every project that has a memory folder under `~/.claude/projects/`, its `CLAUDE.md` and its `.claude/`).

Steps:

1. Run the mechanical checks and keep the output: `bash "${CLAUDE_SKILL_DIR}/check.sh"`. Each line is a finding with evidence; no output means those checks pass.
2. Read the files in scope and look for what a script cannot see. For each finding write the file, the line and the quoted text.
   - Duplicates: the same instruction in `CLAUDE.md`, a rule, a guide, an agent or memory. Keep one copy, in the place that loads at the right time (always: `CLAUDE.md`; per file type: a rule; on demand: a guide).
   - Misplaced content: a project's name, paper, tool or command in a global file moves to that project's `CLAUDE.md`, `.claude/rules/` or memory. A standing preference in memory moves to `CLAUDE.md`, because memory only loads in its own folder.
   - Derivable content: a line the agent could learn by reading the repo or `git log` (layout, history, counts that go stale). Keep only what the repo does not say.
   - Memory: an item that git shows as done, a number older than the code, a decision with no reason. A project status file records "Verified at HEAD" and its open items in order.
   - Rules that cannot be checked by a command or a file, or that use emphasis words; a rule with no exceptions should be a `deny` rule or a hook.
   - Contradictions between two files, and agents or skills that overlap.
   - Size: a rule or agent that loads often and is long for what it says.
3. Report one table: finding, file and line, evidence, proposed fix (delete, move to a project, merge, shorten or correct). Then list what you did not check. Don't edit anything yet.
4. Ask which fixes to apply. Before deleting a file, show its first lines. Apply with Edit and Write, then run `check.sh` again and report the output.
5. Leave app-managed state alone: `.credentials.json`, `sessions/`, `session-env/`, `file-history/`, `shell-snapshots/`, `plugins/synced/` and `skills/synced/`.
6. When the audit is done, run `touch ~/.claude/.last-config-audit` so the date of the last audit is on record.

## Weekly run (argument `timer`)

An optional systemd user timer (Linux) runs this audit unattended on Sundays at 19:00 with Opus. That run edits config without asking, and it writes `~/.claude/audits/<date>/` (`report.md`, `changes.diff`, `backup.tar.gz`). Before installing, tell the user three things: it costs one Opus session a week; it reads the projects listed in `~/.claude/audit-projects.txt` and their prompts since the previous run (at least 7 days); and it may edit config files there. Install only after a yes: `bash "${CLAUDE_SKILL_DIR}/timer/install-timer.sh" "${CLAUDE_PLUGIN_DATA}"`. The script copies the timer files into the data folder, because the plugin folder changes with each version. After a plugin update, offer to run it again. Uninstalling the plugin does not stop the timer; the README of this plugin (`plugins/config-audit/README.md`) says how to remove it.
