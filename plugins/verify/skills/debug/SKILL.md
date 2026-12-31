---
name: debug
description: Finds the cause of a bug, or hunts for unknown bugs in existing code, by evidence - collect what the program left behind, reproduce the failure, test one hypothesis at a time, and call a cause confirmed only when a run shows it. Use when something crashes, hangs, gives a wrong result or fails only sometimes and the cause is not known, when a first fix did not help, or when the user asks to look for bugs in a module or app. Not for the current diff (use /code-review) or for testing one finished feature through its screens (use /qa:explore).
argument-hint: "[symptom | hunt [path or area]]"
---

# Debug

Two modes. With a symptom (an error, a wrong value, "X does not work"): steps 1, 2, 3, 4 (the fix) and 5. With `hunt`, or when the user asks whether there are bugs: steps 1, 2H, 3 and 5; a hunt changes nothing in the project's code, it reports and the user chooses. The rules for a bug fix are in `~/.claude/rules/code.md`, "Bug fixes", when the starter is installed; this skill is the way to get there.

A suspect is something you read in the code. A bug is something a run has shown. Never report the first as the second.

## 1. Collect evidence before reading code

- State: `git status`, the last commits that touched the area, the version that is really installed or deployed (it may be older than the code).
- Project checks, as the project's CLAUDE.md names them. A cached result ("up-to-date") counts only when the sources have not changed since.
- What the program left behind: logs, core dumps, the database or files it wrote. Real saved data often shows a wrong value nobody noticed. Read it; never write to it.
- Android: `adb shell dumpsys activity exit-info <package>` (why each past process ended: crash, ANR, killed), `adb logcat -b crash -d`, and for a debuggable build `adb exec-out run-as <package> cat files/<name>`. A service or desktop app: `journalctl`, `coredumpctl`.

## 2. With a symptom: reproduce it, then narrow it

1. Write down expected and actual, with the exact input. Get the shortest command, test or taps that show it, and paste the output. If it fails only sometimes, run it in a loop and note the rate, so that a fix can be judged against it.
2. Read the first error of the log, not the last; later ones often follow from it.
3. Halve the space: the last commit that worked (test old commits in a scratch worktree, so that the user's tree stays as it is, and remove it only after the user agrees), half of the input, or a value read back at the middle of the path.
4. List 2 to 4 hypotheses that explain all the evidence. For each, name the result that would prove it wrong. Run the cheapest such test first, and change one thing per run.
5. After two hypotheses or fixes that failed, stop guessing and write down what is ruled out. For a second opinion, then or earlier when the cause stays unclear, use the "Debug" row of `/delegate:delegate` if that plugin is installed; otherwise ask the user.

## 2H. Hunt: choose what to read, then list suspects

1. Rank the files: large, often changed, with threads or coroutines, with I/O, and with no test. Read the top of the list whole, with the callers of each suspect; say in the report what was not read. More than about 10,000 lines: agree on the area with the user, or take the highest-ranked group and say so.
2. For each function ask what happens when it is cancelled, called twice, called while the previous call still runs, given an empty or cut-short input, or when the network or disk fails halfway. Patterns that find real bugs:

| Pattern | Question |
| :--- | :--- |
| Cancel that does not arrive | Does the blocking loop look at the job that is cancelled, or at a longer-lived one? |
| Error read as the end | Does a failed read look the same as the end of the input, and is the rest then marked as done? |
| The older job writes last | After a cancel and a new start, can the clean-up of the old job clear the state of the new one? |
| Released while in use | Can one thread close a native object, file or connection that another still uses? |
| Kept failure | Is an empty or failed answer cached as if it were the real one? |
| Two copies, two rules | Are a file and its index updated under different conditions? |
| Rounding that adds up | Is a value rounded per block and then summed over thousands of blocks? |
| Retry or repeat without end | Does "try the next one" stop when every item fails, or when there is only one? |

3. Keep a list: file:line, the input or order of events that triggers it, and what the user would see. No concrete trigger: not a suspect.

## 3. Prove or drop each suspect

- Work in a copy in the scratchpad, not in the user's tree: `git ls-files -z -co --exclude-standard | rsync -0a --ignore-missing-args --files-from=- ./ <copy>/` (tracked and new files, not the ignored ones), then only the ignored files the build needs, by name. A plain copy takes ignored secrets with it.
- Write a test that states the right behaviour and fails on the real code. Replace only what the test cannot run (a device decoder, a native library, a server), at its edge; the code under suspicion stays unchanged. A test that rewrites the suspect logic proves nothing.
- Print the wrong value itself (`srt='FIRST TENTH ONLY', manifest says 100%`), not only "failed".
- An assumption about the platform inside a fake (what a decoder or an API returns) is a hypothesis too: check it with a short probe on the real platform.
- Every run is bounded: a small input, a `timeout`, and progress output, so that a hang shows where it hangs. Aim for under a minute; run independent tests together.
- A device or service in use by the user: read, or run a probe that installs nothing, changes no setting and is removed after. Ask before anything more.

Each suspect ends as one of: confirmed (the run and its output), refuted (what the run showed), unverified (why no test was possible).

## 4. Fix (symptom mode only)

Confirm the cause explains all the evidence, not only the last symptom. Grep every caller, and the same pattern elsewhere in the project. Turn the reproduction into the regression test (a property test when the bug broke a general rule), fix the cause, run the same reproduction again where the bug appeared, then `/verify:verify-change`. Remove every debug print and temporary change.

## 5. Report

- One row per cause, worst first: level (data loss, crash, wrong result, minor), file:line, what the user sees, trigger, the evidence line. One bug that shows in three places is one row.
- Then the unverified suspects, clearly apart, each with the test that would settle it; then what was refuted, and what was not read.
- When the project has `.claude/qa/`, add the confirmed bugs to `bugs.md` and a new kind of bug to `classes.md`, in the columns and line format those files already have (`/qa:explore` describes them), so that later writing and review check for them.
- Delete the probe from the device. Say where the reproduction tests are if the user may want them for the fix.
