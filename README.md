# claude-config

This is how I write code with Claude Code every day, packaged as plugins and a starter `~/.claude` config. Claude writes; read-only agents, other AIs and hooks check. The aim is that what reaches me has been tested and reviewed, with the evidence attached.

I built it because Claude kept saying "done" when it was not, agreed with itself when reviewing its own work, and now and then ignored a rule in `CLAUDE.md`. A hook (a script Claude Code runs on its own before a command, after an edit or when Claude stops) can refuse where a rule can only ask, so the git limits that must hold are hooks and the rest stay rules.

It suits work on a real repository where a wrong change costs more than a slower session: libraries, apps, data pipelines, research code and its reports. For a quick prototype or a throwaway script, the checks cost more than they save.

## What sets these agents, skills and rules apart

Some shared collections give each agent a persona ("you are a senior engineer") and each skill or rule a list of advice. Here each piece says what it must produce and how that is checked:

- Agents are defined by what they cannot do and what they must return. Reviewers have no Edit or Write tool. The review and audit prompts fix the evidence to give (file and line, the quote, the command) and the shape of the report, such as the verifier's five verdicts.
- The verification skills are procedures that end in a command and its output. `/verify:verify-change` needs a test that fails without the change; `/verify:speedup` needs a differential check and a benchmark; a property test result says "held for N generated cases", never "proved".
- Rules are testable and loaded when needed. Each rule is written so that a command or a file check can verify it, with no emphasis words; the global file stays under 50 lines and the rest loads by file type ([How the rules are laid out](#how-the-rules-are-laid-out)). A rule with no exceptions becomes a hook, and the git and delegation hooks have their own tests.
- Writing has its own checks. Docs follow one style skill with a checklist of signs of AI-written prose, and every number is traced to its source before a doc is handed over ([Research and docs](#research-and-docs)).
- One copy of each instruction. A rule says each instruction has one home, and `/config-audit:config-audit` finds duplicates, contradictions and broken references across `CLAUDE.md`, rules, agents, skills and memory.
- More than one vendor. Plans and bugs can get a second reading from Codex CLI or Antigravity, and security-relevant diffs from Codex CLI, because a second model sees mistakes that Claude's reading shares with its earlier reasoning.
- Each piece came from a failure I met. There are nine small plugins, and you can install them one at a time.

## A session, from my side

The [starter](#starter) config gives the working rules behind every step; the plugins add the outside reviews in steps 2 and 4, the hooks in step 3 and the checks in step 5.

1. I describe the task. Claude first says how hard it is and which model suits it: a stronger one for papers, notation or design choices, the current one for mechanical edits. If a `/model` switch is worth it, it says so before starting.
2. A large task (more than about 3 files or 100 changed lines, a change to shared code or a public interface, or several separate behaviours) goes to Plan mode, where Claude writes a plan and edits nothing until I approve it. Before I approve, Codex CLI and Antigravity, coding tools from OpenAI and Google, review the draft plan in parallel for weak points and missing cases (`/delegate:delegate`). If the idea itself is still loose, `/interview-me:interview-me` questions me until I can commit to it.
3. Claude edits in small steps, each with the command that proves it. The code rules load when a code file opens: reuse before writing, one copy of each piece of logic, no dead code, comments only for why. `git-safety` checks every shell command; `comment-limit` checks edits to Python and Kotlin, and `research` checks edits to Python, TypeScript, Rust, OCaml and shell files.
4. A bug starts with a reproduction: a failing test or the exact command, output pasted. After two failed fixes, Codex CLI and Antigravity get the symptom, repro and log and return ranked hypotheses; Claude runs the test for each.
5. When the code works, `/verify:verify-change` runs: project checks, `/simplify`, the tests (a new test must fail without the change), `/code-review` on the final diff, then perf, security, a real run or doc checks as the diff needs. `/simplify` and `/code-review` are skills built into Claude Code. If Claude tries to stop after editing code without this run, a Stop hook reminds it and sends it back.
6. Claude commits only the task's files, one commit with a plain message, and updates the plan file (the file that records the task's status, decisions and next step). It reports the hash, what changed and what stayed, the commands it ran with their output, and what it did not verify.
7. It ends with a prompt for the next step in one block I can paste: the model, Plan mode or not, the goal, files to read first, what is decided, the first step. It also says when a new session would serve better.

The end of a task looks like this (an invented example, shortened):

````text
Changed: src/parser.py (empty input now raises ValueError naming the file),
tests/test_parser.py (new test, fails without the change).
Stayed: the CLI flags, so callers need no change.
Checked: uv run ruff check && uv run basedpyright && uv run pytest -q
  -> 0 errors, 0 errors, 84 passed in 0.61s
/code-review (medium effort): 1 finding (missing None check), fixed and rerun.
Not verified: behaviour on Windows paths.
Commit 3f2a9c1: src/parser.py, tests/test_parser.py; plan file updated.

Next step, new session recommended (this one is long):
```
/model sonnet, no Plan mode
Goal: report the line number in parser errors.
Read first: src/parser.py, tests/test_parser.py.
Decided: errors are ValueError with the file name.
First step: a failing test for a bad line 3.
```
````

Between tasks, I start these by hand:

- `/auditors:audit` before a release or a public push.
- `/verify:harden` when a module matters.
- `/verify:speedup` when code is slow, `/verify:shrink` when it is large.

Once a week, on Sunday at 19:00, an optional timer runs an unattended session that audits and edits my config (`config-audit`, costs and limits in [Requirements](#requirements)), and the first session after it tells me what it changed.

## How the rules are laid out

`CLAUDE.md` is loaded into every session and stays in the context for the whole of it, so each line costs tokens on every turn, and a long file buries the rules that matter. That is why the global `CLAUDE.md` stays under 50 lines: it holds the working rules that apply everywhere (how to report, git limits, editing, core code rules), and each topic that needs detail gets one pointer line to where the detail lives.

```text
~/.claude/CLAUDE.md          global rules, under 50 lines, every session
~/.claude/rules/*.md         code, python, rust, ocaml, kotlin, docs: load only when a matching file opens
~/.claude/guides/agents.md   which agent to use when: read before delegating or handing over docs
plugin agents and skills     one-line description up front; the body loads only when called
<project>/CLAUDE.md          the project's facts, commands and checks
<project>/.claude/rules/     the project's own path-scoped rules
<project>/.claude/agents/    the project's own agents
```

The global rules are general; each project adds its own `CLAUDE.md` with its facts, its check commands and its data rules, and its own rules and agents under `.claude/`. Where the two differ, the project wins. The global rules say "the formatter, linter, type checker and tests pass" without naming a tool, and the project's `CLAUDE.md` names the commands, so the same global file works in a Python, Rust or Kotlin repository.

The size is kept by a rule of its own: a detail goes to a path-scoped rule or a guide, and an instruction I give twice becomes one line, moving older detail out first if the file would pass 50 lines. `/config-audit:config-audit` checks the size of each file, along with duplicates, broken references and rules that contradict each other.

## How the work is checked

- Separate writer and reviewers: the review agents have only Read, Grep, Glob and Bash (no Edit or Write), and their prompt forbids editing, so a finding is reported and the code stays as it was. They are briefed with the code and the spec, not with Claude's conclusion.
- A second vendor: Codex and Antigravity review plans and debugging, and Codex reviews security-relevant diffs, because a second model sees mistakes that Claude's reading shares with its earlier reasoning. Their findings are leads; Claude opens the cited line before acting.
- Tests that can fail: a new test must fail without the change. `/verify:harden` adds property tests (random inputs checked against a rule) and mutation testing (small bugs planted to see whether a test notices), which catch tests that pass no matter what.
- Same behaviour, measured speed: `/verify:speedup` compares old and new output on the same inputs and keeps only gains a benchmark measures.
- Denied git commands: `git-safety` denies push, rebase, amend, `--no-verify`, `git add .`, commands that delete work (`clean`, `checkout`, `branch -D`, `stash drop`) and identity overrides before they run, asks about git and gh calls it does not know, and `tests/` checks it on sample commands. Its [README](plugins/git-safety/README.md) lists what it misses.
- Named tools: `/auditors:verify-tools` is one table, with a column each for Python, Rust, OCaml and Kotlin, of profilers, benchmarks, property testers, provers, mutation testers, fuzzers and coverage tools (Hypothesis, proptest, Kani, mutmut, cargo-mutants and more). Without a prover a result reads "held for N generated cases", never "proved".
- Narrow permissions: my allowlist holds only read-only, checking or local and reversible commands; anything else asks me each time. Claude may run `git add` and `git commit`, nothing else that writes history.
- Mistakes turned into rules: when I give the same instruction twice, it becomes one line in `CLAUDE.md`, and a rule with no exceptions becomes a hook or a deny rule. A project can keep `.claude/error_log.md`; the doc checkers (`doc-reviewer` and `verifier`, see [Research and docs](#research-and-docs), and `docs-auditor`, which compares all docs with the code) tag each finding with the past mistake it matches, and `doc-writer` reads it before changing a result.

## How context and cost stay low

- Small context at the start: only the short `CLAUDE.md` files and one-line descriptions of agents and skills load up front ([How the rules are laid out](#how-the-rules-are-laid-out)), so a Kotlin session never carries the Rust rules.
- Model per agent: each agent's frontmatter fixes its model. Sonnet does lookups, code checks and the cold read of docs; Opus does design, security, research, invariants, doc writing and the final check of numbers.
- Short agent results: an agent is asked for a fixed shape, such as "at most 5 findings, each with file:line and one line of evidence". Agents run in parallel only for 3 or more independent pieces, at most 4 at a time; `/auditors:audit`, started by hand, is the exception: a full audit runs six auditors together.
- Quiet commands: tests and builds run quiet, long logs go to a file, and the report quotes the summary line.
- State in files: the plan file holds what is done, the hashes and the next step, so a new session starts from the hand-off prompt and does not need the old context.
- Outside help for long edits: repetitive edits go to Antigravity or Codex in a copy of the repo; Claude writes the brief, reviews the diff and copies back what passes.

## Research and docs

A generated doc can read well and still carry a number without its conditions, a citation the paper does not support, a summary stronger than the result, or prose that sounds like a template. Three agents and a style skill write and check docs, and two more agents do the research behind them.

- `research:researcher` (Opus): quotes the sentence or table entry behind each point, with page or table number, and only numbers the paper states in text or tables. It traces a repeated number to the study that first reported it, so five papers citing one study count as one source, and it says plainly when the literature does not answer the question.
- `research:statistician` (Opus): names the weakest link from question to conclusion, recomputes key values from the stored data, and says how far the conclusion moves if a flaw is fixed. It keeps "could not tell" apart from "no effect".
- `docs:doc-writer` (Opus, edits docs only): takes every number from its source with the command that prints it, never from memory. Before shortening, it lists the old text's numbers, conditions and words like "all" or "only", and checks that none changed meaning. It then reads its draft against a list of signs of AI-written prose and replaces each generic sentence with the specific fact.
- `docs:doc-reviewer` (Sonnet): reads cold, as someone who has not seen the code: undefined terms, skipped steps, sentences it had to read twice, text that repeats another doc.
- `docs:verifier` (Opus): runs last, on the final text. It traces every number and claim to the command, file or paper page behind it, compares docs that state the same fact, and marks each finding wrong, unsupported, inconsistent, overstated or unclear. A "verified" in another agent's report is a claim it checks too.
- `docs:doc-style` (skill): one format for every Markdown doc, a voice section (plain words first, why as well as what, no filler), rules for results docs and for quoting papers, and `ai-writing-signs.md`, a checklist of signs of AI-written prose taken from Wikipedia's "Signs of AI writing". The fix it asks for is a fact from a source, not a synonym: if no fact exists, the sentence is cut.

After the writer's own pass, a reviewer and a verifier that cannot edit check the doc, so a set of docs reads as one and every number in it has a source.

## What is inside

| Plugin | What it gives |
| :--- | :--- |
| `verify` | `/verify:verify-change`, `/verify:harden`, `/verify:speedup`, `/verify:shrink`, `commit-planner` (splits a diff holding several tasks into commits), the Stop hook |
| `auditors` | Read-only security, design, code, test, docs and perf auditors, `invariant-finder` (lists the invariants code relies on, for `harden`), `/auditors:audit`, `/auditors:verify-tools` |
| `git-safety` | The hook that denies git and gh commands that delete work or change history, and asks about unknown ones ([README](plugins/git-safety/README.md)) |
| `delegate` | `/delegate:delegate`: briefs for `agy` (Antigravity), `codex` (Codex CLI) and `vibe` (Mistral Vibe), in edit or review mode |
| `docs` | `doc-writer`, `doc-reviewer`, `verifier`, `doc-style` |
| `research` | `researcher`, `statistician`, `codebase-guide` (explains an unfamiliar repository), a hook that flags paper citations in code comments |
| `comment-limit` | A hook that blocks comment blocks over two lines in Python and Kotlin |
| `interview-me` | `/interview-me:interview-me` |
| `config-audit` | `/config-audit:config-audit` and the optional weekly timer ([README](plugins/config-audit/README.md)) |

## Adding your own languages and areas

The rules cover the languages I use (Python, Rust, OCaml, Kotlin). Everything else is added the same way: the general rule goes where it loads at the right time, and a check that must always hold becomes a hook. Rules belong to the starter: edit them in your clone and run `./install.sh` again. Plugin files (the tools table, the hooks) change in a private fork added as your marketplace, so plugin updates do not overwrite them.

A new language, for example Go:

1. Write `rules/go.md` after `rules/python.md`: a `paths:` header (`"**/*.go"`, `"**/go.mod"`), then the formatter, linter, type and test commands, the project layout, and the idioms you want. It loads only when a `.go` file or `go.mod` opens.
2. Add `"**/*.go"` to the `paths:` of `rules/code.md`, so the general code rules load too.
3. Add a Go column to the table in `plugins/auditors/skills/verify-tools/SKILL.md` (profiler, benchmark, property tests, mutation testing, dead code, coverage, fuzzing), so `harden`, `speedup`, `shrink` and the auditors name real tools.
4. If you want the hooks on Go files, add the suffix to `SPAN_FINDERS` in `plugins/comment-limit/hooks/check_comment_length.py` (with a function that finds Go comment blocks) and to `CODE_SUFFIXES` in `plugins/research/hooks/check_paper_citations.py` and in `plugins/verify/hooks/remind_verify_change.py` (the Stop reminder).
5. Raise `version` in each changed plugin's `plugin.json`, so installed copies update.

Other areas follow the same pattern. The rows below are suggestions; none of the rule files or hooks in them exist in this repository yet. Pick the place by when the rule should load:

| Area | Rule (loads by file) | Agent or skill (on demand) | Hook (always) |
| :--- | :--- | :--- | :--- |
| GUI and design | `rules/ui.md` on `**/*.tsx`, `**/*.kt` screens: components, accessibility, states to cover | a read-only UI reviewer that checks screenshots against the design | none: no command can check a UI rule |
| CI | `rules/ci.md` on `.github/workflows/**`: pinned action versions, least permissions, cache keys | list the CI steps as the lint and test commands in the project's `CLAUDE.md`, so `/verify:verify-change` runs them | deny edits that add `secrets` to a `pull_request_target` workflow |
| Security | `rules/security.md` on input, auth and SQL code | `auditors:security-auditor` already exists; add your threat model to its brief | deny commands that print secrets or `.env` files |
| Production and deploy | `rules/deploy.md` on `Dockerfile`, `k8s/**`: health checks, limits, rollback | a release checklist skill run by hand before a deploy | deny `kubectl apply`, `terraform apply` and deploy commands, as `git-safety` denies push |
| Cloud and infrastructure | `rules/terraform.md` on `**/*.tf`: modules, state, tags, least privilege | `terraform plan` output reviewed by an auditor | deny `apply` and `destroy` |

Facts that belong to one repository (its stack, commands, services, data sources) go in that project's `CLAUDE.md` and `.claude/rules/`, not in the global files; a project's own agents go in `.claude/agents/`. Keep each rule checkable: a command or a file check that tells right from wrong, as in [How the rules are laid out](#how-the-rules-are-laid-out).

## Install

```text
/plugin marketplace add lykimq/claude-config
/plugin install verify@checked-work
/plugin install git-safety@checked-work
```

`verify` calls the agents in `auditors`, so installing `verify` installs `auditors` with it (`dependencies` in its `plugin.json`). Add the others the same way, after reading [Requirements](#requirements) for `delegate` and `config-audit`.

### Starter

The plugins cannot carry global rules or settings, so those come from a clone. Before you run `install.sh`, open `CLAUDE.md` and edit "Talking to me" and the git rules: they are written in the first person, about my account and my habits, and `install.sh` replaces your own `~/.claude/CLAUDE.md` with it.

```bash
git clone https://github.com/lykimq/claude-config ~/claude-config
cd ~/claude-config && ./install.sh
```

`install.sh` copies `CLAUDE.md`, `rules/` (code, the four language rules, docs) and `guides/agents.md` into `~/.claude`, replacing your `~/.claude/CLAUDE.md`. Before it replaces a file that differs, it saves the old one under `~/.claude/backups/claude-config-<time>/`. It never replaces an existing `settings.json`; it writes `settings.json.new` for you to merge. That file allows `git add` and `git commit`, denies history-changing git commands as a second layer behind the hook, and adds notification hooks. `CLAUDE.md` is written in the first person, so edit its "Talking to me" section first.

To change a plugin, make a private fork and add it as your marketplace for your own machines; an edit to an installed copy is lost at the next update. The [License](#license) lets you change it and share the changed copy; selling it needs my permission.

<details>
<summary>Upgrading from the copy-only install</summary>

Earlier versions of `install.sh` copied the agents, skills, hooks, scripts, the docs rules (`rules/docs-style.md`, `rules/results.md`) and the guides that are now in plugins into `~/.claude`, and wired the hooks in `settings.json`. Next to the plugins, those copies run twice and no longer get updates. `install.sh` prints the list of the ones it finds and removes nothing. Delete them by hand (a backup first is wise), and remove the four hook entries that point at `~/.claude/hooks/` from your `settings.json`. If you had the timer from `install.sh`, run `systemctl --user disable --now claude-config-audit.timer`, then, after installing `config-audit`, run `/config-audit:config-audit timer`.

</details>

## Skill ZIPs

A plain skill is a folder with a `SKILL.md`. It needs no plugin, hook or agent runtime. Run from the repository root, `scripts/build_zips.py` packs skills from `plugins/` into four ZIPs of such folders, `dist/<package>.zip`, where a package is one ZIP and the skills in it. A plugin agent has no place in a plain skill, so it becomes a text brief (the agent's prompt as a file) inside the skill that uses it. Git ignores `dist/`, so `plugins/` stays the only copy of each text.

Table 1 lists the packages (`PACKAGES` in the script). `verify-tools` is in two because both packages' skills point to it. `delegate` and `config-audit` are not packed: they rely on a hook, scripts and a timer.

**Table 1: Packages, the skills in each, and the number of agent briefs.**

| Package | Skills inside | Agents |
| :--- | :--- | :---: |
| `interview-me` | `interview-me` | 0 |
| `doc-style` | `doc-style` | 1 |
| `verify-before-handoff` | `verify-change`, `harden`, `shrink`, `speedup`, `verify-tools` | 7 |
| `repo-audit` | `audit`, `verify-tools` | 6 |

```bash
python3 scripts/build_zips.py [package ...]
```

With no argument it builds all four packages and prints each ZIP path with its file count. Each skill folder in a ZIP holds its `SKILL.md`, the files that skill ships with, and its agent briefs in `references/agents/`. A skill that points to another skill's file gets a copy of it in `references/<skill>/`. The ZIPs hold the files below; braces stand for several files:

```text
interview-me.zip
  interview-me/SKILL.md

doc-style.zip
  doc-style/SKILL.md
  doc-style/ai-writing-signs.md
  doc-style/results.md
  doc-style/references/agents/verifier.md

verify-before-handoff.zip
  harden/SKILL.md
  harden/references/agents/{invariant-finder,test-auditor}.md
  harden/references/audit/audit-report.md
  shrink/SKILL.md
  shrink/references/agents/code-auditor.md
  shrink/references/audit/audit-report.md
  speedup/SKILL.md
  speedup/references/agents/perf-auditor.md
  speedup/references/audit/audit-report.md
  verify-change/SKILL.md
  verify-change/references/agents/{commit-planner,doc-reviewer,invariant-finder,perf-auditor,verifier}.md
  verify-change/references/audit/audit-report.md
  verify-change/references/doc-style/{ai-writing-signs,doc-style,results}.md
  verify-tools/SKILL.md

repo-audit.zip
  audit/SKILL.md
  audit/audit-report.md
  audit/references/agents/{code,design,docs,perf,security,test}-auditor.md
  verify-tools/SKILL.md
```

In a ZIP a skill has no plugin prefix, so `/verify:verify-change` is `/verify-change`. An agent is a brief: to use one, ask Claude to start a subagent with the brief's text plus the task. Each brief starts with the tools its agent may use, and the skill's `SKILL.md` says a subagent never edits files unless its brief allows it. Nothing in a ZIP runs by itself: you type a skill's command, or Claude loads the skill when your request matches its description.

### interview-me

Questions you about a rough idea before anything is built. You leave with a decision you can state in a few lines. No file is written unless you ask for a short summary at the end.

1. Type `/interview-me` and describe the idea.
2. Claude reads the project notes that bear on it (`CLAUDE.md`, design notes, `docs/`), lists what it does not know, and asks every question that waits on nothing as one numbered list. After each question it gives the answer it would pick, so you can reply "yes" or correct it.
3. Your answers unlock the next round. It ends when no unknown is left and says how many rounds it took.

It builds, plans and runs nothing during the interview. For a question that words cannot answer (layout, feel) it suggests a throwaway prototype.

### doc-style

One format and voice for Markdown docs: page layout, headings, tables, captions, Mermaid diagrams, plain developer tone. Claude loads it before it writes, rewrites or reviews a README, a guide or a results report.

1. Ask for a doc, or for a review of one, or name the skill. It loads when the request matches its description. It sets the layout, the voice (plain words first, why as well as what, no filler) and the rules for figures and tables.
2. For a doc with numbers, `results.md` adds the rules for results and for quoting papers: a number keeps its conditions, and a paper is quoted only with numbers it states.
3. `ai-writing-signs.md` is the checklist for reading a draft back: a generic sentence is replaced by the specific fact, or cut.
4. For a doc that states numbers, ask Claude to run the `verifier` brief last, on the final text. It traces each number and claim to the file, command or paper behind it and marks each finding wrong, unsupported, inconsistent, overstated or unclear.

### verify-before-handoff

The checks a code change gets before you accept it. Claude says "done" only with the commands and their output.

1. At the end of a task that changed code, type `/verify-change` (or ask Claude to run it). It sorts the diff by what it touches: core logic, a hot loop, a boundary (user input, files, network, secrets), something a user sees, or docs.
2. It runs the project checks, `/simplify`, the tests (a new test must fail without the change), and `/code-review` on the final diff. As the diff needs, it adds a check by brief: `invariant-finder` for core logic, `perf-auditor` for a hot loop, `/security-review` for a boundary, a run on the real surface for something visible, `doc-reviewer` and `verifier` for docs.
3. It ends with a table: one row per step with the command or agent and the result, and the reason for every skipped step. The last line, `verify-change: done`, is written only when no step failed or was skipped without a reason.
4. When a diff holds several tasks, ask for the `commit-planner` brief. It proposes the commits and their messages and never commits.

You start three more by hand:

- `/harden`: turns past bug fixes into property tests, checks the invariants the code relies on, and closes gaps that mutation testing finds, while keeping the suite small.
- `/speedup`: makes a function or command faster only if a differential check shows the same output as the old code and a benchmark shows the gain.
- `/shrink`: deletes dead code, unused dependencies and one-caller abstractions, one checked step and one commit at a time.

`verify-tools` is the table of profilers, benchmarks, property testers, provers, mutation testers and coverage tools for Python, Rust, OCaml and Kotlin that these skills share. `/simplify`, `/code-review` and `/security-review` are commands of Claude Code, not part of this package; without them, do the same review by hand.

### repo-audit

A whole-repository audit, for example before a repository goes public.

1. Type `/audit` with the areas (`security`, `design`, `code`, `tests`, `docs`, `perf`, or `all`) and an optional path.
2. Claude says which auditors will run. A full audit runs six at once, so it costs a lot of tokens; one area runs one.
3. Each auditor is read-only. When all have reported, Claude merges duplicates, opens the file for every critical and high finding to confirm it, and drops the ones it cannot confirm.
4. The report goes to `.claude/audits/<date>-<areas>.md`: counts by severity and area, each finding with file, line, evidence and a suggested fix, the dropped findings with reasons, and what was not checked.
5. Claude gives the top findings and asks which to fix. The audit changes no code.

`verify-tools` comes along for the tool names the performance and test auditors use.

## Requirements

- Claude Code, `git` and `python3`.
- `verify` lists `auditors` in `dependencies`. Claude Code 2.1.337 installs `auditors` with it; I did not test older versions, so on one, install `auditors` yourself first.
- `jq` and `notify-send` for the notification hooks in the starter `settings.json` (Linux). On another OS, change or remove them.
- `delegate`: your own signed-in `agy`, `codex` or `vibe`, on the `PATH` of non-interactive shells; their use is billed to those accounts. A run sends HEAD, your uncommitted changes and every untracked file that git does not ignore to Google, OpenAI or Mistral, so a secrets file missing from `.gitignore` is sent too, and `codex` and `agy` may read other files your account can read. A hook asks before each run unless `~/.claude/delegation-consent` exists; it does not catch a command that builds the script's name from parts. `plugins/delegate/skills/delegate/delegate.sh` ships example model names; replace each with a model your account offers, in a private fork.
- `config-audit` timer: Linux with systemd. It runs one unattended Opus session a week that edits `~/.claude` and the projects you list, and reads their prompts since the previous run (at least 7 days), so list only projects whose config you wrote. It needs `permissions.defaultMode` set to `auto` or an allow rule to write its report; read [its README](plugins/config-audit/README.md) first.

## License

MIT with the Commons Clause. Anyone can install, use, change and share it free of charge, including at work. Without my written permission you may not sell it: provide a product or service to others for a fee (hosting, consulting and support included) whose value comes entirely or substantially from this software. It is source-available, not open source. It is provided as is, with no warranty. The terms are in [LICENSE](LICENSE).
