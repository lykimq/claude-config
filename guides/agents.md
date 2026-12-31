# Agents

The main session writes code and small doc edits; longer docs are drafted by Gemini and corrected by ChatGPT before Claude's last check ("Writing a doc" in the skill `/delegate:delegate`). Agents research, check and review, and report back without editing; the exceptions are `docs:doc-writer`, which edits docs only, and `qa:explorer`, which writes only the project's `.claude/qa/` (a hook enforces it). They receive the CLAUDE.md files and the rules files but not my memory. Agent and skill names carry the plugin they come from (`docs:verifier`, `/verify:verify-change`).

- `docs:doc-writer` (Opus, medium): writes a technical or results doc only when `agy` cannot draft it (failed twice, no consent, or data that must not leave the machine). Opus because wrong or dropped conditions on numbers were the most common doc mistakes in past results docs. The main session then runs `docs:doc-reviewer` on its output and fixes what it finds, and last runs `docs:verifier` if the doc states results or numbers, scoped to the changed sections, so it checks the final text.
- `research:researcher` (Opus, medium): before designing an experiment, comparing with the literature, or checking a citation.
- `docs:verifier` (Opus, high): last step on any doc with results, after `docs:doc-reviewer`, before hand-off.
- `qa:explorer` (Sonnet, medium): through `/qa:explore` when a feature is finished or a visible change touches one; tests it as a user would and records bugs in `.claude/qa/`.
- `docs:doc-reviewer` (Sonnet, medium): before docs are handed over, for a change of up to about 20 lines, Claude's own config or a doc just written through "Writing a doc"; writing rules, translation parity, cold-read questions. A larger review goes through Gemini, ChatGPT and Claude ("Reviewing a doc" in the skill `/delegate:delegate`), and this agent stands in for a tool that fails twice or may not be run.
- `research:statistician` (Opus, high): before a long run, and when a conclusion rests on a fit, threshold or comparison.
- `verify:commit-planner` (Sonnet, medium): last step when the diff holds more than one task, after `/verify:verify-change`. It reads the uncommitted changes and returns 3 to 8 commit groups, each with its files and a one-line message, plus paste-ready `git add` / `git commit` lines. It never stages or commits; the main session commits under the Git rules in `CLAUDE.md`. Include its list in the hand-off next to the changed files.
- `research:codebase-guide` (Sonnet, medium): when starting on an unfamiliar repository.
- `/verify:verify-change`: after every code change, before the commit. It runs `/simplify` and `/code-review`, adds an outside review (`codex standard`) only for complex or design-level diffs (rules in the skill `/delegate:delegate`), and picks `auditors:invariant-finder`, `auditors:perf-auditor`, `/security-review`, a real run and `docs:doc-reviewer` by what the diff touches.
- `/verify:debug [symptom | hunt [path or area]]`: when something fails and the cause is not known, or to look for bugs in existing code. The main session runs it: evidence, a reproduction in a scratch copy, one hypothesis at a time. A hunt reports and changes no code; `/code-review` covers the current diff, `/qa:explore` one feature through its screens.
- `/auditors:audit [areas] [path]`: a whole-repository audit with `auditors:security-auditor` (Opus, high), `auditors:design-auditor` (Opus, high), `auditors:code-auditor`, `auditors:test-auditor` and `auditors:docs-auditor` (Sonnet, high). They run in parallel, the main session verifies critical and high findings, and the report goes to `.claude/audits/`. `/security-review` covers only the current diff. `auditors:perf-auditor` (Sonnet, high) is area `perf`.
- `auditors:invariant-finder` (Opus, high): lists implicit invariants with a property or proof target for each; first step of `/verify:harden invariants`.
- `/verify:speedup`, `/verify:shrink`, `/verify:harden`: the user starts these; the main session edits, one checked and committed step at a time. Tools per language are in the skill `/auditors:verify-tools`.

Outside AI tools (Antigravity `agy`, Codex CLI, Mistral `vibe`) draft, correct and review docs, take long, repetitive, checkable tasks in a scratch worktree (edit) and give second opinions on plans, diffs, bugs and security (review); when, which tier and how is in the skill `/delegate:delegate`.

## Briefing and reviewing

- A brief names the files, the symptom or question, and the condition for done. An agent knows only what the brief says.
- A reviewer told to find problems always finds something. Tell it to review against the spec or plan, report only gaps that affect correctness, skip style, and say which files or parts it read and which it did not.
- Give a reviewer the code, not your conclusion: an agent handed a hypothesis tends to return it confirmed.

## Parallel work

- Fan out only when there are 3 or more independent pieces that touch different files or only read. Fewer: one agent, or do it in the main session.
- Several agents that edit at once: each file has exactly one owner, and each prompt names the files it owns and the files it must not touch. Overlapping edits are the usual failure.
- At most 4 agents at a time; each is a full model instance, so cost grows with the count. `/auditors:audit` is the only fan-out that runs without being asked.
- If an approach fails twice, stop and re-plan instead of retrying.
- Spawned agents never get a bypass permission mode.

## Cost and context

Every token an agent, skill or command returns stays in the main context until compaction, so spend them on conclusions.

- Do it yourself when the target is known: a lookup, one file, a diff under about 50 changed lines. An agent costs a full model instance plus the brief.
- Ask an agent for its result in a fixed shape and size: "at most 5 findings, each with file:line and one line of evidence", "under 300 words". Run it in the background when the main session has other work.
- Pick the cheapest model that can do the job: the agent frontmatter sets it; Sonnet for code checks, lookups, commit planning and the cold read of docs; Opus for design, security, research, statistics, invariants and proofs, doc writing and the final check of numbers (`docs:verifier`). `/code-review` runs at `medium`, at `high` when core logic or an input boundary changed (`/verify:verify-change` step 4), never at `max` or `ultra` unasked.
- Test, build and lint output: run quiet (`pytest -q --tb=short`, `./gradlew -q`, `cargo test -q`), run the narrowest test first, and send long output to a file in the scratchpad, then read its tail or grep it for `FAIL|error`. In reports give the command and its summary line (for example `82 passed in 0.56s`) or the failing lines, and name the log file for the rest.
- Read a file once, only the range needed; don't re-read after an Edit. Search with grep before opening files.
- State that must survive compaction or a new session goes into a file, not the chat: the plan file's Status line (done items with hashes, decisions, the next step), the project CLAUDE.md for project rules, memory for project facts. A long session that moves to unrelated work ends with the hand-off block from `CLAUDE.md` and a new session.

Agents receive the CLAUDE.md files and the rules files but not my memory, so a doc-writing preference that must reach them goes into a rules file, not only into memory.

A project adds its own agents in `.claude/agents/` and its own path-scoped rules in `.claude/rules/`. Everything under `.claude/`, `CLAUDE.md` and `CLAUDE.local.md` stays local: list them in `.gitignore`.
