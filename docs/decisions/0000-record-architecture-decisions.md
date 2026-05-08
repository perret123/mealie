---
status: "accepted"
date: 2026-05-08
decision-makers: Mealie AAC-foundation team
consulted: arc42 chapter 9 authors
informed: future contributors
---

# Record architecture decisions

## Context and Problem Statement

Mealie has accumulated structural decisions across years of development — choosing FastAPI over Flask, SQLAlchemy 2.x over 1.x, an OpenAI integration as a single service module, a Nuxt SPA over a server-rendered template, layered package structure, etc. — but those decisions live only in commit messages and contributors' heads. Future contributors cannot reconstruct the *why* behind a structural choice without reading the change that introduced it (and often the surrounding discussion is lost). When a maintainer asks "why is the OpenAI client only in `mealie/services/openai/openai.py`?", the only reliable answer today is `git log`.

This ADR establishes the practice of recording architectural decisions in a written, durable, immutable form so they are reviewable, searchable, and survive contributor turnover.

## Decision Drivers

* **Reviewability before merge.** A reviewer should be able to challenge the rationale before code lands, not after it solidifies.
* **Onboarding speed.** A new contributor should be able to read the latest 3–5 ADRs to grasp the structural shape of the codebase, without spelunking commit history.
* **Tool-friendly format.** The format must be greppable, parseable by linters/CI, and renderable in the existing mkdocs site.
* **Low friction.** Authoring an ADR must take minutes, not hours; otherwise nobody will write them.

## Considered Options

* **(a) No formal records** — keep relying on commit messages and Discord/issue threads.
* **(b) Free-form prose in `CONTRIBUTING.md`** — a "decisions" section appended over time.
* **(c) MADR v4 ADRs in `docs/decisions/`** — one file per decision, canonical headings, frontmatter, monotonic numbering.

## Decision Outcome

Chosen option: **(c) MADR v4 ADRs in `docs/decisions/`**, because it is the only option that is (i) reviewable as part of a PR, (ii) machine-parseable for CI lint checks, and (iii) self-indexing. Options (a) and (b) lose context as soon as the relevant participants move on; (b) additionally encourages drift because there is no number, no template, and no "supersedes" relationship between successive decisions.

We adopt MADR v4 (Markdown Architectural Decision Records, 4.0.0, 2024-09-17 — current at the time of this ADR; spec: https://adr.github.io/madr/) verbatim, including the elevated `### Confirmation` sub-section. File names use the canonical numbered form: `NNNN-short-slug.md`. The first ADR is this one (`0000-record-architecture-decisions.md`); subsequent ADRs increment monotonically.

### Consequences

* Good, because the shape of every ADR is consistent — readers learn the structure once and can navigate any ADR.
* Good, because the numbered, immutable form supports `superseded by ADR-NNNN` chains.
* Good, because tooling (MADR-aware linters, the `document-decision` skill in `.claude/skills/document-decision/`) hooks on the canonical heading names.
* Bad, because writers must remember the exact MADR v4 heading names (`Context and Problem Statement`, `Decision Outcome`, `Confirmation` at `###` under Decision Outcome) — a CI lint mitigates.
* Bad, because the canonical form imposes structure on small decisions that might otherwise have been a single sentence — accepted; small decisions often hide the larger trade-offs they imply.

### Confirmation

* Reviewers must reject any PR introducing structural change (new package, layer crossing, new external dependency, new framework) without an accompanying ADR. Codified in `AGENTS.md` `## Architecture decisions`.
* CI lints `docs/decisions/*.md` for the required MADR v4 headings (`## Context and Problem Statement`, `## Considered Options`, `## Decision Outcome`) and frontmatter fields (`status`, `date`, `decision-makers`). The lint job is added in step 1.5 of the AAC-foundation exercise.
* The `document-decision` skill in `.claude/skills/document-decision/SKILL.md` is the authoring template; agents and humans alike use it.

## Pros and Cons of the Options

### (a) No formal records

* Good, because zero authoring overhead.
* Bad, because rationale is unreviewable; reviewers can only challenge the code, not the *why*.
* Bad, because new contributors cannot self-onboard on structural questions.
* Bad, because conflicting later decisions cannot be linked back ("this supersedes …") — there is no first decision to supersede.

### (b) Free-form prose in `CONTRIBUTING.md`

* Good, because authoring is light.
* Neutral, because it is greppable, but not parseable.
* Bad, because a single growing file develops drift; later sections silently contradict earlier ones with no `superseded` machinery.
* Bad, because the format is per-author; reviewers cannot rely on a checklist.

### (c) MADR v4 ADRs in `docs/decisions/`

* Good, because canonical headings make CI lints possible.
* Good, because immutable + numbered + supersession-aware — the lifecycle is encoded.
* Good, because the existing mkdocs site renders Markdown ADRs out of the box (`mkdocs.yml`).
* Neutral, because authors must follow the MADR v4 template; mitigated by the `document-decision` skill.
* Bad, because boilerplate may discourage tiny decisions from being recorded — accepted.

## More Information

* MADR v4 spec: https://adr.github.io/madr/
* MADR template (canonical): https://github.com/adr/madr/blob/develop/template/adr-template.md
* In-repo authoring rules: [`.claude/skills/document-decision/SKILL.md`](../../.claude/skills/document-decision/SKILL.md)
* arc42 chapter 9 pointer: [`docs/arc42/09-architecture-decisions.md`](../arc42/09-architecture-decisions.md)
