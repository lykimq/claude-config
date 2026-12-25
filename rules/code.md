---
paths:
  - "**/*.py"
  - "**/*.ts"
  - "**/*.tsx"
  - "**/*.rs"
  - "**/*.ml"
  - "**/*.mli"
  - "**/*.sh"
  - "**/*.kt"
  - "**/*.kts"
---

# Code

These rules apply to every language.<!-- plugin-only --> Language rules for Python, Rust, OCaml and Kotlin are in `~/.claude/rules/`.<!-- /plugin-only --> A project's own conventions win where they differ.

Before writing:
- Read the surrounding code and match its naming, structure and idioms.
- Search for an existing function that does the job before writing a new one.
- Take the first option that fully works: existing code in the repository, then the standard library, then a dependency already installed, then new code. Don't add a dependency for a few lines.

Size of a change:
- Change as little as the task needs, in steps small enough to check: one behaviour or one function at a time, each with the test or command that proves it, run before the next step. A small step that fails points to its cause; a large one hides it.
- A task is large when it touches more than about 3 files or 100 changed lines, changes shared code or a public interface, or has several separate behaviours. Then stop and write the plan before editing, in Plan mode where the agent has one: the steps in order, the files each touches, the check after each step, and what could go wrong. Wait for approval of the plan.
- If a plan step turns out larger than expected, stop and re-plan; don't push on. Don't widen the scope mid-task to fix things you notice; list them for later.

Structure:
- Fix the cause where it arises. Don't patch a symptom or layer a special case on shared code; when the same special case is needed twice, change the shared mechanism. Before a fix, confirm the evidence points to this cause and not to a familiar-looking symptom, and grep every caller of the function you change.
- One copy of each piece of logic. When a second copy appears, extract it and make both callers use it.
- No dead code: no unused functions, parameters, imports or variables, no commented-out code, no options that nothing sets. Delete instead of disabling.
- A function does one thing, and its name says which (a verb and what it acts on), so a reader can use it without reading the body. A name that needs "and" means two functions. Modules group what changes together.
- Variables, types and modules are named in the domain's words, spelled out (`order_count`, not `oc`; `i`, `db`, `url` are fine). A boolean reads as a question (`is_paid`, `has_children`). A unit the type does not carry goes in the name (`timeout_s`).
- Aim for a function that fits on one screen, about 30 lines. At 40 or more, look for a part you can name and extract it. Split by meaning, not to reach a number: a 35-line function that reads straight through can stay, a 15-line one that mixes parsing and I/O should not. The linter's limits (ruff: 50 statements, 12 branches) are a backstop, not a target.
- A function works at one level: it calls named steps and does not mix them with low-level detail. Read in order, the names of the steps tell what the function does. Don't extract a helper that only restates its lines under a name like `step2`.
- Follow the language's standard project layout and toolchain (see the language file).

Layout of a file:
- Settings first (named constants with units and sources, shared run lists, styles), then small helpers for what repeats, then the main units (one function per figure, command, table or task). Each main unit starts with the data and parameters only it uses, so a change to one output is made in one visible place.
- Style or configuration shared by several files lives in one module they all import.
- One concept per file, and the file name says which (`parse_invoice.py`, `OrderList.kt`). A file whose one-line description needs "and" between unrelated jobs is two files. Past about 500 lines, look for a concept to split out; split by concept, never to reach a number, and only under the Refactoring rules below. Folders group by feature, within the language's standard layout and the project's existing split.

Refactoring:
- When code you touch is poorly structured (the same logic in several places, functions that do several jobs, unnamed numbers, settings scattered through function bodies, files past about 500 lines or holding several concepts), refactor it as part of the work if it is small, or say so and propose it if it is large. Don't clean up code that is unrelated to the task; ask first.
- A refactor changes structure, never behaviour. Pin the behaviour first: the tests, or a golden comparison of the outputs (pixels for figures, rows for tables, bytes for files). Refactor, then show the outputs are identical. A behaviour change is a separate step with its own check.
- Rewriting a long function keeps its meaning. Keep the public signature, the edge cases, the error messages and types, the side effects and their order. Before moving a branch, check that a test or a golden comparison reaches it, and add one if not. Extract one piece at a time and rerun the checks after each, so a difference points to the last step. If the meaning of a piece is unclear, ask or leave it; don't guess.
- Hidden behaviour found during a refactor (a helper with a side effect, a monkeypatch, a default that changes layout) is made explicit, not carried over.

Algorithms:
- Choose the algorithm for the input sizes the code will see and know its complexity. Avoid quadratic work where n can be large.
- A non-obvious algorithm or constant names its source: paper and equation, standard, or the measurement that set it. Constants are named and carry their unit.
- Correct first, then measure, then optimise the part the measurement points to.

Bug fixes:
- Reproduce first: a failing test, or the command or steps that show the bug. Paste its output before the fix.
- Confirm the cause with evidence (a log, a trace, a value read back), not from a function's name. A cause not yet confirmed is reported as a guess.
- After the fix run the same reproduction on the surface where the bug appeared and paste the passing output. "Inconclusive" is not a pass, and a passing build is not proof.
- Skip the failing test only when no cheap test path exists; say so and name the check used instead.
- When the bug broke a general rule (a round-trip, an order, a range), the regression test is a property test of that rule.

Errors:
- Invalid input fails loudly with a message that names the value. No silent fallbacks or defaults that hide a bug.
- Validate at the system boundary (user input, files, external APIs). Don't add checks for cases that can't happen, and no code for hypothetical future needs.

Comments and docs:
- A comment says why: the rule or what it avoids. One short line in plain, human wording, two at most. Never a multi-line explanatory block that reads as AI-written (no worked examples, no "which may itself hold ..."). Don't restate what the code says; rename or extract so the code says it. The same limit holds for module and class docstrings.<!-- plugin-only --> The comment-limit plugin's PostToolUse hook blocks a longer docstring or comment block in Python, Kotlin, Rust, OCaml, TypeScript, JavaScript, Astro, shell and C (a header comment on line 1 and the Rust sections `# Errors`, `# Panics`, `# Safety` and `# Examples` do not count).<!-- /plugin-only -->
- When code is outdated or wrong, change the code and its comment together. A comment never says "would be" or "possibly"; if it needs that, extract a named function instead.
- No narration of the work: no "Now we", "Let's", "First I", "Fixed bug", "Updated to", no thinking out loud, no dates or history, no references to report sections.
- No TODO without the reason and the condition for doing it.
- API docs use the language's standard form (rustdoc, docstrings, odoc), kept short.
- A docstring opens with one line of at most about 80 characters saying what the function returns or does, in plain words. Add at most one short sentence, and only for what a caller needs (the None case, a limit). Never describe the algorithm, its steps or why it is correct; that belongs in the code or the docs. No "from paper X, Algorithm Y" in a docstring or comment: say what the function does.<!-- plugin-only --> The research plugin's PostToolUse hook flags one after each Edit or Write.<!-- /plugin-only --> Papers, definitions and pages go to the docs.

Tests:
- Test critical behaviour only: what would silently corrupt results or data if it broke. That means invariants, known cases from a source, and a regression test for each fixed bug that could recur. A new test is shown to fail without the change it covers, not only to pass with it.
- Property, mutation, fuzz and benchmark tools per language are in the skill `/auditors:verify-tools`.
- One behaviour per test, named after it; arrange, act, assert with no extra setup. No tests of trivial getters, formatting or mocked internals.
- Few tests: one test per behaviour the change adds or fixes, not one per logic, formula or code path that shares it. Not every change needs a new test.
- A test docstring is one or two short lines, as a person would write: the case and why the expected value is right. Hand computations, traces and paper quotes go to the evidence folder or the docs, never into the test.
- When the source changes, update or delete the tests it affects in the same change. Never leave a test asserting old behaviour, and never weaken a test to make it pass. No hard-coded values or special cases that exist only to make a test pass. If a test looks wrong or the task looks infeasible, say so; don't work around it.

Before hand-off:
- The formatter, linter, type checker and tests pass. Report the commands run and their result.
- Run the app or command yourself instead of asking the user to run it. Ask only when a permission is denied or the step needs something only the user has (a device, a login, a licence to accept).
- When behaviour changes, update the docs that describe it and the CHANGELOG (if the project has one) in the same change. When code is removed, remove or update the docs that describe it.
- Never get past a failing check by bypassing it (`--no-verify`, skipped or deleted tests) or by deleting files you don't recognise.
- Before code feeds a long run, check it on a known case and trace every constant to a source or a stated choice. Stop and report when a number can't be traced.
