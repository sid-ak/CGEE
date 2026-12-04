# Decision records

Architecture decision records (ADRs) explain why the project made a significant choice: what was decided, what else was considered, and what follows from it. The rest of the documentation describes what the system does; the reasons live here, once, and other documents link to them.

## Conventions

- One decision per file, named `NNNN-short-title.md` with a four-digit number in order of creation.
- Each record follows [template.md](template.md).
- A record is Accepted when it is written, because it records a decision that has already been made.
- A record is not rewritten afterwards. A changed decision gets a new record, and the old one's status becomes "Superseded by NNNN".
- A decision that a task issue asks for (a "decision note") is written as an ADR in that task's pull request.

These are different from the decision records in `schemas/`, which are the per-transition routing records the experiment writes.

## Index

| ADR | Title | Status |
| --- | --- | --- |
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-serving-environment.md) | Serving environment: vLLM and Qwen3.5-9B on an NVIDIA A40 | Accepted |
| [0003](0003-decision-record-and-gate-config-schemas.md) | Decision record and gate configuration schemas | Accepted |
| [0004](0004-documentation-site.md) | Documentation site: Zensical, built from the repository root, on GitHub Pages | Accepted |
