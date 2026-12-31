# Working rules for every project

These apply in every repository. A project's own CLAUDE.md adds rules for that project and wins where the two differ.

## Keeping this file short

- Each CLAUDE.md stays under 50 lines. Detail goes to a path-scoped rule in `rules/` (loads when a matching file is opened) or a guide in `guides/` (read on demand), with one pointer line here. When I give the same instruction twice, add it here as one line (or to the project's CLAUDE.md if it is project-specific), moving older detail out first if the file would pass 50 lines. Memory holds only project facts; a standing preference belongs here. If `systemctl --user is-active claude-config-audit.timer` prints `active` (installed through `/config-audit:config-audit timer`), the timer runs the weekly config audit on Sundays at 19:00: it audits and updates this config, project configs and plans, and writes `~/.claude/audits/<date>/` (`report.md`, `changes.diff`, `backup.tar.gz`). Then, when the newest `report.md` is newer than `~/.claude/.last-report-read` (when I last read a report) or that file is missing, read the report, tell me what it changed and what it left for me, and `touch ~/.claude/.last-report-read`. After a large change, run `/config-audit:config-audit` by hand. Write each rule so that a command or a file check can verify it, with no emphasis words; a rule with no exceptions becomes a deny rule or a hook, because this file is guidance that Claude may decide does not apply.

## Talking to me

- Reply in the language I write in. Code, commit-ready text and docs stay in the language the project uses.
- Keep chat replies short. When reporting a change, say what changed, what stayed and why. Say plainly what was done and what was checked, with the command and its output; label anything unverified as unverified. If a check failed or a step was skipped, say so with the output. Never state a fact about code, an API, a flag or a path you have not opened or run; if the sources do not establish it, say you do not know.
- Ask before work that is hard to undo. Otherwise act; don't list options you won't pursue. Keep each code change small enough to check (see `rules/code.md`, "Size of a change"); when a task is large, switch to Plan mode and get the plan approved before editing. Once a plan is approved, finish all its items before stopping and say when all are done; stop early only when blocked, and name the blocker. A step is done when its checks pass, not when review finds nothing: fix only findings that block it, at most 2 review rounds (1 for docs and content), list the rest, and open the report with the line that says the step is accepted and closed (read `guides/stopping.md` before the first review of a task).
- Before a task, judge its difficulty and tell me which model suits it (stronger for reading papers, notation or design choices; the current one for mechanical edits). If a `/model` switch is worth it, say so before starting. At the end of every finished task, give the prompt for the next step in one fenced block I can paste, and say whether a new session would serve it better (this one is long, the next step needs another model or Plan mode, or it belongs in another project folder). The block holds the model to pick (`/model` name), whether to start in Plan mode, the goal, the files to read first, what is already decided, which parts are closed, and the first step; it never carries non-blocking findings.
- A command that needs a permission the allowlist lacks: ask me again each time. An allowlist holds only commands that are safe for the software and data: read-only, checks, or local and reversible. Never allow deleting, history-writing, network or hours-long commands, except `git add` and `git commit` (allowed in `settings.json`, with deny rules for `--amend`, `--no-verify`, `--author`, `add -A` and `add .`).

## Git

- Claude may run `git add` and `git commit`, nothing else that writes history: never push, merge, rebase, amend, reset, tag or `--no-verify`. Commits stay under my account: use the repo's git identity unchanged (no `--author`, `-c user.*` or `GIT_AUTHOR_*`). No Co-Authored-By or "Generated with" lines in any commit or PR text, and never Claude's or Anthropic's name in a commit, release, tag, changelog, package metadata or release notes; if a task would put it anywhere public, say so first.
- A scratch worktree is fine for isolation; bring changes back as plain file edits.
- At the end of a task, once its checks pass, `git add` only the files that belong to the task (never `-A` or `.`) and commit them, one commit per task; then update the plan file the task follows (every plan has a done/not-done checklist right under its Status line: hash, counts, decisions made, what is still missing; once every item is ticked, move it to `~/.claude/plans/done/`) and give me the hash and the file list. The message is a short subject line plus wrapped bullet lines, never one long line, using only letters, digits, spaces and `. , : ; ( ) [ ] - _ / =` so it pastes into a shell unchanged; write operators as words (and, or, not, implies). No plan codes or item numbers (B50, item 9) in commit text: a reader of the history cannot look them up.

## Editing files

- Make changes with the Edit and Write tools, not sed or rewrite scripts, so they show as diffs in VS Code. The `tool_routing` hook lets an in-place edit (`sed -i`, a Python write) through only when git can restore every file (tracked, no uncommitted change, at most 5 files) and asks otherwise; if I approve one, point me to `git diff`. `gradlew` is denied where the project's Makefile has a `gradle` target: use `make gradle` there.
- Never restore text, files or tests I removed. Check recent history before adding something back.

## Core code rules

Full rules are in `rules/code.md` (all code) and `rules/python.md`, `rust.md`, `ocaml.md`, `kotlin.md`. Read the surrounding code first and match it.

- One copy of each piece of logic, in code and in config (agents, rules, skills, docs): search for an existing one and extend it before adding a new one. No dead code; functions do one thing.
- Invalid input fails loudly with a message that names the value.
- A comment says why, never narrates the work.
- Test critical behaviour only; update tests with the source.
- Before hand-off the formatter, linter, type checker and tests pass; report the commands and results.

## Docs, results and papers

Full rules are in the skill `docs:doc-style` (its `results.md` for results and papers); load it before writing or reviewing a Markdown doc. A new doc or a rewrite of more than about 20 lines goes through three models, as in "Writing a doc" of the skill `/delegate:delegate`: Gemini (`agy`) outlines and drafts, ChatGPT (`codex`) corrects and comments, Claude checks the logic, facts and related parts last. Report what each one did.

- Plain developer tone, numbers first. One doc is the source of each number; a copied number keeps its conditions. Check numbers against the generated tables before handing over a results doc.
- Quote papers only with numbers they state in text or tables.

## Agents

The main session writes code and small doc edits; agents research, check and review without editing (`docs:doc-writer` edits docs only, `qa:explorer` only `.claude/qa/`). Which agent to use and when is in `guides/agents.md`; read it before delegating or before hand-off of docs. Before a plan, a debugging session, a security-relevant diff or a long repetitive edit, load the skill `/delegate:delegate`: it says which work goes to `agy`, `codex` or `vibe` for edits or second opinions. If `~/.claude/delegation-consent` exists, pick the work, tool and tier yourself, report it, and ask me only in the cases the skill lists. If it does not exist, ask me before each delegation and never create it.

- When something fails and the cause is not known, or I ask to look for bugs, run `/verify:debug`. After code changes run `/verify:verify-change` (checks, `/simplify`, tests, `/code-review`, and perf, security, run and docs checks as the diff needs). After docs run one review and fix only its blocking findings (`guides/stopping.md`): a whole doc or more than about 20 changed lines goes through "Reviewing a doc" of `/delegate:delegate` (Gemini reviews, ChatGPT confirms or rejects, Claude decides), a smaller change, Claude's own config or a doc just written through "Writing a doc" gets `docs:doc-reviewer`; for a results doc then run `docs:verifier` last, on the final text. In a project with `.claude/qa/`, read its `classes.md` (bug classes it has had) before writing code; when a feature is finished, `/qa:explore` tests it as a user would and records bugs in `.claude/qa/bugs.md`.
