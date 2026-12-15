# claude-skills

Personal [Claude Code](https://docs.claude.com/en/docs/claude-code) skills. Each folder is one skill.

| Skill | What it does |
|---|---|
| [`lld-pdf`](lld-pdf/) | Builds an A4 PDF in a fixed LLD / tech-spec format (cover table, contents with page numbers, Part bars, numbered sections, Mermaid and Graphviz figures, page footer) from one HTML source |
| [`hld-pdf`](hld-pdf/) | Builds an A4 PDF in the same house format for a high-level design: a 14-section outline (context, architecture, quality attributes, delivery) drawn from arc42, C4 and design-doc practice, with system-context, container, sequence, deployment and data-flow figures rendered by the [archify](https://github.com/tt-a1i/archify) skill as vector SVG |
| [`api-contract`](api-contract/) | Writes an API contract as an A4 PDF in the same house design as `lld-pdf` (conventions, shared shapes, endpoint summary, one section per endpoint with real captured requests and responses, jobs and events, end-to-end flows drawn as sequences, edge cases, FE/BE mismatches, open questions) from the code, with a checker for missing sections, placeholders and leaked secrets. Uses `lld-pdf`'s build, so keep both folders |
| [`stacked-prs`](stacked-prs/) | Splits one large change into a stack of small dependent PRs under a line cap: plans the layers, checks Python import order and cycles between PRs, writes a stack document a new session can work from (per-file change summaries, dependency reasons), cuts the branches without touching the working tree, verifies each branch, merges fixes upward, and tracks the stack afterwards (commits per PR, sync needed, drift, review threads, CI) |
| [`lean-tests`](lean-tests/) | Writes tests by extending the suite's existing ones: each new behaviour finds its neighbour test and becomes a parametrize row, an assertion or a fixture variant, with a new test only when nothing reaches the code path. Also trims a bloated suite by grouping tests per code path, merging and accounting for every removal |
| [`cleanup-comments`](cleanup-comments/) | Removes the inline comments a change added and shortens its docstrings to one line, keeping directives, licences and docstrings read at runtime. For Python, a script lists the added comments and proves the code is unchanged by comparing syntax trees |

## Install

Link a skill into your skills folder:

```sh
git clone https://github.com/Quantum-vik/claude-skills.git ~/WorkPersonal/claude-skills
ln -s ~/WorkPersonal/claude-skills/lld-pdf ~/.claude/skills/lld-pdf
ln -s ~/WorkPersonal/claude-skills/hld-pdf ~/.claude/skills/hld-pdf
ln -s ~/WorkPersonal/claude-skills/api-contract ~/.claude/skills/api-contract
ln -s ~/WorkPersonal/claude-skills/stacked-prs ~/.claude/skills/stacked-prs
ln -s ~/WorkPersonal/claude-skills/lean-tests ~/.claude/skills/lean-tests
ln -s ~/WorkPersonal/claude-skills/cleanup-comments ~/.claude/skills/cleanup-comments
```

Each skill's `SKILL.md` lists what it needs installed.

## License

[MIT](LICENSE)
