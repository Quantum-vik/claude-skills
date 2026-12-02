# Sections

The default outline for a 6–15 page HLD: a trimmed architecture description built from arc42, C4, Google design docs,
ISO/IEC/IEEE 42010, SEI Views and Beyond, AWS/Azure Well-Architected, and the HashiCorp, Squarespace and Uber RFC
templates. Four Parts, fourteen numbered sections, one optional appendix. Subsections stay inside their section;
they never become new chapters.

## The boundary: what an HLD is not

| Belongs in the HLD | Goes to the LLD (or nowhere) |
|---|---|
| System boundary, users, external systems | Class diagrams, attributes, methods; C4 code level |
| Containers (apps, data stores) and their responsibilities | Per-class method signatures and pseudocode, except a novel algorithm |
| Technology choices and how containers talk | A full API or schema paste; sketch only the contract that carries a trade-off |
| Data ownership, store type, rough shape and volume, replication or sharding strategy | Column types, lengths, defaults, indexes, DDL |
| A few runtime scenarios at system or container level | Object-interaction sequences; error handling inside a module |
| Deployment of containers onto infrastructure for the environments that matter | Unit-test plans, function design, program specifications |
| Measurable quality targets and trade-offs | A step-by-step implementation plan |
| External interface behaviour that affects the architecture | Every interface; examples or simple signatures are enough |

HashiCorp asks for the rough API and package change surface so reviewers see how much code moves; that is the
outer edge. It is still not signatures and DDL.

## Part A — Context

| # | Section | What goes in | What stays out | Diagram | Sources |
|---|---|---|---|---|---|
| 1 | Document control | Approvers per concern with “yes” / “not yet, because …”; revision history. Title, status, owners and date are on the cover | Meeting minutes | — | [Squarespace](https://slab.com/library/templates/squarespace-rfc-template/), [HashiCorp](https://www.hashicorp.com/en/how-hashicorp-works/articles/rfc-template), [Squarespace process](https://engineering.squarespace.com/blog/2019/the-power-of-yes-if) |
| 2 | Overview | What is being built and why now, in one or two paragraphs, for a reader who stops here; the decision asked for | Technology detail beyond the one-line shape | — | Squarespace overview, HashiCorp summary |
| 3 | Context and scope | The system as a black box: users, external systems, what crosses the boundary; in / out of scope | Protocols on the diagram, internals | **System context** (archify `architecture`) | [arc42 §3](https://docs.arc42.org/section-3/), [C4 context](https://c4model.com/diagrams/system-context), [Google](https://www.industrialempathy.com/posts/design-docs-at-google/) |
| 4 | Goals and non-goals | Measurable outcomes; plausible goals deliberately refused | “Must not crash” as a non-goal | — | Google, Squarespace |
| 5 | Constraints, assumptions and dependencies | Limits not chosen, facts relied on, systems needed and whether their owners know | Wishes | — | [arc42 §2](https://arc42.org/overview/), Squarespace dependencies |

## Part B — Architecture

| # | Section | What goes in | What stays out | Diagram | Sources |
|---|---|---|---|---|---|
| 6 | Solution strategy | The three to five decisions that shape the rest, each with its trade-off | The full decision log (section 11) | — | arc42 §4, Google design overview |
| 7 | Structure | Containers, responsibility, technology, owner, how they communicate. A component view only for a risky or surprising container | Classes, modules, clustering and failover (that is deployment) | **Container** (archify `architecture`); component only by exception | [arc42 §5](https://docs.arc42.org/section-5/), [C4 container](https://c4model.com/diagrams/container), [C4 component](https://c4model.com/diagrams/component) |
| 8 | Behaviour | Two or three architecturally significant scenarios: main flow, one failure, one async path. State or lifecycle only when start, stop or failure is architectural | Object-level sequences, error handling inside a module, entity lifecycles | archify `sequence`; `lifecycle` by exception; `workflow` for a process | [arc42 §6](https://docs.arc42.org/section-6/), [C4 dynamic](https://c4model.com/diagrams/dynamic) |
| 9 | Deployment | Containers mapped onto infrastructure for the environment that matters: regions, zones, networks, managed services, instance counts, scaling | Every environment when they do not differ | **Deployment** (archify `architecture` with region / security-group boundaries) | [arc42 §7](https://docs.arc42.org/section-7/), [C4 deployment](https://c4model.com/diagrams/deployment) |
| 10 | Data and integrations | Which container owns which data, store type, rough shape and volume, retention; every external call with its style and failure behaviour | DDL, column types, full payloads | archify `dataflow` (optional) | Google, arc42 §3 partner table |
| 11 | Alternatives and decisions | Realistic options rejected and why; accepted decisions with status and consequence, linking full ADRs | Full ADR text | — | Google, HashiCorp, [Nygard ADR](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions), [arc42 §9](https://docs.arc42.org/section-9/) |

## Part C — Quality attributes

| # | Section | What goes in | What stays out | Diagram | Sources |
|---|---|---|---|---|---|
| 12 | Quality scenarios | Top three to five attributes as stimulus → response → measure: performance, availability/SLO, security and privacy, observability, cost, compliance | Pillar essays, benchmark reports, the full scenario catalogue | — | [arc42 §10](https://docs.arc42.org/section-10/), [AWS](https://docs.aws.amazon.com/wellarchitected/latest/framework/definitions.html), [Azure](https://learn.microsoft.com/en-us/azure/well-architected/pillars) |
| 13 | Risks, debt and open questions | What could make it fail, shortcuts knowingly taken, unresolved questions with owner and date | Generic risks that apply to every project | — | arc42 §11, Squarespace risks |

## Part D — Delivery

| # | Section | What goes in | What stays out | Diagram | Sources |
|---|---|---|---|---|---|
| 14 | Rollout and capacity | Milestones with exit criteria, who moves first, migration of consumers, expected peak and first bottleneck, backout | Sprint plans, task lists | Mermaid `gantt` (optional) | Squarespace timeline, [Uber rollout and load testing](https://blog.pragmaticengineer.com/rfcs-and-design-docs/) |

## Appendix

Glossary, only when a term would otherwise be misread (arc42 §12). Drop it before you drop a diagram.

## When the outline bends

- No fixed view set is universal (SEI, ISO 42010): a view earns its place by answering a stakeholder concern. Keep
  every section heading, but one line (“No new deployment: runs in the existing cluster”) is a valid section.
- An incremental change (1–3 pages in Google's terms) still uses the skeleton; sections 9–10 often collapse to one
  line each.
- Rollout, operations and open questions are absent from the architecture standards; company RFCs carry them.
  Keep them: they are what approvers ask about.
