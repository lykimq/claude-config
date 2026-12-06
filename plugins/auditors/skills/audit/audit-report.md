# Audit report format

Every auditor of this plugin (`auditors:security-auditor`, `design-auditor`, `code-auditor`, `test-auditor`, `docs-auditor`, `perf-auditor`) reports in this format, so that the `/auditors:audit` skill can merge the reports.

- First line: scope audited, languages, and the commands you ran.
- Then one row per finding: `ID | severity | confidence | file:line | finding | evidence | suggested fix`.
  - severity: critical (wrong results, data loss, exploitable), high (likely bug, or a doc users will act on wrongly), medium (real cost or risk under a plausible change), low (polish).
  - confidence: confirmed (you ran or reproduced it), likely, possible.
  - evidence: the command output, the quoted line, or the call path. A finding without evidence is "possible" at most.
- Report at most 20 findings, highest severity first. If you leave out more, say how many and of what severity.
- Last: what you could not check and why, then a count of findings by severity.
