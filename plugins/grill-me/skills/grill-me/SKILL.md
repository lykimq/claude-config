---
name: grill-me
disable-model-invocation: true
description: Interviews the user about a loose idea, plan or design until they can commit to it. Use only when the user types /grill-me:grill-me or asks to be questioned about an idea before building. Do not use to write code, run experiments or produce a plan.
---

# Grill me

Align on an idea before committing to it. The result is a clearer idea in the user's head, not a file.

## Method

1. Read the idea as given. If the repository holds notes that bear on it (CLAUDE.md, design notes, `docs/`), skim them first; ask the user nothing they already answered there.
2. List the open questions and the answers each one depends on.
3. Ask the frontier: every question whose prerequisites are already settled, together in one round, numbered. Never ask a question that depends on an answer not yet given.
4. Give a recommended answer with each question, with one line of reason, so the user can reply "yes" or correct it.
5. After the answers, restate the idea in a few lines, mark what changed, and start the next round.
6. Stop when no open question remains. Count rounds, not questions.

## Rules

- Questions test the idea: scope, success criteria, what would make it fail, cost, what is out of scope, and what the user already ruled out.
- Do not start building, planning or running anything during the session.
- Do not write files unless the user asks at the end. Offer a short summary of the decisions.
- If the user prefers one question at a time, do that.
- For questions that cannot be answered in words (layout, feel), say so and suggest a throwaway prototype instead of asking.
- Reply in the user's language.
