---
name: doc-style
description: One format and voice for every Markdown doc in a project - page layout, headings, captions, tables, Mermaid diagrams, plain developer tone - plus rules for results docs and for comparing with papers, and a list of signs of AI-written prose. Use before writing, rewriting or reviewing a Markdown doc, README or results report.
---

# Doc format and style

One format for every Markdown doc in a project, so the docs read as one set. A project's own doc rules (its instruction file, or `.claude/rules/` in Claude Code) may add to it; where they differ, the project wins.

Two more files in the same folder as this one belong to this guide: `results.md` (writing docs and results, comparing with papers) for any doc that states results or numbers, and `ai-writing-signs.md` (signs of AI-written prose) for the review pass.

Two kinds of doc follow their own format and are exempt where it differs: a manuscript for a journal follows the journal's format (title, caption style, declarations), and a generated file follows its generator (fix the generator, not the output).

## Page layout

- H1 is the doc's name, or the article title for a report or manuscript. The first paragraph says what the doc covers and who it is for, and links the related docs in one sentence.
- A doc longer than about 300 lines has a list headed "Contents" right after that paragraph, listing the H2 sections only. Shorter docs have none.
- H2 for sections, H3 for subsections, H4 at most. Headings are sentence case and say what the section holds ("Results folder", "One build step"), not slogans. Report-type docs may number their headings ("3.2 Setup") so that the text can refer to them. No maths in headings: it breaks the anchors.
- No horizontal rules (`---`) between sections; the headings separate them.
- No term before its definition. Every term, symbol, abbreviation, label, setting name or concept with a project meaning (method and variant names, symbols, labels, ordinary words used with a project meaning) is defined at or before its first use in the doc, including in captions, tables and the abstract. A short definition in the sentence, or a link at first use to the section or doc that defines it, both count; a definition further down or in another doc without a link does not. A manuscript defines every term in its own text. A doc that uses many terms may keep a glossary and link to it at first use.

## Text

- Plain sentences, numbers first. Bullets for parallel items, numbered lists only for steps in order. No bold or italic run-in labels on bullets or paragraphs; if items need names, use H4 headings or a table.
- A sentence that introduces a list ends with a colon, not a full stop.
- A list item, bulleted or numbered, that starts with a short name or headline and then explains it puts a colon after the name, not a full stop, and the explanation goes on in lower case: `1. Fair comparisons: two runs that differ only in one setting must ...`, `- Batch: the items processed at a time`. Keep only one colon per item; reword a second one into a comma or a new sentence.
- No middle dot (`·`) as a separator, in keyword lines, bylines or anywhere else; it reads as generated. Separate items with commas, or make a list.
- No `--` or long dash as a pause, aside or title separator in prose, comments or commit text: use a colon, a comma, parentheses or a new sentence. Literal syntax (CLI flags, table separators) is fine.
- Keyboard symbols only: use `-` for any dash, `"` and `'` for quotes, `...`, `->`, `x`, `<=`, `>=`. Never the long dashes, curly quotes, or the ellipsis, arrow, multiplication and comparison signs a word processor or a model produces. Letters with diacritics (names, non-English text) and maths inside `$...$` are fine.
- Units with a space (`12 m`, `3 s`, `30 deg`). Ranges with a hyphen (`2-3`). A multiplier is `6x`. No thousands separator up to four digits (`3200`); above that, a comma (`17,220`). A project with a translated copy sets the number format of the other language in its own rules.
- Symbols in `$...$`, defined at first use. ASCII files may use `$...$` as long as the LaTeX is ASCII.
- Commands in fenced blocks with a language tag. Examples are copyable as written and run from the repository root; usage lines with placeholders (`<verb>`, `[--flag]`) are allowed.
- Directory trees and other text pictures in a `text` fence, with ASCII characters in ASCII files.
- Cross-references are links (`[section 3.2](#32-setup)`), not bare "section 3.2". Links are relative paths; anchors must resolve.
- Bold only in captions and, rarely, for one key term at its definition. No bold in table cells.

## Voice

Write as a developer explaining the project to a colleague who has not seen the code: short, direct, complete and correct.

- Reader first: open a section with what the reader wants to understand or do, then give the mechanism.
- Plain words, then the exact term: say what a thing does in everyday words and give its project name in the same sentence. Keep that one name for it throughout the set of docs. First try to write around a term; if it has to stay, define it in the sentence at first use.
- Why as well as what: after saying what a thing does, say why it is built that way (the constraint or the choice behind it) in one or two sentences. A reader who knows the reason can work out the rest.
- Short: a README or report section opens with what the thing is and why a reader would care, then the details, then a link for anything longer. One idea per section, and paragraphs of about three to six lines. Cut anything that a link to its one source replaces.
- Concrete cases: explain an abstract level or rule with a real case from the project, stated as a question or an example. Label an invented value as an example.
- Comparisons: an explanatory doc (README overview, guide, design doc) may use one everyday comparison for a concept when plain description is not enough. The same sentence says what the thing really does, and the comparison must not imply anything false. Use one comparison per concept, the same one in every doc. A report, a results section or a manuscript uses none.
- Full accuracy: simpler wording never drops a condition, number, limit, rule or diagram. If a sentence cannot be simplified without losing one, keep the technical sentence and explain it after.
- Generic prose: the signs of AI-written text (inflated significance, trailing "-ing" analysis, vague attribution, "not just X but Y", stock vocabulary) are listed in `ai-writing-signs.md` in this folder. Fix them by adding the specific fact, not by swapping words.
- Written by a person: vary sentence length and cut any sentence that adds nothing. Avoid filler ("it's worth noting", "simply", "easily", "seamless", "robust", "leverage"), words that tie a doc to a date ("now", "new", "currently", "soon", "latest"), sentences that all start with the same words, lists of three by habit, rhetorical questions, emoji, dashes as a habit, repeated "think of it as", and a closing summary of what was just said.

## Figures and tables

- Prefer a figure when the idea is spatial, a comparison across settings, or a process that prose needs many sentences for. Use a Mermaid diagram for structure and flow, and a generated image for data. Use an animation only when change over time is the point, and put it next to a still figure of the same case. A figure supplements the text and never replaces it: a sentence before it says what to look at, and the finding is also stated in words.
- Images come from a script in the repository, never drawn by hand, so they can be regenerated. Alt text is a short sentence-case description.
- After each image, a caption in three parts, always in this order:
  1. `**Figure N: Title.**` with the conditions (dataset, sizes, settings) in the title, then one or two sentences with the finding the reader should take away.
  2. A blank line, then a bullet list on how to read it. `- Marks:` first, for what is shared by all panels (what a point, line, colour, marker shape, hollow marker, bar or shading means); then one bullet per panel (`- Left:`, `- Middle:`, `- Right:`, `- Top:`, or `- Panels:` when the panels differ only in one setting). A single-panel figure has only `- Marks:`. Each bullet follows the colon rule above.
  3. A blank line, then the optional `*Data:* <link or command>` line.
- Before each table: `**Table N: Title.**` with units in the header row. Text columns are left-aligned (`:---`), number columns centred (`:---:`), the same in every table of a doc.
- Figures and tables are numbered in the order they are first referred to, and each is referred to by number in the text near it.
- Animated GIFs are numbered on their own, `**Animation N: Title.**`, after the image like a figure, and sit next to the still figure they set in motion. Each is made by a script from the project's stored data, small enough to load quickly (about 2 MB at most).

## Diagrams (Mermaid)

Use Mermaid for structure and flow: parts and their dependencies, data flow, the steps of a process, states. Use a generated image for anything with data, geometry or scale.

- Kind: `flowchart LR` for a pipeline, a data flow or a short loop; `flowchart TB` for layers, hierarchies and longer loops (never `TD`); `sequenceDiagram` for messages between processes over time; `stateDiagram-v2` for states.
- At most about 12 nodes. Split a larger picture into two diagrams.
- Node ids are short lowercase words (`store`, `pool`); labels are in double quotes, sentence case, at most about four words per line and three lines, with `<br/>` for a line break. Edge labels are lowercase.
- `subgraph` for a layer or stage, with a quoted title.
- Solid arrows `-->` for calls and data, dashed `-.->` for a loop back or an optional path. Label an edge only when the arrow alone is ambiguous.
- Colours: every diagram starts with this one line, so all read the same on light and dark pages (white text on blue nodes, grey lines and titles). No other colours, `classDef` or `style`:
  `%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#1f5f99", "primaryTextColor": "#ffffff", "primaryBorderColor": "#4a90d9", "lineColor": "#75808f", "tertiaryTextColor": "#75808f", "titleColor": "#75808f", "clusterBkg": "transparent", "clusterBorder": "#75808f", "edgeLabelBackground": "transparent"}}}%%`
- ASCII labels in files that must be ASCII.
- One sentence before the diagram says what it shows; the text after it explains it. The doc must still make sense without the diagram.

## Template

```markdown
# <Doc name>

<What this doc covers and for whom.> See also [<related doc>](<path>).

## Contents            (docs over ~300 lines)

## <Section>

<Text.> Table 1 lists the values; Figure 1 shows the result:

**Table 1: <Title>.**

| <Name> | <Value (unit)> |
| :--- | :---: |

![<Short description>](<path>)

**Figure 1: <Title, with conditions>.** <The finding to take away.>

- Marks: <what points, lines, colours and markers mean>.
- Left: <what the left panel plots>.
- Right: <what the right panel plots>.

*Data:* <link or command>
```
