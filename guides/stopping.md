# When a step is done

A plan step, or a task without a plan, ends when its done condition holds, not when no finding is left. Review always finds something more, so "fix, review again, fix again" has no end unless the step has a fixed budget. This holds in every project; a project's `CLAUDE.md` or plan may add its own blocking rules.

## Done condition

A step is done when all three hold:

1. The project checks pass, with the command and its result pasted.
2. Each item the plan lists for the step is in the diff.
3. No finding is left that blocks the step (see below).

## Which findings to fix inside the step

In code, the skill `/verify:verify-change` (step 4) says which findings block. In short: a failing check, broken behaviour on an input you can name, or a security hole in the changed lines.

In docs and content (guides, lessons, reports), a finding blocks only when the text does one of these:

- makes a project check fail, or has a broken link or a missing source mark;
- states something its source does not say, or gives a wrong number, quote, command or reference;
- could harm a reader who follows it (safety, health, law, money, lost data);
- breaks a content rule written in the project's plan or `CLAUDE.md`. A length target missed by less than 10% does not block.

Wording that could be smoother, clearer or less stiff never blocks. It waits until I read the text. Every other finding is listed in the report and not fixed. This applies to findings from skills, agents and outside tools alike.

## Budget

- Code gets at most 2 review rounds per step: review, fix the blocking findings, review the fix once. If the second round still finds a blocking finding, stop and ask me, with the finding and the fix you would make.
- Docs and content get 1 review round per step; for a doc written through "Writing a doc" of `/delegate:delegate`, the ChatGPT correction and Claude's last check together are that round, and for "Reviewing a doc" its three steps together are. After the blocking findings are fixed, only the checks run again (links, sources, quotes), not a reviewer. For a results doc, `docs:verifier` still runs last, on the final text.
- No blocking finding in the first review: review ends there.
- A finished step is closed: later steps do not review it again or edit it, unless I give feedback on it, a check fails there, or the plan has a step that changes it.
- The next-step prompt never carries non-blocking findings, not as a list and not as "fix all". It says which parts are closed, with their commit. Findings I pick by number go in as a request.
- A fix never widens the step: it does not touch files the step did not touch, unless the fix needs it to make a check pass.

## How to stop

Begin the report with one of these two lines, in the language I write in:

- `Step N is accepted and closed: checks pass, no blocking finding is left. K minor findings are listed and need no fix. The next step can start.`
- `Step N is not accepted yet: K blocking findings are left.` Give no prompt for the next step in this case.

Each listed finding gets its level (`blocking`, `minor`, `pre-existing`) so I can pick which to fix. When an approved plan has more steps, go on to the next one after this report without fixing the listed findings; stop only after the last step, or when blocked.
