# Diagrams

Sources live in the document's `diagrams/` folder and appear in the PDF through `<div class="dia" data-src="<file>">`
inside a `<figure>`. `build.py` renders each one and inlines it, so the PDF is self-contained.

| File name | Renderer |
|---|---|
| `<letter><n>_<topic>.<type>.json` (`a1_context.architecture.json`, `b2_checkout.sequence.json`) | archify; `<type>` is `architecture`, `sequence`, `dataflow`, `lifecycle` or `workflow` and is passed to archify |
| `<letter><n>_<topic>.mmd` | Mermaid 10.9.1, neutral theme, `securityLevel: 'strict'` (`<br/>` in labels still works; scripts and click handlers do not) |
| `<letter><n>_<topic>.dot` | Graphviz `dot` |

The letter is the Part (`a` Context, `b` Architecture, `c` Quality, `d` Delivery) and matches the figure number in
the caption: `b2_…` is `Figure B2`.

## Which view, which type

| HLD view | Section | Tool | Notes |
|---|---|---|---|
| System context (C4 level 1) | 3 | archify `architecture` | Required. The system as one box; people and external systems around it; relationship labels say what, not which protocol |
| Container (C4 level 2) | 7 | archify `architecture` | Required. Apps and data stores, technology in the sublabel, labelled communication |
| Component (C4 level 3) | 7 | archify `architecture` | Only for a container that is risky or surprising |
| Code (C4 level 4) | — | never | Classes and tables are LLD |
| Key runtime scenario | 8 | archify `sequence` | Container-level participants, ≤ 7 of them, ≤ ~12 messages; split by phase with `segments` |
| State or lifecycle | 8 | archify `lifecycle` | Only when start, stop or failure is architectural; entity lifecycles are LLD |
| Process, runbook, approval flow | 8, 14 | archify `workflow` | Lanes are actors, columns are phases |
| Deployment | 9 | archify `architecture` with `boundaries` | `region` and `security-group` boundaries for regions, VPCs, subnets |
| Data flow, lineage, integrations | 10 | archify `dataflow` | Stages left to right: sources → transit → stores → consumers |
| Timeline | 14 | Mermaid `gantt` | Short task names (`M1`), detail in the milestone table |
| Anything else (mind map, quadrant, ERD sketch) | — | Mermaid or Graphviz | Mermaid `flowchart`/`mindmap`; ERDs in Graphviz with `shape=plaintext` HTML-table nodes |

## archify loop

Archify lives at `$ARCHIFY_HOME` (default `~/.claude/skills/archify`); its `SKILL.md` "Fast authoring path" is the
authoring guide. Read one schema in `schemas/`, `schemas/common.schema.json` and one matching example in
`examples/` before writing a spec; write fresh IDs and wording.

1. Write the spec with `"meta": { "title": "…", "quality_profile": "showcase" }`. Omit `subtitle`, `views`,
   `animation`, `visual_preset` and `cards`: the PDF shows only the diagram SVG and its legend; cards are viewer
   chrome and never reach the page, so put that content in the section's table.
2. Validate:
   `node $ARCHIFY_HOME/bin/archify.mjs validate <type> diagrams/<file>.json --quality showcase`
   Done at `ok … 9 artifact checks; composition showcase: 0 errors, 0 warnings`.
3. On a failure, change only the diagnosed subject using one of its `Fix:` suggestions, then validate again. One
   fix per round; add `fromSide`/`toSide`, `labelDy`, `labelSegment`, `route` or `via` only when a diagnostic asks.
   Stop after two rounds without improvement and simplify the diagram instead (fewer edges, fewer labels).
4. Build. `build.py` runs `archify deliver` for each spec (quality from `meta.quality_profile`, default
   `showcase`) and stops with archify's own diagnostics on failure.

## How an archify spec becomes a figure

`deliver` writes archify's standalone viewer HTML to `_build/archify/<name>.html`. `print.mjs --archify-svg` opens it
in headless Chromium with `?theme=light`, calls the viewer's own SVG export (`Archify.exportMenu.run('svg')`, the
"Download SVG" path, which embeds the fonts and resolves the theme variables) and captures the blob instead of
downloading it. It then forces `data-theme="light"`, removes the grid background, sets `--bg` to white, and crops the
`viewBox` to the drawn content plus 10 px. `build.py` embeds the result as an `<img>` data URI: archify's SVG carries
document-wide `<style>` rules, and an image keeps them from restyling the page or each other. The PDF stays vector
(text becomes embedded glyphs; there are no raster images). The extracted SVG is kept in `_build/archify/<name>.svg`.

## archify limits (keep specs inside these)

| Type | Limit |
|---|---|
| all | `meta.quality_profile: "showcase"` needs 0 composition errors and 0 warnings |
| all | At most 12 primary nodes; one obvious main path; remove low-value edges before adding routing controls |
| all | `cards[].dot` is one of `cyan`, `emerald`, `violet`, `amber`, `rose`, `orange`, `slate` (cards do not print anyway) |
| all | Component types: `frontend`, `backend`, `database`, `cloud`, `security`, `messagebus`, `external` |
| `architecture` | Grid of 330 × 170 px with 190 × 64 boxes: `pos` x in 40, 370, 700, 1030…; y in 60, 230, 400… Three columns print best |
| `architecture` | A boundary is the bounding box of the nodes it `wraps`: any other node inside that box looks inside it, and validation does not catch it. Keep outside nodes in their own row or column |
| `architecture` | Two labelled edges entering one side of a node collide; route one with `fromSide`/`toSide` or `labelSegment: 0` |
| `sequence` | Message `y` starts at 160 and steps by ≥ 28; `meta.viewBox` height ≥ 480; participant sublabel ≤ ~24 characters; `column_fit: "spread"` for 6+ participants |
| `dataflow` | At most two labelled flows on one side of a node; fewer rows keep the stage lanes short |
| `workflow` | New specs use `schema_version: 2`; ≤ 5 columns |
| `lifecycle` | Phase columns 0–4 on the main rail; event/terminal column N in 0–2 sits under main column N + 2 |

## Sizing

The page text area is about 182 mm wide. Archify text is 7–12 px in a ~1000 px canvas, so it prints at roughly
4–6 pt at full width: readable, but every millimetre counts.

1. Give context, container and data-flow figures `style="--w:160mm"` to `170mm`.
2. Avoid `--h` on archify figures unless they are tall (workflow); a height cap on a wide figure shrinks its text.
3. Make the spec compact rather than the figure small: three columns, fewer rows (a `dataflow` with rows 0–2 is far
   shorter than one with rows 0–3), short sublabels.
4. `lifecycle` and four-column `architecture` diagrams run ~1250 px wide; split them or move detail to a table.

Mermaid: wide flowcharts shrink to fit and their text gets small. When labels are hard to read on the page:

1. switch `LR` to `TD` so the diagram grows down, not across;
2. cap it with `style="--w:150mm"` or `style="--h:120mm"` on the `.dia` div;
3. split it into two figures.

Sequence diagrams in Mermaid: 5 or fewer participants, about 12 messages. Gantt: short task names (`M1`) and
`tickInterval 1month` so axis labels do not overlap.

## Errors

| Message | Cause |
|---|---|
| `archify errors … <file>: <diagnostic>` | Validation or delivery failed; the archify diagnostic and its `Fix:` follow |
| `name it <letter><n>_<topic>.<type>.json` | The second-to-last suffix is not an archify type |
| `not valid JSON` | Syntax error in the spec |
| `archify not found at …` | The skill is not installed there; install it or set `ARCHIFY_HOME` |
| `archify SVG extraction failed` | The viewer HTML did not expose `Archify.exportMenu` (an archify version change); open `_build/archify/<name>.html` and check |
| `Mermaid errors: <file>: …` | Parse error. Common causes: unquoted text with `()`, `:` or `#` in a node label (wrap it in quotes: `A["calls f(x)"]`), and `end` used as a node id |
| `Graphviz (<file>) failed` | `dot` syntax error; its message follows |
| `Diagram paths must stay inside …` | `data-src` used `..` or an absolute path; diagrams live in the document's `diagrams/` |
| `Template placeholders left` | A `⟦…⟧` remains in the HTML or a diagram source. The scan runs after HTML comments and `<script>`s are removed, so a `⟦…⟧` inside `<!-- … -->` does not fail |
| `Contents rows without an <h2\|h3 id>` | A `data-for` has no `h2`/`h3` with that `id` (any attribute order, either quote style, any tag case) |
| `Heading ids used more than once` | Two headings share an `id`; each contents row must point at one heading |
| `Could not find the page of` | The heading exists but its invisible page marker did not reach the pass-1 PDF text; check the heading is not hidden, clipped or inside a figure |
| `… timed out after …s` | Chromium, archify or a page load hung (for example the Mermaid CDN is unreachable) |
