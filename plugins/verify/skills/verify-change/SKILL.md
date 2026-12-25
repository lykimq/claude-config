---
name: verify-change
description: Runs the checks every code change gets before hand-off - project checks, simplification, tests that fail without the change, a correctness review of the final diff, and, by what the change touches, invariants, performance, security, a real run and docs checks. Use at the end of every task that changed code, before committing. Not for a whole-repository audit (use the audit skill).
argument-hint: "[base ref, default HEAD]"
---

# Verify a change

Scope: the uncommitted diff against the base ref (default HEAD), plus new files that git does not ignore. Tools per language: the skill `/auditors:verify-tools`. Each step that edits code is followed by the project checks again.<!-- plugin-only --> Agents named `auditors:...` and `docs:...` come from the auditors and docs plugins; when one is not installed, the report says which step ran without it.<!-- /plugin-only -->

## 0. Classify the diff

Read `git diff --stat`, the diff, and the new files that `git ls-files --others --exclude-standard` lists. Note which apply:
- core: parsers, builders, algorithms, data model, schema, or a rule from the project's instruction file (CLAUDE.md, AGENTS.md or similar);
- hot: a loop over large inputs, queries, startup, the UI thread;
- boundary: user input, files, network, permissions, secrets, an LLM call;
- visible: something a user sees or does;
- docs: a .md file or a docstring of a public API changed.

## 1. Project checks

Formatter, linter, type checker and tests, as the project's instruction file names them. When it names none, take them from the Makefile, `package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, `build.gradle` or `pom.xml` and the CI workflow, and else from the "Format, lint, types, tests" row of `/auditors:verify-tools`. Report four rows (format, lint, types, tests), each with the command and its exit code, or "none found" with the files searched; a command that covers two jobs (`go vet`, `dune build`) fills both rows. Paste each command and its result. Fix failures before going on.

## 2. Readability

Run `/simplify` on the diff; where the agent has no such command, run `auditors:code-auditor` on the changed files only, asking for duplication, dead code, comments, function size and file layout. When the diff is under about 50 changed lines and core does not apply, skip `/simplify` and `code-auditor` and check it yourself for reuse, simplification, efficiency and altitude (fix at the right depth, not a special case). Then read each changed file top to bottom as a new reader: for each place in the changed lines where you stop to work out what the code does, rename, extract or split (by the project's own rules when it has them, such as CLAUDE.md or AGENTS.md, otherwise `code-rules.md` in this folder when it is there<!-- plugin-only -->; the plugin has no such file: its rules are `~/.claude/rules/code.md` when the starter is installed, and without it use the checks named in this step<!-- /plugin-only -->); list stops in untouched code for later, and ask before renaming a public or stored name (API, entity, schema). Rerun step 1 if you edited code.

## 3. Tests

- Each behaviour the change adds or fixes has one test, shown failing without the change (paste the failure) and passing with it.
- core: when the behaviour is a general rule (round-trip, order, range, conservation), the test is a property test. If the change touches logic whose invariants no test states, run `auditors:invariant-finder` on the changed files only and add tests for the ones the change relies on.
- No new test for code paths that share one behaviour; delete tests the change makes stale.

## 4. Correctness

Run `/code-review` on the final diff and the new files from step 0 (name them in the request): level `high` when core or boundary applies, `medium` otherwise.<!-- plugin-only --> When the project has `.claude/qa/classes.md` (bug classes it has had, kept by the qa plugin), add its lines to the request as patterns to check the diff against.<!-- /plugin-only --> Where the agent has no such command, review the diff with `correctness-review.md` in this folder.<!-- plugin-only --> When core applies and the logic is complex or a design choice (see "When to ask for a review" in `/delegate:delegate`), also get an outside review in review mode, with the tool and tier of its "Code, core logic" row. Give it the diff and the question "correctness gaps only, at most 5, each with file:line and the triggering input", not Claude's findings. An outside finding is a lead: reproduce it in the real tree before fixing it. A missing delegate plugin, a tool that is not installed, a user who declines the hook's prompt, or a tool failure is named in the report row as skipped; never create `~/.claude/delegation-consent`.<!-- /plugin-only -->

Sort each finding. It is blocking, and fixed now, only when it makes a project check fail, breaks the behaviour the change adds or fixes (wrong result, crash, data loss) on an input you can name, or is a security hole or data leak in the changed lines. Every other finding is listed in the report and not fixed: nits, style, `pre_existing` bugs, bugs in code the diff does not touch, and possible problems with no concrete failing input. This sorting applies to the reviews of step 5 too, except docs, where the reviewer's own levels apply.

- No blocking finding: step 4 is done after this one review. Do not review again.
- Blocking findings: fix all of them together, then verify the fix as in "After a fix" below; its `/code-review` is the second round. This second round is the last; its non-blocking findings are listed, not fixed. If it still finds a blocking finding, stop and ask the user, with the finding and the fix you would make.

## 5. By what the change touches

- hot: run `auditors:perf-auditor` on the changed functions; give it the input sizes and ask only for regressions and quadratic work. A finding over 2x on a real workload: fix it, or offer `/verify:speedup`.
- boundary: run `/security-review`<!-- plugin-only -->, and the outside review of the "Security" row of `/delegate:delegate` (same briefing and reporting rules as step 4)<!-- /plugin-only -->. Where the agent has no such command, run `auditors:security-auditor` on the changed files instead.
- visible: run it on the real surface (the project's run check, a device or emulator, the CLI on a known case) and paste what you saw.<!-- plugin-only --> When the project has `.claude/qa/features.md` and the qa plugin is installed, then run `/qa:explore` on the feature the diff finishes or whose shown values it changes (not for a change of look alone) and list its new bug ids; they are findings for the user, sorted like those of step 4.<!-- /plugin-only -->
- docs: run `docs:doc-reviewer` once on the changed docs<!-- plugin-only --> (for more than about 20 changed lines of a doc, "Reviewing a doc" of `/delegate:delegate` instead, when that plugin is installed; not for Claude's own config or a doc just written through "Writing a doc" of that skill)<!-- /plugin-only --> and fix only the findings it marks blocking; for a results doc then `docs:verifier` last.

## 6. Report and commit

A table with one row per step: check, the command, agent or file that ran it (for example `/code-review` or `correctness-review.md`), result. A result is the exit code and the last output line of each command, or the finding count with the file:line of each finding; a row with neither reads "not run". Steps 1 to 4 are never skipped; step 5 checks that do not apply are listed with the reason (for example "not hot: no loop over large inputs"), and a step 5 check that applies but cannot run is listed with the cause (for example "no emulator") for the user to accept. End the report with the line `verify-change: done`, on its own line<!-- plugin-only -->; this plugin's Stop hook `remind_verify_change.py` counts a run only from that line<!-- /plugin-only -->. Never write it when a step failed, reads "not run", or was skipped without a reason. Non-blocking findings from step 4 do not stop the line: list them after the table, one row each (level `minor` or `pre-existing`, file:line, finding), under the sentence "Not fixed: they do not affect safety or correctness of this change." If code changes after the line, verify it as in "After a fix" and end the new report with the line again. Then commit if the project's or the user's Git rules allow commits; with no such rules, ask the user first, and stage only the files of the task by name; use `verify:commit-planner` only when the diff holds more than one task.

## After a fix

A fix made after a full run is verified on the fix alone, not the whole change again.

- Before the first fix edit, record the verified state: `git stash create` prints a hash `V` and changes nothing (empty output: use `HEAD`). Copy the untracked new files of the change into the scratchpad in Claude Code (a temporary folder elsewhere), since `V` does not hold them.
- Make all the fixes first, then verify once; never verify after each fix.
- The fix delta is `git diff V` plus `git diff --no-index <copy> <file>` for each copied new file. Read only its hunks; do not reread whole files or the full diff.
- Step 0: keep the classes of the full run; add one only when the delta touches a new file, a hot path or a boundary.
- Step 1: run in full, quiet, and report only the summary lines; the checks cost machine time, not reading.
- Step 2: skip, unless the fix adds a function or a file.
- Step 3: run the tests of the fixed code; add a test only when the fix changes behaviour no test covers.
- Step 4: `/code-review` on the fix delta only, given as a file in the scratchpad in Claude Code (a temporary folder elsewhere); it counts as a review round, so it runs only while one is left (see step 4).
- Step 5: only the checks whose class the delta touches.
- Report: rows for the steps rerun, and one row "steps not rerun: unchanged since the run before".

Cost: steps 1 to 4 always run, step 2 possibly without agents; step 5 runs only what applies.<!-- plugin-only --> Output, model and review-level rules that keep tokens down are in `~/.claude/guides/agents.md`, "Cost and context", when the starter from this repository is installed.<!-- /plugin-only -->
