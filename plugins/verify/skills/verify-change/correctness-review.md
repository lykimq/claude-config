# Correctness review of a diff

Step 4 uses this when the agent has no built-in command that reviews a diff for bugs. Give it to a subagent with the diff, or follow it yourself; either way, edit no file while reviewing.

Input: the changed files and the diff from step 0, new files included.

1. For each changed function, read its callers (search the repository for its name) and the tests that reach it.
2. Look only for correctness gaps: a wrong result; a missed edge case (empty input, one item, a boundary value, null or None, an error path); off by one; wrong order or unit; a changed signature, default or return value that a caller relies on; state not reset; an error swallowed or turned into a default.
3. Skip style, naming and speed: other steps check them.

Report at most 5 findings, most severe first, each with file:line, the defect in one line and the input that triggers it. A finding with no triggering input is "possible". End with the files you read and those you did not.

The main agent reproduces each finding with a failing test or a command before fixing it. A finding it cannot reproduce is listed in the report as not confirmed.
