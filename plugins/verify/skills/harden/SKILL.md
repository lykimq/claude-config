---
name: harden
disable-model-invocation: true
description: Strengthens a test suite while keeping it small - turns past bug fixes into property tests, checks implicit invariants with property tests or provers, and closes gaps found by mutation testing. Use only when the user types /verify:harden or asks for property tests, invariant proofs or mutation testing.
argument-hint: "[bugs|invariants|mutation|all] [path]"
---

# Harden

Arguments: the parts to run (default `all`, in the order below) and a scope (default the repository). Tools per language: the skill `/auditors:verify-tools`.<!-- plugin-only --> The agents and that skill come from the auditors plugin; if it is not installed, say so and stop before step 1.<!-- /plugin-only --> Test rules (few tests, one behaviour each, shown to fail first) and the size rule for a large change are in the project's code rules when it has them (its instruction file: CLAUDE.md, AGENTS.md or similar), otherwise in `code-rules.md` in this folder when it is there<!-- plugin-only -->; the plugin has no such file: its rules are `~/.claude/rules/code.md` when the starter is installed, and without it only the test rules in parentheses here apply<!-- /plugin-only -->.

Before editing, say which parts will run, which tools are installed and the rough cost, and list the tests you would add and delete. Adding a test dependency needs the user's OK; a list over the size rule needs a plan the user approves before editing (Plan mode in Claude Code).

## bugs

1. List fix commits: `git log --oneline -i -E --grep='fix|bug|wrong|crash'`, plus commits that added a test function (`git log --oneline -G'def test_|fn [a-z_]+\(\)|@Test|let%test|Alcotest' -- <test dirs>`). Read each diff.
2. For each, state in one line the general rule the bug broke. If there is none (a typo, a one-off), skip it or keep its plain regression test.
3. Group fixes that broke the same rule; write one property test per rule with the property library, fixed seed.
4. Show it fails before the fix: a scratch worktree (`git worktree add`) at `<fix>^` in a temporary folder outside the repository (the session scratchpad in Claude Code), copy the new test file into it, run it there and paste the failure; then show it passes on HEAD. Remove the worktree only after the user agrees. If the old commit does not build, say so and name the check used instead.
5. Delete example tests the property now covers, in the same step.

## invariants

1. Run `auditors:invariant-finder` on the scope; give it the core modules and the project's data rules, and ask for its top 10.
2. For each: write a property test; for a small pure function with a prover (Kani, CrossHair), also try a proof.
3. Record the outcome: proved (tool, bounds), held for N cases, or counterexample. A counterexample is a bug: list it in the report with the input and ask the user how to proceed; don't commit a failing test and don't fix it in this skill.

## mutation

1. Take the critical modules from the project's instruction file (CLAUDE.md, AGENTS.md or similar), or else run `auditors:test-auditor` and use its list. Run the mutation tester on those only and paste the score.
2. For the surviving mutants, add the fewest tests that kill them (one test may kill several), or mark a mutant equivalent with the reason. Don't add a test that only pins a constant, a log line or a message. Rerun and paste the new score.

## Report

Per part: tests added, tests deleted, net test count and suite run time before and after, and the outcome table. Commit per part once its checks pass, if the project's or the user's Git rules allow commits; with no such rules, ask the user first, and stage only the part's files by name.
