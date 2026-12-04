# Glossary

The terms and abbreviations used across the project's documents, first defined in the [research proposal](research/proposal.md).

## Key terms

| Term | Definition |
|-------------------|-------------------------------------------------------|
| Attractor | StrongDM's non-interactive coding agent, which runs work as a graph of phases connected by edges; the reference architecture for this proposal |
| Calibration | The offline process that replays edges, measures the noise floor and fits the gate configuration |
| Control edge | An unambiguous edge condition used to measure serving-stack noise rather than semantic ambiguity |
| Edge condition | A natural-language statement, judged by an LLM, that decides which edge a pipeline follows after a phase completes |
| Escalation | Handing a decision that does not settle to a typed predicate, where one exists, or to human review |
| Expressiveness coverage | The share of the edge corpus that a routing policy can state without changing an edge condition's meaning |
| Flip rate | The share of replay pairs, for one edge under one policy, that route differently; zero means every replay took the same route |
| Frozen snapshot | A recorded upstream pipeline state, hashed and reused unchanged across replays |
| Gate configuration | The fitted band boundaries, resample count k and settlement margin, with the model and serving configuration for which they were fitted |
| Noise floor | The flip rate observed on control edges, attributed to the serving stack rather than to the edge condition |
| Replay | One evaluation of an edge on its frozen snapshot under a given policy |
| Routing divergence | Two runs of the same pipeline state taking different edges |
| Serving stack | The inference engine, hardware and configuration, including batch size, that run the model |
| Settlement margin | The minimum vote margin among k re-evaluations for a decision to be accepted rather than escalated |
| Typed predicate | A machine-checkable condition over structured pipeline state, used in place of a natural-language edge condition |
| Uncertainty band | The calibrated range of p, initially 0.1 to 0.9, within which a decision is treated as uncertain and re-evaluated |

## Abbreviations and acronyms

| Abbreviation | Meaning |
|--------------|-------------------------------------------------------|
| A2 | Research topic: Natural-Language Edge Semantics and Deterministic Agent Execution |
| AI | Artificial intelligence |
| API | Application programming interface |
| C1–C4 | Calibration-layer components: edge corpus, replay runner, noise floor and threshold fitting |
| DAG | Directed acyclic graph |
| DR | Data requirement |
| EQ1–EQ4 | Evaluation questions |
| ER | Evaluation requirement |
| FR | Functional requirement |
| GPU | Graphics processing unit |
| JSON | JavaScript Object Notation |
| k | Number of re-evaluations of an uncertain decision |
| LLM | Large language model |
| M1–M7 | Execution milestones |
| N | Number of replays per edge and policy |
| p | Probability of the deciding token, read from the evaluation call |
| P1 | Single-shot policy: one call per transition |
| P2 | Confidence-gated policy: the proposed mechanism |
| P3 | Predicate-hardened policy: edge conditions rewritten as typed predicates |
| QR | Quality requirement |
| R1–R5 | Runtime-layer components: single evaluation, confidence gate, bounded resampler, escalation handler and trace log |
| SQ1–SQ5 | Supporting research questions |
| WP1–WP12 | Execution work packages |
