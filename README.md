# claude-config

claude-config is the setup I use to write code with Claude Code: eleven plugins and a starter config for `~/.claude`. Claude writes the code; agents that cannot edit, other AI tools and hooks check it, so a change reaches me tested and reviewed, with the commands that ran. This README lists what the repository holds, how to install it, how to change it, and how to reuse it in other agents such as Cursor or Codex CLI. Why each piece exists, and how far I trust the result, is in the blog post [How I make Claude Code check its own work, and when I make it stop](https://lykimq.github.io/blog/claude-config/).

It suits work on a real repository where a wrong change costs more than a slower session: libraries, apps, data pipelines, research code and its reports. For a throwaway script the checks cost more than they save.

## What is inside

A plugin is a package that Claude Code installs. It can hold three kinds of piece:

- Skill: a written procedure Claude follows, started by a command such as `/verify:verify-change` or loaded when a request matches its description.
- Agent: a helper Claude starts for one job, with its own model and tools.
- Hook: a script Claude Code runs on its own before a command, after an edit or when Claude stops. A hook can refuse, where a rule in `CLAUDE.md` can only ask.

```text
.claude-plugin/marketplace.json   the marketplace checked-work, which lists the eleven plugins
plugins/<name>/                   one plugin: plugin.json, skills/, agents/, hooks/
CLAUDE.md, rules/, guides/        the starter: global rules for ~/.claude
settings.json                     the starter: git permissions and notification hooks
install.sh                        copies the starter into ~/.claude
scripts/build_zips.py             packs some skills as ZIPs for agents without plugins
tests/                            tests of the hooks, the ZIPs and the licence files
```

### The eleven plugins

Table 1 lists them. Each is small and installs on its own, except that `verify` brings `auditors` with it.

**Table 1: The plugins, with the skills and agents each one adds and the hooks it runs.**

| Plugin | Skills and agents | Hooks |
| :--- | :--- | :--- |
| `verify` | `/verify:verify-change` (the checks every code change gets before hand-off), `/verify:debug` (finds the cause of a bug, or hunts for unknown ones, and counts only what a run has shown), `/verify:harden` (property tests, invariant checks, mutation testing), `/verify:speedup` (faster code, same output, gain measured by a benchmark), `/verify:shrink` (dead code and unused dependencies); agent `commit-planner` (splits a diff that holds several tasks into commits, never commits) | When Claude stops: sends it back once if code was edited and no `verify-change` finished after it |
| `auditors` | `/auditors:audit` (a whole-repository audit, six auditors in parallel), `/auditors:verify-tools` (the tools per language for checks, profiling, benchmarks, property tests, mutation testing, fuzzing and coverage); agents `security-auditor`, `design-auditor`, `code-auditor`, `test-auditor`, `docs-auditor`, `perf-auditor` and `invariant-finder` | none |
| `git-safety` | none | Before a shell command: denies git and gh calls that delete work, rewrite or publish history, or change who commits, and asks about unknown ones; denies shell writes from the read-only agents; asks before an in-place edit (`sed -i`, `perl -i`, awk, inline python) that git could not undo; denies `gradlew` where the Makefile has a `gradle` target ([README](plugins/git-safety/README.md)) |
| `delegate` | `/delegate:delegate` (hands doc drafts, doc reviews, checkable edits and second opinions to `agy` (Antigravity), `codex` (Codex CLI) or `vibe` (Mistral Vibe) in a scratch copy of the repository) | Before a shell command: asks before each such run, unless `~/.claude/delegation-consent` exists |
| `docs` | skill `doc-style` (one format and voice for Markdown docs, rules for results docs, a checklist of signs of AI-written prose); agents `doc-writer` (edits docs only), `doc-reviewer` (reads a doc cold) and `verifier` (traces every number and claim to its source) | none |
| `research` | agents `researcher` (quotes the sentence and page behind each point), `statistician` (reviews the design and the conclusions of an experiment) and `codebase-guide` (explains an unfamiliar repository) | After an edit: flags paper citations in the comments of Python, TypeScript, Rust, OCaml and shell files |
| `comment-limit` | none | After an edit: blocks comment blocks and docstrings over two lines in Python, Kotlin, Rust, OCaml, TypeScript, JavaScript, Astro, shell (`.sh`) and C, except a header comment that starts on line 1 |
| `interview-me` | `/interview-me:interview-me` (questions you about a rough idea until you can commit to it) | none |
| `config-audit` | `/config-audit:config-audit` (checks `CLAUDE.md` files, rules, guides, agents, skills, memory and settings for size, duplicates, contradictions and broken references) ([README](plugins/config-audit/README.md)) | none; an optional weekly systemd timer runs the audit unattended |
| `android-ui` | `/android-ui:android-ui` (one script that taps by text, types, swipes, lists the screen, takes screenshots and reads the crash log through `adb`) | none |
| `qa` | `/qa:explore` and its agent `explorer` (test a finished feature as a human tester would, and record bugs and bug classes in the project's `.claude/qa/`) ([README](plugins/qa/README.md)) | Before an edit: denies the explorer's writes outside `.claude/qa/` |

The review and audit agents have no Edit or Write tool: they report, and the main session fixes. The two exceptions are `doc-writer`, which edits docs only, and `explorer`, which writes only under `.claude/qa/`. Each agent's file fixes its model: Sonnet for lookups, code checks, commit planning, exploratory testing and the cold read of docs, Opus for design, security, research, invariants, doc writing and the final check of numbers.

### The starter

Plugins cannot carry global rules or settings, so those are plain files that `install.sh` copies into `~/.claude` (Table 2).

**Table 2: The starter files, when Claude reads each, and what each holds.**

| File | Read | Holds |
| :--- | :--- | :--- |
| `CLAUDE.md` | every session | the working rules for every project, under 50 lines: how to report, when to plan, git limits, editing, core code rules, which agent or skill to use when |
| `rules/code.md` | when a code file opens | reuse before writing, the size of a change, structure, refactoring, bug fixes, errors, comments, tests |
| `rules/python.md`, `rust.md`, `ocaml.md`, `kotlin.md` | when a file of that language opens | the toolchain, the check commands, the layout and the idioms of the language |
| `rules/docs.md` | when a Markdown file opens | a pointer to the skill `docs:doc-style`, and to the steps of `/delegate:delegate` for writing or reviewing a longer doc |
| `guides/agents.md` | on demand, before delegating | which agent to use when, how to brief one, limits on parallel work and cost |
| `guides/stopping.md` | on demand, before the first review of a task | when a step is done, which findings block it, and the limit of 2 review rounds for code and 1 for docs |
| `settings.json` | every session | allows `git add` and `git commit`, denies history-changing git commands as a second layer behind `git-safety`, and adds desktop notifications |

`CLAUDE.md` stays in the context for the whole session, so it is kept short and the detail loads only when a matching file opens or a guide is called for. The global rules name no formatter or test runner: each project adds its own `CLAUDE.md` with its facts and check commands, and its own `.claude/rules/` and `.claude/agents/`. Where the two differ, the project wins.

### Three models for docs

With the starter and `delegate`, a new doc, a review of a whole doc, or a change of more than about 20 lines goes through three models (Claude's own config does not). For writing, Gemini (through `agy`) drafts, ChatGPT (through `codex`) corrects, and Claude checks the logic and facts last. For a review, Gemini lists findings, ChatGPT confirms or rejects each one, and Claude decides.

This is my personal choice, not something the other plugins need: I want a second and a third reader on my docs, and I have accounts for these tools. To use Claude alone, cut the three-model wording from `CLAUDE.md`, `rules/docs.md` and `guides/`, keep the other rules on those lines, and let the agents `doc-writer` and `doc-reviewer` do the work. To use other tools, change the names there and in the `delegate` skill; the models are set in its `delegate.sh`. [Changing it](#changing-it) says how to change a plugin file.

## Install

### Requirements

- Claude Code, `git`, and Python 3.10 or later as `python3` on the `PATH` (the hooks are Python scripts).
- Starter `settings.json`: `jq` and `notify-send` for its notification hooks (Linux). On another OS, change or remove them.
- `delegate`: your own signed-in `agy`, `codex` or `vibe` on the `PATH` of non-interactive shells; their use is billed to those accounts. A run sends HEAD, your uncommitted changes and every untracked file that git does not ignore to Google, OpenAI or Mistral, so a secrets file missing from `.gitignore` is sent too, and `codex` and `agy` may read other files your account can read. `plugins/delegate/skills/delegate/delegate.sh` ships example model names; replace each with a model your account offers, in a private fork.
- `config-audit` timer: Linux with systemd. It runs one unattended Opus session a week that edits `~/.claude` and the projects you list, so read [its README](plugins/config-audit/README.md) first.
- `android-ui`, and the UI walk of `qa`: Android SDK platform-tools (`adb`) in `$ANDROID_HOME/platform-tools`, `~/Android/Sdk/platform-tools` or on the `PATH`, and a running emulator or attached device.

### Plugins

In a Claude Code session, add this repository as a marketplace (a catalogue of plugins; this one is named `checked-work`), install the plugins you want from Table 1, and reload:

```text
/plugin marketplace add lykimq/claude-config
/plugin install verify@checked-work
/plugin install git-safety@checked-work
/reload-plugins
```

`verify` and `git-safety` are the two to start with. `verify` depends on `auditors`, and Claude Code installs a dependency from the same marketplace with it (seen on Claude Code 2.1.337).

The same from a shell. `--scope` says who gets the plugin: `user` (the default) is you in every project, `project` is everyone who works in the repository (written to its `.claude/settings.json`), `local` is you in this repository only:

```bash
claude plugin marketplace add lykimq/claude-config
claude plugin install verify@checked-work --scope user
```

`/plugin` with no argument opens a panel whose Installed tab lists what you have. These are the commands of the official guide [Install and manage plugins](https://code.claude.com/docs/en/plugins/install), which also covers the other marketplace sources.

### Starter

The starter `CLAUDE.md` is written in the first person, about my account and my habits, and `install.sh` replaces your `~/.claude/CLAUDE.md` with it. So edit it before you install:

1. Clone the repository: `git clone https://github.com/lykimq/claude-config ~/claude-config`.
2. Open `~/claude-config/CLAUDE.md` and rewrite "Talking to me" and "Git" to fit you.
3. Run `cd ~/claude-config && ./install.sh`.

`install.sh` copies `CLAUDE.md`, `rules/` and `guides/` into `~/.claude`. A file it replaces that differs is saved first under `~/.claude/backups/claude-config-<time>/`. It never replaces an existing `settings.json`: it writes `settings.json.new` next to it for you to merge by hand. At the end it names the commands from the requirements that it did not find on the `PATH`.

<details>
<summary>Upgrading from the copy-only install</summary>

Earlier versions of `install.sh` copied agents, skills, hooks and scripts into `~/.claude` and wired the hooks in `settings.json`. Next to the plugins, those copies run twice and get no updates. `install.sh` lists the ones it finds and removes nothing: delete them by hand (a backup first is wise), and remove the four hook entries that point at `~/.claude/hooks/` from your `settings.json`. If you had the timer from `install.sh`, run `systemctl --user disable --now claude-config-audit.timer`, then, after installing `config-audit`, run `/config-audit:config-audit timer`.

</details>

### Update and remove

- Update the plugins: a marketplace you add yourself does not update on its own by default. Run `/plugin marketplace update checked-work`, then `claude plugin update verify@checked-work` for each plugin, or turn auto-update on for `checked-work` in the Marketplaces tab of `/plugin`.
- Update the starter: keep your edits to `CLAUDE.md` as commits in the clone, run `git pull`, then `./install.sh` again.
- Remove a plugin: `claude plugin uninstall verify@checked-work`. Removing `config-audit` does not stop its timer; [its README](plugins/config-audit/README.md) says how.
- Remove the starter: delete the copied files from `~/.claude`, or put back the ones saved under `~/.claude/backups/`.

## How a task runs

With the starter and the plugins installed, a task goes through five steps. Each links to the part of the blog post that gives the reason.

1. Model and plan: Claude first says how hard the task is and which model suits it. A large task (more than about 3 files or 100 changed lines, shared code or a public interface) goes to Plan mode, where Claude edits nothing until you approve the plan; `/delegate:delegate` can send the draft to Codex CLI and Antigravity for a second reading ([A plan before any code](https://lykimq.github.io/blog/claude-config/#a-plan-before-any-code)).
2. Edits under hooks: Claude edits in small steps, each with the command that proves it, while the hooks of `git-safety`, `comment-limit` and `research` check its commands and edits ([Rules are text, hooks are scripts](https://lykimq.github.io/blog/claude-config/#rules-are-text-hooks-are-scripts)).
3. One check: `/verify:verify-change` runs the project checks, `/simplify`, the tests (a new test must fail without the change), `/code-review` on the final diff, and perf, security, a real run or docs checks as the diff needs. `/simplify` and `/code-review` are built into Claude Code. The run ends with a table of commands and results and the line `verify-change: done` ([One check before every hand-off](https://lykimq.github.io/blog/claude-config/#one-check-before-every-hand-off)).
4. A review limit: the blocking findings are fixed together and the fix is reviewed once, so code gets at most 2 review rounds and docs 1; the other findings are listed for you ([Why I stopped reviewing forever](https://lykimq.github.io/blog/claude-config/#why-i-stopped-reviewing-forever)).
5. Commit and report: Claude commits only the task's files, updates the plan file, and reports the hash, what changed and what stayed, the commands with their output, and what it did not verify. It ends with a prompt for the next step that you can paste into another session.

Table 3 lists the skills to start yourself. Apart from `/verify:debug` and `/qa:explore`, Claude does not load them on its own.

**Table 3: Skills you start yourself.**

| Command | When to use it |
| :--- | :--- |
| `/interview-me:interview-me` | an idea is still loose, before any plan |
| `/verify:debug [symptom]`, `/verify:debug hunt [path]` | something fails and the cause is not known, or you want existing code searched for bugs |
| `/qa:explore <feature>` | a feature is finished: an agent tests it as a user would |
| `/auditors:audit [areas] [path]` | before a release or a public push; a full audit costs many tokens |
| `/verify:harden` | a module matters: property tests and mutation testing show whether its tests can fail |
| `/verify:speedup`, `/verify:shrink` | code is slow, or larger than it needs to be |
| `/config-audit:config-audit` | after a large change to your Claude config |

## Changing it

Put a change where it loads at the right time:

- A fact about one repository (its stack, check commands, data rules): that project's `CLAUDE.md`, with its own rules in `.claude/rules/` and its own agents in `.claude/agents/`.
- A global rule: `CLAUDE.md`, `rules/` or `guides/` in your clone, then `./install.sh` again. Write it so that a command or a file check can verify it, and move detail out to a rule or a guide before `CLAUDE.md` passes 50 lines; `/config-audit:config-audit` checks sizes, duplicates and contradictions.
- A rule with no exceptions: a hook, or a deny rule in `settings.json`, because Claude can decide that a written rule does not apply.
- A plugin file (a skill, an agent, a hook): a fork of this repository added as your marketplace, with `version` raised in the plugin's `plugin.json`, since an installed copy updates only when that version changes.

### Add a language

Rules exist for Python, Rust, OCaml and Kotlin. For another language, for example Go:

1. Write `rules/go.md` after `rules/python.md`: a `paths:` header (`"**/*.go"`, `"**/go.mod"`), then the format, lint, type and test commands, the project layout and the idioms you want.
2. Add `"**/*.go"` to the `paths:` of `rules/code.md`, so the general code rules load too.
3. Check the tools table in `plugins/auditors/skills/verify-tools/SKILL.md`. It covers Python, Rust, OCaml, Kotlin, TypeScript/JavaScript, Go and Java; a language outside it needs a column, so that `harden`, `speedup`, `shrink` and the auditors name real tools.
4. For the hooks, add the file suffix to `SYNTAXES` in `plugins/comment-limit/hooks/check_comment_length.py`, with a `Syntax` that gives its string literals and comment markers, and to `CODE_SUFFIXES` in `plugins/research/hooks/check_paper_citations.py`. The Stop reminder has its own `CODE_SUFFIXES` in `plugins/verify/hooks/remind_verify_change.py`, which holds `.go` already.

Other areas (CI, deploy, infrastructure, UI) follow the same split: a rule file scoped by `paths:` for guidance, an agent or a skill for a check on demand, and a hook for what must always hold.

### Run the plugins from a local folder

If you change the plugins as you use them, as I do on one machine, run them from a local folder and keep this repository as the shared copy:

1. Copy `.claude-plugin/` and `plugins/` from the clone into `~/.claude/marketplace/`.
2. In `~/.claude/settings.json`, set `extraKnownMarketplaces.checked-work.source` to `{"source": "directory", "path": "<home>/.claude/marketplace"}`, then reload Claude Code.
3. Change the plugins there. To share a change, run from the repository root `rsync -a --exclude __pycache__ ~/.claude/marketplace/plugins/ plugins/`, and copy `.claude-plugin/marketplace.json` too when a plugin was added or removed. Without `--delete`, a file removed from the live copy stays in the repository until you delete it by hand.
4. Run the [tests](#tests), read `git diff`, keep only what is general, and commit.

Do not run `install.sh` on such a machine: it replaces the personal `~/.claude/CLAUDE.md`.

## Using it with other agents

The plugins, the hooks and `settings.json` are Claude Code formats, but the rules, skills and agent prompts are plain Markdown, so most of the content carries over (Table 4). The paths come from each tool's docs as read in December 2026, so check them against the docs of the version you run. Cursor's docs name the product Grok Build and keep the `.cursor/` folders.

**Table 4: What carries over to another agent, and where it goes.**

| Piece | Carries over | Where it goes |
| :--- | :--- | :--- |
| `CLAUDE.md` | yes, as text | the agent's instruction file: `AGENTS.md` in the project (Cursor, Codex CLI, GitHub Copilot), `~/.codex/AGENTS.md` for every project in Codex CLI, `GEMINI.md` in the project or `~/.gemini/GEMINI.md` in Gemini CLI. Drop the lines about `/model`, hooks and the timer, and write skill commands without the plugin prefix |
| `rules/*.md` | yes, with another header | Cursor: `.cursor/rules/<name>.mdc`, with `globs:` in place of `paths:`. Copilot: `.github/instructions/<name>.instructions.md`, with `applyTo:`. The docs of Codex CLI and Gemini CLI describe no rules scoped by file type, so add the text to the instruction file |
| Skills | yes, as ZIPs | unpack a [skill ZIP](#skill-zips) into `~/.agents/skills/` (all your projects) or `<project>/.agents/skills/`; Cursor, Codex CLI, Gemini CLI and Copilot read both |
| Agents | as briefs | a ZIP carries the agents its skills call as text files, and says how to run one with or without subagents |
| Hooks | no | the scripts read Claude Code's hook input and answer in its format. Other agents have hooks with other event names and answers, so a script needs a port and a test there. Until then the git limits are only text: protect the branch on the server |
| `settings.json` | no | the agent's own permission settings |

To keep one instruction file for every tool, put the rules in `AGENTS.md` and give Claude Code a `CLAUDE.md` next to it that holds the line `@AGENTS.md`. Claude Code reads `AGENTS.md` by itself only when it finds no `CLAUDE.md` ([How Claude remembers your project](https://code.claude.com/docs/en/memory)).

### Skill ZIPs

`scripts/build_zips.py` packs the skills that need no hook or timer into ZIPs of plain skills: a folder with a `SKILL.md` whose header holds only the fields of the [Agent Skills format](https://agentskills.io/specification). With no argument it builds the five packages of Table 5 into `dist/`, which git ignores:

```bash
python3 scripts/build_zips.py
unzip dist/verify-before-handoff.zip -d ~/.agents/skills/
```

**Table 5: The ZIP packages, the skills in each, and the number of different agent briefs.**

| Package | Skills inside | Briefs |
| :--- | :--- | :---: |
| `interview-me` | `interview-me` | 0 |
| `android-ui` | `android-ui`, with its script `ui.py` | 0 |
| `doc-style` | `doc-style` | 1 |
| `verify-before-handoff` | `verify-change`, `harden`, `shrink`, `speedup`, `verify-tools` | 8 |
| `repo-audit` | `audit`, `verify-tools` | 6 |

A packed skill differs from the plugin one in three ways:

- Commands: they have no plugin prefix (`/verify-change`, not `/verify:verify-change`). No hook comes with them, so nothing reminds the agent to run a check: you type the command, or ask for the work that the skill's description names.
- Agents: each becomes a brief, a text file in `references/agents/` of the skill that uses it. The agent starts a subagent with the brief's text plus the task, or follows the brief itself where it cannot start one.
- Claude Code terms: each is followed by what to use elsewhere, such as `AGENTS.md` for `CLAUDE.md`, a plan you approve before editing for Plan mode, and a temporary folder outside the repository for the scratchpad. Where `/simplify`, `/code-review` and `/security-review` do not exist, `verify-change` runs the `code-auditor` brief, its own `correctness-review.md` and the `security-auditor` brief.

`delegate` and `config-audit` are not packed, since they rely on a hook, scripts and a timer; `qa` is not packed either.

## Tests

From the repository root, with pytest installed:

```bash
python3 -I -B -m pytest -p no:cacheprovider tests/
```

The tests run sample commands and edits through the hooks (`git-safety`, the read-only agents, tool routing, the `delegate` consent, the `qa` write scope, the comment limit) and check the `android-ui` script, the ZIP build, and that each plugin's `LICENSE` matches the root one.

## License

MIT with the Commons Clause. Anyone can install, use, change and share it free of charge, including at work. Without my written permission you may not sell it: provide a product or service to others for a fee (hosting, consulting and support included) whose value comes entirely or substantially from this software. It is source-available, not open source. It is provided as is, with no warranty. The terms are in [LICENSE](LICENSE).
