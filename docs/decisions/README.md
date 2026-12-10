# Decision Records

Architecture decision records (ADRs) explain why the project made a significant choice: what was decided, what else was considered, and what follows from it. The rest of the documentation describes what the system does; the reasons live here, once, and other documents link to them.

## Conventions

- One decision per file, named `NNNN-short-title.md` with a four-digit number in order of creation.
- Each record follows [template.md](template.md).
- A record is Accepted when it is written, because it records a decision that has already been made.
- A record is not rewritten afterwards. A changed decision gets a new record, and the old one's status becomes "Superseded by NNNN".
- A decision that a task issue asks for (a "decision note") is written as an ADR in that task's pull request.

These are different from the decision records in `schemas/`, which are the per-transition routing records the experiment writes.

Plans for measurements are not decisions about how the project is built, so they are kept in [Experiments](../experiments/README.md). Experiments are numbered separately from decision records. The six experiments of Milestone 1.5 were first registered here as ADRs 0006 to 0011, and the experiment pages still cite those former numbers. Those citations mean the experiments, not the records below.

## Index

| ADR | Title | Status |
| --- | --- | --- |
| [0001](0001-record-architecture-decisions.md) | Record Architecture Decisions | Accepted |
| [0002](0002-serving-environment.md) | Serving Environment: vLLM and Qwen3.5-9B on an NVIDIA A40 | Accepted |
| [0003](0003-decision-record-and-gate-config-schemas.md) | Decision Record and Gate Configuration Schemas | Accepted |
| [0004](0004-documentation-site.md) | Documentation Site: Zensical, Built from the Repository Root, on GitHub Pages | Accepted |
| [0005](0005-run-log.md) | Run Log: Every Attempted Run, With Its Code Version | Accepted |
| [0006](0006-gate-mechanism.md) | Gate Mechanism: Instability-Gated Fallback and Fragility-Gated Policy | Accepted |
| [0007](0007-evaluation-serving-condition.md) | Evaluation Serving Condition: Constant Load With a Pinned Reference | Accepted |
| [0008](0008-confidence-gated-policy.md) | Confidence-Gated Policy on Verdict Log-Odds | Accepted |
| [0009](0009-pipeline-run-link.md) | Pipeline Run Link on Decision Records | Accepted |
