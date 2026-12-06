# Decision Records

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
| [0001](0001-record-architecture-decisions.md) | Record Architecture Decisions | Accepted |
| [0002](0002-serving-environment.md) | Serving Environment: vLLM and Qwen3.5-9B on an NVIDIA A40 | Accepted |
| [0003](0003-decision-record-and-gate-config-schemas.md) | Decision Record and Gate Configuration Schemas | Accepted |
| [0004](0004-documentation-site.md) | Documentation Site: Zensical, Built from the Repository Root, on GitHub Pages | Accepted |
| [0005](0005-run-log.md) | Run Log: Every Attempted Run, With Its Code Version | Accepted |
| [0006](0006-reproduction-pilot.md) | Reproduction Pilot: Pre-Registered Plan and Decision Rules | Accepted |
| [0007](0007-varied-load-follow-up-pilot.md) | Follow-Up Pilot: Varying Server Load | Accepted |
| [0008](0008-high-load-pilot.md) | High-Load Pilot: One Edge at 10 to 15 Running Requests | Accepted |
| [0009](0009-constant-load-pilot.md) | Constant-Load Pilot: One Edge at 15 Running Requests | Accepted |
| [0010](0010-reasoning-under-load-pilot.md) | Reasoning Under Load: Every Pilot Edge, With the Margin at Each Swap | Accepted |
| [0011](0011-verdict-first-pilot.md) | Verdict-First Pilot: Build-Warnings With the Verdict Before the Reasoning | Accepted |
