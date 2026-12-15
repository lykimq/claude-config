---
name: audit
description: Runs a whole-repository audit with the auditor agents (security, design, code, tests, docs, perf) in parallel, verifies their serious findings and writes one ranked report. Use when the user says "audit the project", "audit security", "audit tests/docs/design", or before a repository goes public. Do not use for the current diff (use /code-review or /security-review).
argument-hint: "[all|security|design|code|tests|docs|perf ...] [path]"
disable-model-invocation: true
---

# Audit

Arguments: the areas to audit (default `all`) and an optional path to limit the scope (default the repository root).

| Area | Agent |
| :--- | :--- |
| security | `auditors:security-auditor` |
| design | `auditors:design-auditor` |
| code | `auditors:code-auditor` |
| tests | `auditors:test-auditor` |
| docs | `auditors:docs-auditor` |
| perf | `auditors:perf-auditor` |

Steps:

1. Tell the user which auditors will run. A full audit runs six agents<!-- plugin-only -->, two of them on Opus at high effort,<!-- /plugin-only --> so it costs a lot of tokens; for one area, run one.
2. Launch the chosen auditors in one message so they run in parallel. Give each the scope, the languages in the repository, and anything from this conversation it should know (recent changes, known issues). Don't give them your own conclusions.<!-- plugin-only --> For `auditors:docs-auditor`, if the skill `docs:doc-style` is available, load it and give the agent the path of its `SKILL.md` as the style guide to audit against.<!-- /plugin-only -->
3. When all have reported:
   - Merge duplicates that several auditors found; keep the highest severity and list who found it.
   - Verify every critical and high finding yourself: open the file, run the check.<!-- plugin-only --> For critical findings, also ask `codex heavy` through `/delegate:delegate` (review mode, the cited file and line without your verdict) whether the code has the defect. Its answer is a lead: you still decide, and the report lists any disagreement and any outside run that was skipped (tool missing, user declined). The run sends the whole repository, so ask first when it holds files that are not code or docs.<!-- /plugin-only --> Mark each confirmed, or move it to "dropped" with the reason. Auditors report confidently; don't pass on a finding you have not checked.
   - Spot-check a few medium findings the same way.
4. Write the report to `.claude/audits/<YYYY-MM-DD>-<areas>.md` in Claude Code, elsewhere to `audits/<YYYY-MM-DD>-<areas>.md` in a folder the project does not commit (create the folder; it stays local). Sections: summary with counts by severity and area; findings by severity, each with area, file:line, evidence and suggested fix; dropped findings with reasons; what was not checked.
5. If the project keeps an error log (`.claude/error_log.md` in Claude Code) and a finding is a mistake in results or docs, add a row there.
6. Tell the user the top findings and the report path, and ask which to fix. Don't fix anything in this skill.

## Common issues

- An auditor reports a tool as missing (pip-audit, cargo audit, vulture): it falls back to reading code; note the gap in "not checked" rather than installing tools into the project.
- Many low findings drown the serious ones: keep low findings to a count and a short list in the report.
- A finding repeats one the user already accepted: check the decisions section of earlier reports in that report folder and the project's instruction file (CLAUDE.md, AGENTS.md or similar), and list it under "accepted" instead of as new.

