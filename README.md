# claude-config

claude-config is a set of Claude Code plugins plus a starter `~/.claude` config that add verification before hand-off, read-only review agents and guards on git history.

Claude will tell you the work is done when it is not. I stopped arguing with that and put checks around it. A skill runs before every hand-off, and review agents cannot edit what they review. Hooks refuse the few things I never want, such as a push. A hook is a script Claude Code runs on its own at set moments: before a shell command, after an edit, or when Claude stops (a "Stop hook").

It comes in two parts:

- A plugin marketplace (a repository that `/plugin` can install from), `checked-work`, with nine small plugins: review agents, skills for verification and audits, hooks, and a script that hands well-specified work to other AI coding CLIs in a scratch copy of the repository.
- A starter you copy with `install.sh`: global working rules, code rules, the agent guide and settings. Plugins cannot carry these.

What I believe, and what the setup does about it:

- A rule in `CLAUDE.md` can only ask; a hook can refuse. Anything I never want goes in a hook, and `CLAUDE.md` keeps the rest.
- A reviewer that can edit "fixes" its findings and hides them. The review agents have no Edit or Write tool; the main session edits, and the one agent that writes (`docs:doc-writer`) touches docs only.
- "Done" means a command ran and its output was read. The report says what was checked and labels the rest unverified.
- One task, one commit, and history stays mine: Claude may stage and commit, never push, rebase or amend.
- Small plugins you can take one at a time. `git-safety` alone is useful; `verify` needs `auditors`.

## Install

The repository is not published yet: `<owner>/<repo>` and `<this repo>` below are placeholders, and these steps work only once it is.

The plugins, in Claude Code. These three are the core: `verify` runs checks before hand-off, `auditors` holds the review agents `verify` calls, and `git-safety` blocks history-changing git commands. [Plugins](#plugins) describes all nine.

```text
/plugin marketplace add <owner>/<repo>
/plugin install verify@checked-work
/plugin install auditors@checked-work
/plugin install git-safety@checked-work
```

Add the others the same way (`docs`, `research`, `comment-limit`, `grill-me`, `delegate`, `config-audit`). Install `verify` and `auditors` together.

The starter, from a clone. It writes into `~/.claude`, including your `CLAUDE.md`, with a backup of anything it replaces:

```bash
git clone <this repo> ~/claude-config
cd ~/claude-config
./install.sh
```

`install.sh` copies `CLAUDE.md`, `rules/`, `guides/agents.md` and `settings.json` into `~/.claude`. Before it replaces a file that differs, it saves the old one under `~/.claude/backups/claude-config-<time>/`. It never replaces an existing `settings.json`: it writes `settings.json.new` next to it, for you to merge by hand. At the end it lists the commands it could not find; off Linux it reports `jq` and `notify-send`, which only the two notification hooks need.

<details>
<summary>Upgrading from the copy-only install</summary>

Earlier versions of `install.sh` copied the agents, skills, hooks, scripts, the docs rules (`rules/docs-style.md`, `rules/results.md`) and the guides that are now in plugins into `~/.claude`, and wired the hooks in `settings.json`. Next to the plugins, those copies run twice and no longer get updates. `install.sh` lists the ones it finds and removes nothing. Delete them by hand (a backup first is wise), and remove the four hook entries that point at `~/.claude/hooks/` from your `settings.json`. If you had the daily timer, run `systemctl --user disable --now claude-config-audit.timer`, then, after installing `config-audit`, run `/config-audit:config-audit timer`.

</details>

## Plugins

<details>
<summary>The nine plugins</summary>

| Plugin | What it adds |
| :--- | :--- |
| `verify` | `/verify:verify-change` (checks before hand-off), `/verify:harden` (stronger tests), `/verify:speedup`, `/verify:shrink`, the `commit-planner` agent, and a Stop hook that reminds Claude to run `/verify:verify-change` after editing code. Its skills call the auditors' agents, so install `auditors` too. |
| `auditors` | Read-only agents: code, design, security, perf, test and docs auditors, and `invariant-finder`. `/auditors:audit` runs them in parallel and verifies their findings. `/auditors:verify-tools` is the per-language list of profilers, property testers, mutation testers and similar tools. |
| `docs` | `doc-writer` (edits docs only), `doc-reviewer`, `verifier` (checks numbers and claims against the data), and the `doc-style` skill: one Markdown format, rules for results docs, signs of AI-written prose. |
| `research` | `researcher`, `statistician`, `codebase-guide`, and an Edit/Write hook that flags paper citations in code comments and docstrings. |
| `comment-limit` | An Edit/Write hook that blocks Python and Kotlin docstrings and comment blocks over two lines. Separate from the others because a plugin's hooks can only be turned off by disabling the whole plugin. |
| `grill-me` | `/grill-me:grill-me`: Claude questions you about an idea until you can commit to it. |
| `delegate` | `/delegate:delegate` and `delegate.sh`: runs `agy` (Antigravity), `codex` (Codex CLI) or `vibe` (Mistral Vibe) on a brief in a copy of the repo, in edit or review mode. It sends the repo's files to that tool's provider; see [Requirements](#requirements). |
| `git-safety` | A Bash and Monitor hook that denies git calls rewriting or publishing history; see [What git-safety enforces](#what-git-safety-enforces). |
| `config-audit` | `/config-audit:config-audit` checks Claude's own config, with an optional daily systemd run; see [Daily audit](#daily-audit). |

</details>

## Starter

<details>
<summary>What <code>install.sh</code> copies</summary>

| Path | What it does |
| :--- | :--- |
| `CLAUDE.md` | Global working rules, loaded in every session: how to report, git limits, editing, code quality. Written in the first person ("me" is you); see [Make it yours](#make-it-yours). |
| `rules/` | Rules that load when a matching file is opened: `code`, `python`, `rust`, `ocaml`, `kotlin`, and `docs`, which points Markdown work to the `docs:doc-style` skill. |
| `guides/agents.md` | The session workflow: model choice, which agent or skill to use when, briefing, parallel work and cost. |
| `settings.json` | Allows `git add` and `git commit`; denies push, merge, rebase, reset, tag, `commit --amend`, `--no-verify`, `-n`, `--author`, `-a`, `add -A`, `add --all` and `add .` as a second layer behind the git-safety hook. Desktop notifications through `notify-send`. |

</details>

The repository also has `tests/`, which `install.sh` does not copy: `python3 -I -B -m pytest -p no:cacheprovider tests/` (needs pytest) checks that sample commands are denied, allowed or put to you as a question by the git-safety hook.

## How a session runs

1. The session starts with `CLAUDE.md` loaded. For a task, Claude first says which model suits it. A large task goes to Plan mode (Claude Code's mode in which Claude reads and writes a plan but edits nothing), and Claude edits only after you approve the plan.
2. Claude edits. The code rules load when it opens a matching file. After each Edit or Write, the `comment-limit` hook blocks long comment blocks and the `research` hook flags paper citations. Before each shell command, `git-safety` denies history-changing git calls.
3. When the code works, Claude runs `/verify:verify-change`: project checks, `/simplify` (a Claude Code skill that cleans up the diff), a failing-then-passing test, `/code-review` (a Claude Code skill that reviews the diff for bugs), then perf, security, a real run or doc checks as the diff needs. If Claude tries to stop after editing code without a finished run, the Stop hook sends it back.
4. Changed docs go to `docs:doc-reviewer`, and results docs then go to `docs:verifier`.
5. Claude stages only the task's files, commits once with a plain message, updates the plan file (the file that records the task's status, decisions and next step), and ends with a prompt for the next step that you can paste.

Long, checkable work or a second opinion can go to another CLI through `/delegate:delegate`. The daily `config-audit` run keeps the config itself in shape.

## Requirements

- Claude Code, `git`, `python3`.
- `jq` and `notify-send` for the notification hooks in the starter's `settings.json` (Linux). On another OS, change or remove those two hooks.
- Optional, for `delegate`: `codex`, `agy` and `vibe`, each signed in and on the `PATH` of non-interactive shells (set it in `~/.profile`, not only `~/.bashrc`); the script stops when the tool is not found. `plugins/delegate/skills/delegate/delegate.sh` ships example model names; replace each with a model your account offers, in a fork, because an edit to the installed copy is lost at the next plugin update.
- A delegation run sends HEAD, your uncommitted changes and every untracked file that git does not ignore to that tool's provider (Google, OpenAI or Mistral), so a secrets file missing from `.gitignore` is sent too. To agree once for all runs, `touch ~/.claude/delegation-consent`; without it `delegate.sh` exits with code 3 and Claude asks you before each run.

## Make it yours

- Each project keeps its own facts, commands and checks in its own `CLAUDE.md`; the global rules point to them ("the project checks").
- `CLAUDE.md` is written in the first person, and "me" is you. Edit its "Talking to me" section first: the reply language, the short-reply rule and the hand-off prompt after each task are my taste.
- Delete the `rules/` files for languages you do not use. They load only when a matching file is opened, so leaving them costs nothing.
- Install only the plugins you want. `comment-limit` is its own plugin because a plugin's hooks can only be turned off by disabling the whole plugin.
- Agent models are the `model:` line in each agent's frontmatter (Opus for design, security and results text, Sonnet for checks). To change one, or anything else in a plugin, fork the repository and add your fork as the marketplace: an edit to the installed copy is lost at the next update. Raise `version` in the plugin's `plugin.json` when you publish a change, because installed copies stay on their version until it changes.

## What git-safety enforces

The git-safety hook, `plugins/git-safety/hooks/git_safety.py`, runs before every Bash and Monitor command and denies it when any git call in it is one of:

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

The daily audit is optional and needs Linux with systemd. To enable it, run `/config-audit:config-audit timer`; Claude asks before it runs `install-timer.sh`. That script copies the timer files into the plugin's data folder (`~/.claude/plugins/data/<id>/timer/`), because the plugin folder changes with each version. Run it again after a plugin update. The timer (`claude-config-audit.timer`) runs `daily-config-audit.sh` from that folder at 19:00. The script starts one unattended Opus session that edits your config without asking. Read this before enabling it:

- Cost: one Opus session every day. The script writes the session's cost to `~/.claude/audits/<date>/wrapper.log` as `cost_usd:` when the session's output could be read.
- What it reads: `~/.claude`, and the `CLAUDE.md` and `.claude/` of each project in `~/.claude/audit-projects.txt` (`install-timer.sh` creates it from an example; fill it in), plus your prompts of the last 7 days from sessions in those folders. List only projects whose config you wrote yourself: a file in a cloned repository could carry instructions to the session.
- What it may edit: it has only Read, Glob, Grep, Edit and Write. Deny rules block edits to `hooks/`, `scripts/`, `plugins/`, `.sh` and `.py` files and `settings*.json` under `~/.claude`, and to `.claude/settings*.json`, `.claude/hooks/`, `.claude/scripts/`, `.sh` and `.py` files and `.mcp.json` in each listed project. Other project files are protected only by the prompt; `outside-config.txt` lists any that changed.
- What it leaves: `~/.claude/audits/<date>/` holds `report.md`, `changes.diff` (everything the session changed), `backup.tar.gz` (the files before the session) and `new-hooks.txt` if the session added a hook line.
- Restore: `tar -C / -xzf ~/.claude/audits/<date>/backup.tar.gz` puts the files back as they were before that day's session. It also overwrites your later edits to those files, and it does not remove files the session created.
- Cleanup: at the start of each run, folders in `~/.claude/audits/` more than 30 days old are deleted. To change the 30, run `systemctl --user edit claude-config-audit.service` and add `Environment=AUDIT_KEEP_DAYS=<days>` under `[Service]`.
- Remove: uninstalling the plugin does not stop the timer. Run `systemctl --user disable --now claude-config-audit.timer`, then delete `claude-config-audit.service` and `claude-config-audit.timer` from `~/.config/systemd/user/`.

## License

MIT, see [LICENSE](LICENSE).
