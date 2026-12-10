---
name: api-contract
description: Write an API contract as an A4 PDF in the house LLD design (cover table, contents with page numbers, blue Part bars; conventions, shared data shapes, endpoint summary, one section per endpoint with real captured requests and responses, background jobs and events, end-to-end flows drawn as sequences, edge cases, FE/BE mismatches, unresolved questions, verification) from the code itself. Use when asked for an API contract, an API spec for the frontend team, endpoint documentation of a feature, or a document "in the API contract format".
---

# API contract

One feature → one HTML source → one A4 PDF that a frontend and a backend team can build against without asking each
other. The content format is fixed in `assets/template.html`; the design is `lld-pdf`'s (same CSS, cover, contents,
Part bars, footer, build). You write content from the code and from real responses; you never invent fields, rules
or business logic, and you never restyle.

Kit (paths relative to `~/.claude/skills/`):

| File | Role |
|---|---|
| `api-contract/assets/template.html` | Starting document: the house CSS, cover, contents and all 11 sections in four Parts, every placeholder written `⟦what goes here⟧` |
| `api-contract/assets/diagrams/c1_flow.mmd` | Example flow figure (Mermaid `sequenceDiagram`) |
| `api-contract/reference/sections.md` | What each section must contain, and the rules for its tables and bodies |
| `api-contract/reference/capturing.md` | How to capture real requests and responses safely (read-only live, writes rolled back, redaction) |
| `api-contract/scripts/check.py` | Lints the HTML: sections and contents rows present, section 3 and the endpoint blocks match, every endpoint part present, no placeholder left, no secret leaked |
| `lld-pdf/scripts/build.py` | Renders the figures and prints the PDF (contents page numbers, footer) |
| `lld-pdf/reference/components.md` | Every component of the design, its markup, and the sizing levers for layout fixes |
| `lld-pdf/reference/diagrams.md` | Mermaid conventions, sizing, build errors |

Needs the `lld-pdf` skill installed beside this one, with what its `SKILL.md` lists (`chromium`, `node` ≥ 22, poppler,
internet for the Mermaid CDN), and `python3` (3.9+). Capturing needs a running local or sandbox copy of the service,
never production.

## Steps

1. **Scope the endpoints.** List every route of the feature from the URL config (method, path, view) and every
   existing endpoint, background job and event it depends on. Show the user the endpoint summary (section 3) and
   wait for confirmation before writing the rest. Done when the user has confirmed the list.
2. **Gather the facts from code.** For each endpoint read the view, the request serializer / validator, the
   service or business-logic functions it calls, the error classes it can raise, and the frontend code that calls
   it. Every row you write needs a source you opened; anything you could not confirm goes to section 10
   (Unresolved questions), not into the contract as a claim. For many endpoints, split the reading across
   parallel agents by endpoint group, each returning facts plus file references.
3. **Capture real responses** following `reference/capturing.md`: read-only calls against a local or sandbox copy;
   writes inside a transaction that is rolled back; every token read from a file and never printed; secrets in
   bodies redacted. Mark anything you could not capture "(from code, not captured)".
4. **Place the source.** Create a folder where the repo keeps design docs (for example `docs/<feature>/` or
   `LLD/<feature>/`); with no convention, beside the feature's other docs; ask when neither is obvious. Copy
   `assets/template.html` there as `<feature>-api-contract.html`, create `diagrams/` beside it, and copy
   `assets/diagrams/c1_flow.mmd` into it (the template's flow figure points at it).
5. **Write the content** section by section, following `reference/sections.md` and using only the components in
   `lld-pdf/reference/components.md`. Each endpoint is one block headed `<h4 id="e4-N">` (feature) or
   `<h4 id="e5-N">` (existing), linked from its section-3 row. Done when every endpoint in section 3 has its block
   and no `⟦…⟧` placeholder remains.
6. **Draw each flow** in section 7 as a Mermaid `sequenceDiagram` in `diagrams/c<n>_<flow>.mmd` (participants:
   the screen, the API, workers, external services; arrows labelled with the call or job and its key payload;
   steps inside one participant as a `Note over` of 25 characters or fewer; keep the `%%{init…}%%` line from
   `assets/diagrams/c1_flow.mmd`), referenced from a `<figure>` captioned `Figure C<n>`; rename the copied
   `c1_flow.mmd` and its `data-src` to the flow's name. Done when every flow table in section 7 has its figure and no `⟦…⟧` is left in `diagrams/`.
7. **Check:** `python3 ~/.claude/skills/api-contract/scripts/check.py <file>.html`. Fix and re-run until it passes.
8. **Build:**
   `python3 ~/.claude/skills/lld-pdf/scripts/build.py <file>.html <Feature-API-Contract-MV-1234>.pdf --footer "<Feature> API contract · MV-1234"`
   It exits non-zero on a Mermaid error, a leftover placeholder, a contents row it cannot place, or a timeout.
9. **Check every page.** `pdftoppm -r 50 -png <pdf> <scratch>/p` and look at each PNG. Done when every contents row
   has a page number, no table or code block runs past the right margin, no Part bar or heading sits alone at a page
   bottom, and no page but the last is mostly empty. Fix layout with the sizing levers in
   `lld-pdf/reference/components.md` (column widths, diagram `--w`/`--h`), rebuild, look again.
10. **Deliver** the PDF path and page count, the number of endpoints, mismatches (M) and unresolved questions (Q),
    and which responses were captured live, rolled back, or taken from code. Keep the `.html` and `diagrams/`
    beside the PDF so it can be rebuilt.

## House style

- Describe the code as it is today, including its warts. A behaviour that looks wrong is documented as it is and
  listed in section 9 or 10; the contract never describes the fix as if it existed.
- Tables over prose for anything listed, compared or mapped. Every table that states a fact about the code has a
  `Source` column or a `Sources:` line under it with file paths and function names.
- Captured bodies are real. Trim long ones with `…` and say "(trimmed)". Show stack traces as `"…"`.
- Exact values: status codes, error messages verbatim, field names as `<code>`, defaults, enums, limits with units.
- Name the request and response fields the frontend needs; never pad a section with fields nobody reads.
- Mismatches (section 9) are FE ↔ BE gaps with their effect; unresolved questions (section 10) are decisions to
  make, security and authorization gaps first. Neither proposes business logic the user has not described.
- `.note` for a takeaway, `.warn` for a risk the frontend must handle; one per section at most.
