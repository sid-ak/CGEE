# Glossary and Identifiers

Every term, abbreviation and identifier used across the project's documents, in one place. Each identifier links to where it is defined in full.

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
| Format nondeterminism | A change in the verdict when the same condition and pipeline state are asked about in a different answer format, such as one word, verdict first, or reasoning then verdict |
| Frozen snapshot | A recorded upstream pipeline state, hashed and reused unchanged across replays |
| Gate configuration | The fitted band boundaries, resample count k and settlement margin, with the model and serving configuration for which they were fitted |
| Noise floor | The flip rate observed on control edges, attributed to the serving stack rather than to the edge condition |
| Replay | One evaluation of an edge on its frozen snapshot under a given policy |
| Routing divergence | Two runs of the same pipeline state taking different edges |
| Run-to-run nondeterminism | A change in the verdict between replays of the same question in the same format and settings, caused by the serving stack, such as batching with other requests |
| Serving stack | The inference engine, hardware and configuration, including batch size, that run the model |
| Settlement margin | The minimum vote margin among k re-evaluations for a decision to be accepted rather than escalated |
| Typed predicate | A machine-checkable condition over structured pipeline state, used in place of a natural-language edge condition |
| Uncertainty band | The calibrated range of p, initially 0.1 to 0.9, within which a decision is treated as uncertain and re-evaluated |

## Abbreviations and symbols

| Abbreviation | Meaning |
| --- | --- |
| AI | Artificial intelligence |
| API | Application programming interface |
| DAG | Directed acyclic graph |
| GPU | Graphics processing unit |
| JSON | JavaScript Object Notation |
| LLM | Large language model |
| k | Number of re-evaluations of an uncertain decision |
| N | Number of replays per edge and policy |
| p | Probability of the deciding token, read from the evaluation call |

## Identifiers

### Requirements

Defined in the proposal's [requirements table](research/proposal.md#tbl-requirements).

FR stands for functional requirement, QR for quality requirement, DR for data requirement and ER for evaluation requirement.

| ID | Requirement |
| --- | --- |
| FR1 | Evaluate each edge condition once and read the deciding-token probability p. |
| FR2 | Accept the decision without further calls when p lies outside the uncertainty band. |
| FR3 | Re-evaluate in-band decisions k times on the same frozen state and resolve by majority. |
| FR4 | Escalate an unsettled vote to a typed predicate, or to human review where there is none. |
| FR5 | Write one schema-stable record per transition, including accepted decisions. |
| FR6 | Assemble 8–12 real edge conditions, each with a frozen, hashed state snapshot. |
| FR7 | Replay each edge and snapshot N times under a pinned serving configuration. |
| FR8 | Replay control edges across batch sizes to measure the serving-stack noise floor. |
| FR9 | Fit the band, k and the settlement margin above the noise floor into a gate configuration. |
| QR1 | Reduce the in-band flip rate relative to single-shot evaluation. |
| QR2 | Keep inference calls per transition well below uniform resampling. |
| QR3 | Gate every edge condition without rewording it. |
| QR4 | Make every decision attributable: immutable traces with model version, serving configuration and snapshot hash. |
| QR5 | Support a new model or serving stack through recalibration only. |
| DR1 | Use only public specifications and synthetic or seeded repositories as inputs. |
| DR2 | Record decisions in append-only JSON Lines files. |
| ER1 | Run all three policies over the same corpus and snapshots. |

### Components

Defined in the proposal's [components table](research/proposal.md#tbl-components).

R1–R5 form the runtime layer, and C1–C4 the offline calibration layer. The table gives the proposal's definitions. [ADR 0006](decisions/0006-gate-mechanism.md) changes R1, R2, R3, R5 and C4 for the two gated policies, and [ADR 0007](decisions/0007-evaluation-serving-condition.md) measures C3 under the constant load instead of across batch sizes.

| ID | Component | Role |
| --- | --- | --- |
| R1 | Single evaluation | One model call; returns the decision and p. |
| R2 | Confidence gate | Accepts the decision or sends it to resampling. |
| R3 | Bounded resampler | Re-evaluates k times and resolves by majority. |
| R4 | Escalation handler | Hands an unsettled vote to a typed predicate or a person. |
| R5 | Trace log | Writes one record per transition. |
| C1 | Edge corpus | Real conditions with frozen, hashed inputs. |
| C2 | Replay runner | Replays each edge N times to get decision and p distributions. |
| C3 | Noise floor | Measures flip rates of control edges across batch sizes. |
| C4 | Threshold fitting | Fits the band, k and margin above the noise floor. |

### Policies

Defined in the proposal's [policies table](research/proposal.md#tbl-policies). [ADR 0006](decisions/0006-gate-mechanism.md) keys P2 on measured instability and adds P4.

| ID | Policy |
| --- | --- |
| P1 | Single-shot: one call per transition, accepted as returned. The baseline. |
| P2 | Gated on measured instability: the proposal's confidence gate, replaced by its instability-gated fallback after outcome B. |
| P3 | Predicate-hardened: edge conditions rewritten as typed predicates. |
| P4 | Fragility-gated: accepts a decision when no near-tie in its first answer leads to the opposite verdict. |

### Questions

Supporting questions are in the proposal's [section 1.6](research/proposal.md#16-supporting-questions), evaluation questions in its [evaluation questions table](research/proposal.md#tbl-eq).

SQ stands for supporting question and EQ for evaluation question. [ADR 0006](decisions/0006-gate-mechanism.md) keeps EQ2 and runs it with P4's fragility flag in place of the band, and applies EQ1 to P2 and P4 separately. A2 is the research topic the project addresses: natural-language edge semantics and deterministic agent execution.

| ID | Question |
| --- | --- |
| SQ1 | How should the determinism of one edge decision be measured? |
| SQ2 | Can ambiguity in a condition be separated from serving-stack noise? |
| SQ3 | Does the deciding-token probability identify the decisions that flip? |
| SQ4 | What agreement across repeats makes an edge decision auditable? |
| SQ5 | How much expressiveness is lost when conditions become typed predicates? |
| EQ1 | Does P2 reduce divergence relative to P1, keep its expressiveness and cost less than uniform resampling? (Primary) |
| EQ2 | Does instability concentrate inside the calibrated band? (Premise) |
| EQ3 | How much divergence comes from the serving stack rather than ambiguity? (Control) |
| EQ4 | What agreement does each policy reach across replays? (Auditability) |

### Risks

The risk register of the [v1 work plan](research/archive/work-plan-v1.md#7-risks), renumbered with the RK prefix so it does not collide with the runtime components R1–R5. The milestone and task issues cite risks by these IDs. RK3 is restated for the constant load of [ADR 0007](decisions/0007-evaluation-serving-condition.md).

| ID | Risk | Trigger |
| --- | --- | --- |
| RK1 | Model confidence does not locate unstable decisions. | The premise check (EQ2) fails. |
| RK2 | The serving stack hides log-probabilities or batch size. | The serving smoke test fails. |
| RK3 | Edges show no instability under load. | P1 flips on the corpus do not exceed the noise floor under the constant load. |
| RK4 | Too few usable edges. | Fewer than 8 edges in the corpus. |
| RK5 | Correlated resamples weaken the vote. | The fitted k exceeds the cost criterion. |
| RK6 | Compute is slower than planned or unavailable. | Replay throughput below plan. |
| RK7 | The timeline slips. | M3 is not met when planned. |
| RK8 | Too much work lands in one week. | The corpus is not frozen with M2. |
| RK9 | Cloud cost exceeds the estimate. | Spending passes the budget check. |
| RK10 | Momentum is lost across a long break. | A clean checkout fails to reproduce the dry run. |

### Plan and tracking

| ID | Meaning | Listed in |
| --- | --- | --- |
| M1–M7, M1.5 | Milestones. M1.5, the reproduction pilot, was added between M1 and M2 | [GitHub issues](https://github.com/sid-ak/CGEE/issues) |
| T01–T31, T04.1, T06.1–T06.10 | Tasks, each a GitHub issue. A decimal number marks a task added after the original plan | [GitHub issues](https://github.com/sid-ak/CGEE/issues) |
| W01–W13 | Weekly records, each a GitHub issue | [GitHub issues](https://github.com/sid-ak/CGEE/issues) |
| WP1–WP12 | Work packages of the proposal | The proposal's [work breakdown](research/proposal.md#tbl-wbs) |
| C01–C05 | Completion commitments, used only in the archived v1 plans | [v1 work plan](research/archive/work-plan-v1.md) |
| K01–K03 | Expected contributions to knowledge, used only in the archived v1 plans | [v1 work plan](research/archive/work-plan-v1.md) |
