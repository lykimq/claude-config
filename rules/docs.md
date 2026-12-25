---
paths:
  - "**/*.md"
---

# Docs

Before writing, rewriting or reviewing a Markdown doc, load the skill `docs:doc-style` (format, voice, results rules, signs of AI-written prose). For a new doc or a rewrite of more than about 20 lines, also load `/delegate:delegate` and follow its "Writing a doc": Gemini drafts, ChatGPT corrects, Claude checks last. For a review of a whole doc or of more than about 20 changed lines, follow its "Reviewing a doc": Gemini reviews, ChatGPT confirms or rejects, Claude decides; Claude's own config and a doc just written through "Writing a doc" get `docs:doc-reviewer` instead. A project's own `.claude/rules/` win where they differ.
