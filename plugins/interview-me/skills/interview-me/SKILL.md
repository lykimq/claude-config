---
name: interview-me
disable-model-invocation: true
description: Questions the user about a rough idea, plan or design, a round at a time, until they can state what they will build and what they will not. Use only when the user types /interview-me:interview-me or asks to be questioned about an idea before building. Do not use to write code, run experiments or produce a plan.
---

# Interview me

The user leaves with a decision they can state in a few lines. The result is that clarity, not a file.

## Rounds

1. Read the idea as stated. Skim the project notes that bear on it (the instruction file such as CLAUDE.md or AGENTS.md, design notes, `docs/`) so you do not ask what they already answer.
2. Write down the unknowns, and for each one the answer it waits on.
3. Ask together, as a numbered list, every unknown that waits on nothing. Hold back any question whose wording depends on an answer you do not have yet.
4. After each question, give the answer you would pick and one line of reason, so the user can reply "yes" or correct it.
5. When the answers arrive, restate the idea in a few lines, mark what changed, and open the next round with the unknowns those answers unlocked.
6. End when no unknown is left, and say how many rounds it took.

## What to ask about

Scope, how success will be judged, how it could fail, cost, what is out of scope, and options the user already rejected.

## Limits

- Build, plan or run nothing during the interview.
- Write no file unless the user asks at the end; then offer a short summary of the decisions.
- Ask one question at a time if the user prefers.
- If a question cannot be answered in words (layout, feel), say so and suggest a throwaway prototype.
- Reply in the user's language.
