---
paths:
  - "**/*.md"
---

# Writing docs and results

## Writing docs

- Format, captions, tables and Mermaid diagrams follow `~/.claude/rules/docs-style.md`, the same in every doc.
- Plain developer tone: short factual sentences, numbers first, hedges stated simply ("we haven't tested this"). The Voice section of `docs-style.md` says how to explain things.
- Avoid stock phrases ("in plain terms", "under the hood", "goes a long way"), "X, not Y" punchlines, catchy headings, bold run-in labels on every bullet, colon reveals, metaphors (except the one comparison per concept that the Voice section allows in explanatory docs), and middle dots (`·`) as separators.
- When a run or analysis finishes, update the docs in the same change. Don't write results before the runs exist; planned work is labelled as planned.
- Every factual claim has a source you opened or ran: a file and line, a command and its output, or a quote with its page. Delete a claim that has none. Incorrect documentation is worse than missing documentation, so leave out what you cannot verify.
- A doc about this project's behaviour states what the code, tests or generated output show, not how such tools usually work.

## Writing results

Most mistakes in past reports came from copying numbers between docs. These rules prevent the common ones.

- One doc is the source for each number (usually the report). Other docs copy from it, and after a number changes, search every doc and translation for the old value.
- A copied number keeps its conditions: dataset, version, settings, layout, size range, cutoff, sample size.
- Check a claim at both ends of the range it covers, not only at the example.
- A rate from few runs is given as k of n with its interval, not as a percentage or "one in three".
- A range for several groups is given per group. A ratio of two ranges is given as its full range, with the midpoint ratio named as such.
- Compare only values measured on the same sizes, rule and setting, or say how they differ.
- An explanation is "likely" until a replay or variant has tested it.
- Measurements come from the project's tools on stored data, not from scratch scripts.
- Check every number against the generated tables, then run the `verifier` agent, before handing a results doc over.
- Projects keep an error log at `.claude/error_log.md`. When a mistake is found in a result or doc, add a row with its pattern.

## Comparing with papers

- Use only numbers a paper states in its text or tables. Compare against its figures by looking at both, and write the result as "set side by side, the maps have the same shape" or "the threshold is in the same place", never "by eye" and never with values read off a figure.
- Give the paper's own wording for each number you quote, with the table or page.
