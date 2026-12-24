# qa

```text
/plugin marketplace add lykimq/claude-config
/plugin install qa@checked-work
```

`/qa:explore <feature>` tests a finished feature the way a human tester does, and records what it finds so the same bug is not made or missed again. It came from a bug a tester found and no test did: a chapter's People list showed "Ephraim, aged 1737", because the data linked the town Ephraim of John 11:54 to Joseph's son, and the age had no upper bound.

## How it works

The `qa:explorer` agent (sonnet) works in three tiers, cheapest first:

1. Probes: it reruns the feature's saved scripts in `.claude/qa/probes/`. Each prints nothing when fine, so a clean rerun costs almost no reading.
2. Sweep: it computes every value the feature's screens would show, for all items and not only the one on screen, and checks each against plausibility oracles (a range, the kind of thing a name refers to, order, empty or duplicate labels). A sweep that finds a bug is saved as a probe.
3. UI walk: on an attached emulator or device, through `/android-ui:android-ui`, it does the user tasks, the edge cases and the ways in from other features, reading screen texts and taking a screenshot only to confirm a finding.

It returns a summary of at most 15 lines; the details stay in the project's files.

## Files in each project

`<repo>/.claude/qa/`, committed with the project and created from `skills/explore/templates/` on the first run:

- `features.md`: one section per feature (how to reach it, source globs, data, oracles, probes, `last-tested` commit). The agent reads only its feature's section and skips a feature whose files have not changed since `last-tested` once its probes pass.
- `bugs.md`: one row per bug cause, with status, repro, cause and the probe or test that shows it.
- `classes.md`: one line per bug class and its oracle. `/verify:verify-change` gives these lines to its code review, so new code is checked against bugs the project has had.
- `probes/`: the saved sweeps.

## Limits

- The agent may write only under `.claude/qa/`; the PreToolUse hook `qa_write_scope.py` denies its Edit and Write calls elsewhere. With the git-safety plugin installed, its `readonly_agents.py` hook also denies shell writes from the agent; without it, the agent's shell commands are limited by its prompt only.
- It never fixes a bug. The main session reports each new row and fixes it only when the user asks.
- The UI tier is built for Android: it needs the android-ui plugin and an attached device, and without one the agent stops after the sweep. For a web app or a CLI, the agent's prompt only names the driver (a browser tool, the command).
