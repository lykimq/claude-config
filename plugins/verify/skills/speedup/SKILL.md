---
name: speedup
disable-model-invocation: true
description: Makes a program or function faster while keeping every behaviour, proven by a differential check against the old code and measured by a benchmark. Use only when the user types /verify:speedup or asks to make code faster. Do not use for a review of the diff (use /verify:verify-change).
argument-hint: "[target: function, module or command] [goal factor]"
---

# Speed up

Arguments: the target and a goal factor (default: as fast as the steps allow). With no target, time each entry point once, pick the slowest, and confirm it with the user. The goal is a target, not a promise; the report gives the measured factor.

Tools per language: the skill `/auditors:verify-tools`.<!-- plugin-only --> The agent and that skill come from the auditors plugin; if it is not installed, say so and stop before step 1.<!-- /plugin-only --> A profiler or benchmark tool that is not installed: ask before installing it.

Steps:

1. Pin behaviour. Run the full checks of the project and paste the result. Put the old code where a check can call it, in a temporary folder outside the repository (the session scratchpad in Claude Code): for a function, a copy of its file (`git show HEAD:<file>`); for a command, its outputs on fixed inputs. Write a differential check: old and new code on the same generated inputs (property library, fixed seed) give equal outputs, or the command gives identical output files (bytes or rows). Show it passes on unchanged code and fails when you alter one output on purpose.
2. Measure. Benchmark the target on a realistic input size (release build, at least 5 runs, median and spread), then profile it. Paste the baseline.
3. Find causes. Run `auditors:perf-auditor`; give it the target, the input size, the baseline and the profile output path, and ask for the top 5 causes with estimated factors. Confirm its top findings against the profile yourself.
4. Change one thing per step, in this order: algorithm and complexity, data structure, avoided work (caching, batching, indexes, one query instead of many), allocation and I/O, then parallel or native code. After each step run the differential check, the full checks and the benchmark. Keep the step only if all pass and the gain is outside the spread; otherwise undo the uncommitted step by editing the changed lines back (the Edit tool in Claude Code; no `git checkout`, `reset` or `revert`).
5. Stop when the goal is reached, the profile is flat, or the next step would change behaviour, add a dependency or make the code much harder to read; ask the user before any of those.
6. Commit each kept step on its own, if the project's or the user's Git rules allow commits; with no such rules, ask the user first, and stage only the step's files by name. The differential check stays in the temporary folder; commit a test from it only if it compares against a simple reference implementation that stays true after the old code is gone.

Report: a table of step, change, before, after, factor, and the check that showed equal behaviour; the overall factor; and what was tried and undone.

Never: change outputs, rounding, ordering or error messages to gain speed; weaken a test; benchmark a debug build; report a micro-benchmark factor as the program's.
