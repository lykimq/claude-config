---
name: explore
description: Tests a finished feature as a human tester would, through the qa:explorer agent - reruns its saved probes, sweeps every value its screens show, walks the UI on a device - and records bugs in the project's .claude/qa/bugs.md so later writing, testing and review do not repeat them. Use when a feature is finished or a visible change touches one (step 5 of /verify:verify-change). Not for unit tests or a code review.
argument-hint: "<feature> [base ref]"
---

# Explore a feature

The main session runs this skill; the `qa:explorer` agent does the testing in its own context, so file dumps and screen texts never reach the main session.

## 1. Project state

The state lives in `<repo>/.claude/qa/`; commit it with the project unless the project ignores `.claude/` (then it stays on this machine, like the project's other Claude files):

| File | Holds | Read by |
| :--- | :--- | :--- |
| `features.md` | one section per feature: how to reach it, source globs, data behind it, oracles, probes, `last-tested` | the explorer, its feature's section only |
| `bugs.md` | one table row per bug: id, feature, class, status, what the user sees, repro, cause, check | the explorer (grep), and whoever fixes a bug |
| `classes.md` | one line per bug class and its oracle, at most about 30 lines | the explorer, `/verify:verify-change` (review) |
| `probes/` | scripts that print nothing when fine, one line per failing item otherwise; `<name>.expected` holds the lines of known bugs, so only new or gone lines are read | the explorer, rerun at no reading cost |

If `.claude/qa/` is missing, copy the three files of `templates/` in this skill's folder there, and create `probes/`.

## 2. Pick the feature

The argument names a section of `features.md` (the `##` heading). With no argument, take the feature the current diff touches: match `git diff --name-only <base>` against each section's globs; more than one, run them one after another. A feature with no section is fine: the explorer writes it.

## 3. Brief and run

Start the `qa:explorer` agent with this brief and nothing more (it reads the rest itself):
- the feature name and the base ref (default: the section's `last-tested`, else `HEAD~1`);
- how to reach a device: the project's run instructions for an emulator or device (for example the `ANDROID_SERIAL` to set), or "no device" when none is attached; the explorer then stops after tier 1;
- the data files it may query (for example a built database), and the command that builds them if they are missing, for the main session to run first.

Without the plugin's agent (another tool, or the skill copied alone): run the steps of `agents/explorer.md` in this plugin yourself, in a subagent if the tool has one.

## 4. After the run

- Read the summary (at most 15 lines). Open only the new or regressed rows of `bugs.md` (grep their ids).
- Report each to the user as a finding: id, level (crash, wrong data, wrong look), what the user sees. Do not fix them unless the user asks; when one is fixed, its row gets `fixed <commit>` and the fix gets a regression test or probe named in the row.
- A line the explorer reports gone from a probe: check the fix it came from, then set the row to `fixed <commit>`.
- Commit `.claude/qa/` with the task it belongs to, or alone as "Record exploratory test results for <feature>", unless the project ignores `.claude/`.

## Cost

The explorer runs on sonnet with a cap of about 40 tool calls. A rerun on an unchanged feature reads one section and runs the probes: a few thousand tokens. Each found bug becomes a probe, so the next run finds it again without reasoning.
