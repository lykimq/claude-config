---
name: shrink
disable-model-invocation: true
description: Makes a codebase smaller without changing any feature - deletes dead code, unused dependencies and duplicate logic, and merges one-caller abstractions - one checked step at a time. Use only when the user types /verify:shrink or asks to delete code without changing behaviour.
argument-hint: "[path] [goal, e.g. 50%]"
---

# Shrink

Arguments: the scope (default the repository) and a goal (default: as small as the steps allow). The goal is a target; the report gives the measured size. Stop when the confirmed list is done; never delete more to reach the goal.

Tools per language: the skill `/auditors:verify-tools`.<!-- plugin-only --> The agent and that skill come from the auditors plugin; if it is not installed, say so and stop before step 1.<!-- /plugin-only -->

Steps:

1. Pin behaviour. Run the full checks and paste the result. List the features to keep: entry points (commands, public API, app screens and routes), the rules in the project's instruction file (CLAUDE.md, AGENTS.md or similar), and outputs a user sees. For each feature name its check: a golden copy in a temporary folder outside the repository (the session scratchpad in Claude Code) where an output can be compared (built files, DB rows, CLI output), otherwise the test or run command that shows it (for an app screen, the project's run-on-device check).
2. Measure size: lines of code per language and of tests, and the dependency list.
3. Collect candidates: run `auditors:code-auditor` on the scope, asking only for dead code, duplication and one-caller abstractions with file:line and estimated lines; add the installed dead-code and coverage tools. Candidates: unused code and resources, unused dependencies, duplicate logic, code reached from no entry point and covered by no test, abstractions with one caller, options nothing sets, tests that check the same behaviour twice. Confirm each with grep over the whole repository (reflection, dependency injection, ORM, build scripts, string references) before listing it.
4. Show the whole list once, with estimated lines saved, and ask which to do; don't ask again per candidate. Mark separately anything that is a public API, a feature, a critical-behaviour test, or was kept on purpose (check `git log`).
5. One candidate per step: delete or merge it by editing the files, run the full checks and each feature's check from step 1, and commit it on its own if the project's or the user's Git rules allow commits; with no such rules, ask the user first, and stage only the step's files by name. If a check fails, undo the uncommitted step by editing the changed lines back (the Edit tool in Claude Code; no `git checkout`, `reset` or `revert`) and drop the candidate.

Report: size before and after (code, tests, dependencies), the commits, candidates not done with the reason, and candidates dropped after a failed check with the output.
