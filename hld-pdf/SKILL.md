---
name: hld-pdf
description: Build an A4 PDF in the house HLD format (cover table, contents with page numbers, blue Part bars, a 14-section high-level design skeleton, archify architecture/sequence/dataflow figures, page footer) from one HTML source. Use when asked for an HLD, high-level design, architecture document, system design document, solution design, or a design doc as a PDF "in the HLD format". Diagrams are drawn with the archify skill; Mermaid and Graphviz cover the rest.
---

# HLD PDF

One HTML file → one A4 PDF. Same family as `lld-pdf` (same CSS, cover, contents, Part bars, footer, build-and-check
loop), with a high-level outline and archify diagrams. The format is fixed: the CSS and skeleton live in
`assets/template.html`, the build in `scripts/`. You write content; you never restyle.

Kit (paths relative to this skill's folder, `~/.claude/skills/hld-pdf/`):

| File | Role |
|---|---|
| `assets/template.html` | Starting document: house CSS, HLD cover, the 14-section skeleton; every placeholder is `⟦what goes here⟧` |
| `assets/diagrams/` | Example archify specs (`a1_context.architecture.json`, `b1_container.architecture.json`) and a Mermaid Gantt (`d1_rollout.mmd`) |
| `scripts/build.py` | Renders archify, Mermaid and Graphviz figures, inlines them, prints twice to fill page numbers, reports sparse pages |
| `scripts/print.mjs` | Chromium over CDP: prints the PDF; with `--archify-svg`, pulls the light-theme SVG out of archify's HTML |
| `reference/sections.md` | The skeleton: what each section holds, what stays out (LLD material), which diagram, sources |
| `reference/components.md` | Every component, its markup and when to use it; layout levers |
| `reference/diagrams.md` | Which archify type for which view, the validate loop, archify limits, sizing, Mermaid/Graphviz fallback |

Needs `chromium`, `node` ≥ 22, `pdftotext`/`pdfinfo`/`pdftoppm` (poppler), `dot` (only for `.dot` figures), the
archify skill (only for `.json` figures; default `~/.claude/skills/archify`, override with `ARCHIFY_HOME`), and
internet (Mermaid loads from jsdelivr).

## Steps

1. **Gather the facts first.** Read the PRD, tickets, existing code and docs. Every number, name and owner in the
   PDF comes from a source you opened; a fact you could not confirm goes in section 13 as an open question.
   Done when you can name the source of every table row you plan to write.
2. **Place the source.** Create a folder where the repo keeps its design docs (for example `HLD/<system>/`); with
   no convention, beside the related docs; ask when neither is obvious. Copy `assets/template.html` there as
   `<name>.html` and create `diagrams/` beside it.
3. **Write the content** into the copy, section by section, following `reference/sections.md`:
   - Cover: `.tag`, `h1`, `.sub`, and the `table.meta` rows (ticket, status, owners, date + version, approvers,
     audience, scope with what is *not* covered, related documents).
   - Keep the four Parts and fourteen sections; a section that does not apply says so in one line rather than
     disappearing. The glossary appendix is optional: drop it before you drop a diagram.
   - Stay at container level. Class design, schemas, endpoint field lists and pseudocode belong in an LLD; point
     at it from the cover's Related row.
   Done when every section has its lead, every contents row matches its `h3`, and no `⟦…⟧` placeholder remains (the build
   fails on any left in the HTML or a diagram source, ignoring HTML comments; ordinary `[brackets]` are fine).
4. **Draw the figures** following `reference/diagrams.md`: archify specs as
   `diagrams/<letter><n>_<topic>.<type>.json` (system context and containers are required), Mermaid `.mmd` or
   Graphviz `.dot` for what archify does not cover. Validate each archify spec until it reports 0 errors and
   0 warnings, applying one diagnosed fix per round. Reference each from `<div class="dia" data-src="…">` inside a
   `<figure>` with a `<figcaption>`. Done when every spec validates clean.
5. **Build:**
   `python3 ~/.claude/skills/hld-pdf/scripts/build.py <name>.html <Name-HLD>.pdf --footer "<System> HLD · MV-1234"`
   It exits non-zero on an archify validation or delivery failure, a Mermaid or Graphviz error, a leftover `⟦…⟧`
   placeholder, a contents row whose heading it cannot place, a diagram path outside `diagrams/`, or a timeout. The
   document's own `<script>`s are dropped before printing.
6. **Check every page.** `pdftoppm -r 60 -png <pdf> <scratch>/p` and look at each PNG. Done when:
   - the build succeeded and every contents row has a page number;
   - no page except the last is mostly empty (the build lists pages under 120 words), and no page ends with a
     large gap before a figure that moved to the next page;
   - diagrams are light-themed, their text is readable, and nothing runs past the right margin;
   - no Part bar or heading (with or without its lead) sits alone at the bottom of a page.
   Fix layout with the levers in `reference/components.md` (table before figure, `--w`/`--h`, page break), rebuild,
   and look again.
7. **Deliver** the PDF path and page count. Keep the `.html` and `diagrams/` beside the PDF so it can be rebuilt;
   `_build/` holds intermediates (archify viewer HTML and extracted SVGs in `_build/archify/`).

## House style

- Lead each section with its answer in a `p.lead`; then tables, figures, short paragraphs.
- Tables over prose for anything compared, listed or measured; `thead` on every table so it repeats across pages.
- Every goal and quality scenario carries a number with a unit; every decision carries its status.
- `.note` for a takeaway or the decision asked for, `.warn` for a risk or a known gap; one or two per section at most.
- 6–15 pages. Longer means LLD material crept in, or ADRs and catalogues belong outside the PDF.
