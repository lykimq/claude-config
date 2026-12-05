# config-audit

```text
/plugin marketplace add lykimq/claude-config
/plugin install config-audit@checked-work
```

`/config-audit:config-audit` checks Claude's own config (`~/.claude` and the projects you list): `CLAUDE.md` files, rules, guides, agents, skills, memory and settings, for size, duplicates, broken references and contradictions. Its argument is `global`, a project path, `all` (the default) or `timer`; see [its SKILL.md](skills/config-audit/SKILL.md). The daily run below is optional and needs Linux with systemd.

## Daily audit

To enable it, run `/config-audit:config-audit timer`; Claude asks before it runs `install-timer.sh`. That script copies the timer files into the plugin's data folder (`~/.claude/plugins/data/<id>/timer/`, where `<id>` is the plugin's folder name there), because the plugin folder changes with each version. Run it again after a plugin update. The timer (`claude-config-audit.timer`) runs `daily-config-audit.sh` from that folder at 19:00. The script starts one unattended Opus session that edits your config without asking. Read this before enabling it:

- Cost: one Opus session every day. The script writes the session's cost to `~/.claude/audits/<date>/wrapper.log` as `cost_usd:` when the session's output could be read.
- What it reads: `~/.claude`, and the `CLAUDE.md` and `.claude/` of each project in `~/.claude/audit-projects.txt` (`install-timer.sh` creates it from an example; fill it in), plus your prompts of the last 7 days from sessions in `~/.claude` and those projects. List only projects whose config you wrote yourself: a file in a cloned repository could carry instructions to the session.
- What it may edit: it is given only the tools Read, Glob, Grep, Edit and Write (`--tools`), so it has no shell, and it runs with `--strict-mcp-config` and no MCP config file, so it loads no MCP servers. Deny rules block edits to `hooks/`, `scripts/`, `plugins/`, `commands/`, `output-styles/`, `.sh` and `.py` files and `settings*.json` under `~/.claude`, and to `.claude/settings*.json`, `.claude/hooks/`, `.claude/scripts/`, `.claude/commands/`, `.git/`, `.githooks/`, `.vscode/`, `.envrc`, `.sh` and `.py` files and `.mcp.json` in each listed project. The script's own git calls run with `core.fsmonitor` and `core.hooksPath` turned off. Nothing blocks edits to other project files; only the prompt tells the session to leave them alone; `outside-config.txt` lists files in a listed git repository whose `git status` line changed during the run (a file that was already modified before the run does not show).
- Permissions: the run must write `~/.claude/audits/<date>/report.md`. With an empty `settings.json` that write is refused ("sensitive file", seen on Claude Code 2.1.335 and 2.1.334). Set `permissions.defaultMode` to `"auto"` in `~/.claude/settings.json`, or add an allow rule for `Write(//home/<you>/.claude/audits/**)`; the deny rules above still apply.
- What it leaves: `~/.claude/audits/<date>/` holds `report.md`, `changes.diff` (changes to the backed-up config files, without `skills/synced` and `worktrees`), `backup.tar.gz` (those files before the session) and `new-hooks.txt` (empty when nothing matched; otherwise the added lines that begin with `hooks:`, `command:`, `allowed-tools:`, `permissionMode:` or `mcpServers:`, or with `` !` ``).
- Restore: `tar -C / -xzf ~/.claude/audits/<date>/backup.tar.gz` puts the files back as they were before that day's session. It also overwrites your later edits to those files, and it does not remove files the session created.
- Cleanup: at the start of each run, folders in `~/.claude/audits/` more than 30 days old are deleted. To change the 30, run `systemctl --user edit claude-config-audit.service` and add `Environment=AUDIT_KEEP_DAYS=<days>` under `[Service]`.
- Remove: uninstalling the plugin does not stop the timer. Run `systemctl --user disable --now claude-config-audit.timer`, then delete `claude-config-audit.service` and `claude-config-audit.timer` from `~/.config/systemd/user/`.
