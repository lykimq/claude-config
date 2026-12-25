---
name: delegate
description: Hands doc drafts, well-specified edits and second-opinion reviews (plan critique, code review, debugging hypotheses, security) to the outside AI CLIs agy, codex or vibe in a scratch copy of the repository, and says how to check and copy back their results. Use before writing or rewriting a doc, guide, report or blog post (Gemini outlines and drafts, ChatGPT corrects, Claude checks), before reviewing a doc (Gemini reviews, ChatGPT confirms or rejects, Claude decides), and before a plan, a debugging session, a security-relevant diff or a long repetitive edit.
---

# Working with outside AI tools

Claude Code stays the lead: it splits the work, writes each brief, checks every result against the code and the project checks, and makes every real edit and commit itself. Antigravity (`agy`), Codex CLI (`codex`) and Mistral Vibe (`vibe`) work as a team under it, in two ways:

- **edit**: they do well-specified work in a scratch worktree; Claude reviews the diff and copies the accepted parts back.
- **review**: they read and answer, without editing: critique of a plan, code review, debugging hypotheses, security findings, test ideas, lookups. A second model sees mistakes Claude's own reading shares with its earlier reasoning.

A run sends HEAD, the uncommitted diff and every untracked file that git does not ignore to the tool's provider (Google, OpenAI or Mistral), so a secrets file missing from `.gitignore` is sent too. `codex` and `agy` are not confined to that copy for reading: they may read other files the user's account can read, and what they read goes to the provider. The user agrees to this for all runs by creating `~/.claude/delegation-consent`; Claude never creates it. Without the file, the plugin's PreToolUse hook asks the user before any command that runs `delegate.sh`, and after a yes Claude sets `DELEGATE_ONCE=yes` for that one call; without that variable `delegate.sh` exits with code 3. With the file, Claude decides on its own which work goes to which tool and model, without asking first. Claude reports afterwards which tool did what and what it rejected. It asks the user first only when:

- the task would send data that is not code or docs of the project (personal files, secrets, `.env`, downloaded data with an unclear licence);
- the task would let an outside tool decide something the main session keeps (below);
- a tool has failed the same task twice and doing it in the main session would take much longer than planned;
- a tool reports a limit or charge (quota, plan upgrade, `--max-price`) before the task is done.

## Who does what

| Work | Outside tools | Main session |
| :--- | :--- | :--- |
| Plan | review: `codex heavy` and `agy heavy` in parallel, asked for weak points, missing cases and risks of the draft plan | writes the plan, decides which points to take, records them in the plan |
| Code, repetitive | edit: `agy standard` (many files, boilerplate) or `codex standard` (one module) | brief, review, copy back, `/verify:verify-change` |
| Code, core logic | review: `codex standard` reads Claude's diff for correctness, only when the logic is complex (see "When to ask for a review"). `vibe` only as an extra opinion | writes it |
| Tests | edit: `codex standard` writes tests after an existing pattern | checks each test fails without the change |
| Optimise | review: `codex heavy` lists hot spots and ideas | measures before and after; keeps only measured gains |
| Debug | review, after two failed attempts or when the root cause is unclear: `codex heavy` and `agy heavy` in parallel, given symptom, repro, log and files, asked for ranked hypotheses with a test for each | runs the tests that confirm or reject each hypothesis |
| Security | review, when a diff touches input parsing, files, network, SQL, permissions or secrets: `codex heavy`, besides `/security-review` | verifies every finding in the code before acting |
| Docs, writing | edit: `agy standard` outlines and drafts, then `codex standard` corrects and comments (see "Writing a doc") | brief, then the last check of logic, facts and related parts |
| Docs, review | review: `agy standard` reviews, then `codex standard` confirms or rejects each finding and adds missed ones (see "Reviewing a doc") | brief, then decides each finding and checks logic and related parts |
| Lookups in a repo | review: `vibe` or `agy light` | — |
| Research outside the repo | not handed out: the tools run without network | `research:researcher` agent |

The main session keeps: design choices, data sources and patches, schema and data contracts, the decision on every finding, commits. A finding from an outside tool is a lead, not a fact: open the cited file and line, and reproduce or reject it before acting or reporting it.

Hand out edit work when the brief can name the files, the pattern and the condition for done, a check tells right from wrong, and the work is long enough that brief plus review costs less than doing it (about 100 or more changed lines, or the same change in 5 or more places). Docs have their own threshold, below.

## Writing a doc

A new doc, guide, report or blog post, and a rewrite of a section or of more than about 20 lines, goes through three models in this order. The main session makes smaller edits itself, and also writes plans, commit text and Claude's own config (`CLAUDE.md`, rules, guides, skills, agents).

1. Outline and draft: Gemini, `edit agy standard`. The brief names the reader, the purpose, the file to write, the language, the source files for every fact and number, and the project's doc rules, with the text of the `docs:doc-style` skill appended when it is installed. It tells the tool to leave out any fact it cannot find in those files and to list it at the end. For a doc over about 100 lines, first run `review agy standard` for the outline alone, correct it, and put it in the brief of the draft run.
2. Correction and comments: ChatGPT, `edit codex standard`, once the draft is in the real tree, so the scratch copy holds it. The brief names the draft, the same sources and rules, and asks it to fix wrong facts, gaps, unclear passages and language in the file, and to end with at most 10 comments on what it did not change (file:line, problem, suggestion). It keeps every number, condition, quantifier, link and diagram unless a source contradicts it.
3. Last check: Claude. Read the whole diff of step 2 and accept or reject each change and comment. Then check the logic (order of the argument, contradictions, conclusions that do not follow), each fact, number, command and path against its source, and the related parts: links, the docs and translated copies that repeat the same facts, and the code the doc describes. Run `docs:doc-reviewer` once, then the project's docs checks, and `docs:verifier` last for a results doc.

Each step runs once; steps 2 and 3 together are the one review round docs get. Read each draft before copying it into the real tree. A doc that does not exist there yet may be copied with `cp` as one regular file; changes to an existing doc go in with Edit. If a tool fails, rerun it once. If it fails again, Claude does that step (`docs:doc-writer` for step 1) and the report names the step that ran without its model. For a doc outside any git repository, make a scratch repository that holds only the doc and its sources, with one commit.

## Reviewing a doc

A review of a whole doc, or of more than about 20 changed lines of one, also goes through three models. Smaller changes, docs just written through "Writing a doc", and Claude's own config get the agent `docs:doc-reviewer` (Claude) alone.

1. First review: Gemini, `review agy standard`. The brief names the doc, its translated copies, its reader, the source files for its facts and the project's doc rules, with the checklist of the `docs:doc-reviewer` agent and the text of the `docs:doc-style` skill appended when they are installed (the tool may not find files the brief does not name). It asks for at most 15 findings, each with file:line, level (blocking or minor), the evidence and a fix.
2. Second review: ChatGPT, `review codex standard`. The brief holds the same sources and rules plus Gemini's findings. It asks to confirm or reject each one with the line that shows it, then for at most 10 findings that Gemini missed.
3. Decision: Claude, in the main session. Open the cited line and its source for every finding, rejected ones included, and accept or reject it. Then check the logic, links, translated copies, the docs that repeat the same facts, and the code the doc describes. Fix the accepted blocking findings, then run the project's docs checks, and `docs:verifier` last for a results doc.

The three steps are the one review round docs get. Report each finding with who raised it and the decision. When the user asked only for a review, change nothing in the doc. If a tool fails twice or may not be run (not installed, no consent, data that must not leave the machine), `docs:doc-reviewer` does its step and the report says so.

## When to ask for a review

A review run costs about 35,000 tokens and 1.5 minutes at `codex standard`, about 56,000 tokens and 3 minutes at `codex heavy` (measured on a 4-file text diff, 2026-12-06), charged to the tool's plan. Ask for one only when the work is complex or a design choice needs a third reader: a new algorithm, parser, concurrency, data model or schema, an interface other code depends on, or a plan that commits the project to a design. Skip it for mechanical edits, renames and diffs under about 50 lines of plain logic; docs follow "Writing a doc" and "Reviewing a doc" instead. Use `standard` by default; run `heavy` only when a `standard` answer left the question open or the user asks. Two tools in parallel only for a plan or a bug that two attempts did not solve.

## Models

`delegate.sh` maps a tier to a model. The names below are examples; set them in `delegate.sh` to models your accounts offer, and check each one runs before relying on it.

| Tier | `agy` | `codex` | `vibe` |
| :--- | :--- | :--- | :--- |
| light: lookups, mechanical edits | `gemini-4-neon-low` | `gpt-reserve`, effort low | `zai-glm-5-3-flash-vibe-free` |
| standard: most edits and reviews | `gemini-4-neon-high` | `gpt-reserve`, effort medium | same |
| heavy: plans, debugging, security | `gemini-4-neon-xhigh` | `gpt-reserve`, effort xhigh | same |

- If a tool offers only one model, use it for light work and as an extra opinion.
- Change the table only after comparing models on a real task.

## How

1. Write the brief to a file in the scratchpad: goal, files to read, files it may edit (edit) or the question (review), the pattern to copy (file:line), the condition for done, and the answer's shape and size ("at most 5 findings, each with file:line, the defect and the input that triggers it; end with the files you read"). The script adds the lines about `.delegate/changes.diff`, file tools and git.
2. Run in the background: `bash "${CLAUDE_SKILL_DIR}/delegate.sh" <edit|review> <agy|codex|vibe> <repo> <brief-file> [light|standard|heavy] [minutes]`. It copies the current tree (HEAD plus uncommitted and untracked files) into a worktree under `~/.cache/claude-delegate/`, writes the work in progress to `.delegate/changes.diff` there, runs the tool (edits auto-approved in edit mode, read-only in review mode, shell commands denied), and prints the model, worktree, log and the path of `<worktree>.diff`. It runs no git command in the worktree after the tool, because the tool could have planted git config there, and it kills the tool's session when the tool ends; a process the tool starts in a session of its own can still outlive the run. Two tools on the same question run as two background calls.
3. Read the result: for edit, the whole `<worktree>.diff`, not the tool's summary (its paths start with the absolute paths of `<worktree>.orig` and `<worktree>`); for review, the tail of the log. Reject edits outside the allowed files. Exit codes:
   - 1: the tool failed; read the log. 5: a step of the script failed; read its error line. 129, 130, 143: the run was stopped.
   - 4: a git link, hook or config file changed during the run. Run no git command in the worktree or the repository, leave the worktree in place, and tell the user: they inspect the files the script names and restore them.
4. Checks: the tool can write any file in the worktree, so a check run there runs its code. Run the project checks only in the real tree, after copying the accepted edits.
5. Accept: copy accepted edits into the real tree with Edit or Write and run `/verify:verify-change`; never `git apply` or merge from the worktree. For findings, verify each in the real tree first.
6. Once the result is used, and never after exit code 4, remove what this session made: `rm -rf <worktree> <worktree>.orig <worktree>.diff <worktree>.log`, then `git -C <repo> worktree prune`.
7. Report which tool and tier did what, what was accepted and what was rejected, with the reason.

Several edit runs at once only on tasks that touch different files (see "Parallel work" in `~/.claude/guides/agents.md` when the starter is installed).

## Lessons from trials

- Review only a tree that nothing else is writing to. A review of a snapshot taken while another session was still writing reported a missing function that the other session added seven minutes later.
- On a 22-line parser task, `codex light` doubled a backslash that the source has once; `agy light`, `codex standard` and `vibe` got it right. Use light only where the check is exact.
- Headless `agy` stops with no output when a shell command is denied; the script allows read-only commands and tells it to use file tools.
- `vibe` can fail with a server error (HTTP 520 from mistral.ai); rerun once, then use another tool.
