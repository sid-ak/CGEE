# Proposal Drift

This page records where the study has moved away from the [research proposal](proposal.md) since Milestone 1, and why. The proposal stays as submitted. The evidence for each difference is in the [experiments](../experiments/README.md), and what they found together is in the [Milestone 1.5 explanation](../milestones/Milestone-1.5-Explanation.md).

## Summary

Each difference is one of five kinds:

- Within the plan: a change the proposal itself provides for.
- Drift: a change to what the proposal states.
- Addition: something the proposal does not cover.
- Gap: a problem in the proposal's design that the experiments exposed.
- Open: a question not yet decided.

| Area | Proposal | Now | Kind |
| --- | --- | --- | --- |
| [Gate premise](#gate-premise) | The deciding-token probability locates the unstable decisions | It does not: outcome B | Within the plan |
| [Serving condition](#serving-condition) | A pinned configuration, with the noise floor measured across batch sizes | A busy shared server under the constant load, with a pinned reference arm ([ADR 0007](../decisions/0007-evaluation-serving-condition.md)) | Drift |
| [Deciding token](#deciding-token) | The probability is read at the token that states the decision | In reasoning answers that token is already settled | Drift |
| [Format nondeterminism](#format-nondeterminism) | Run-to-run variation from the serving stack | Also variation with the answer format | Addition |
| [Resampling](#resampling-at-temperature-0) | k re-evaluations at temperature 0, resolved by majority | Votes differ only when the server adds noise | Gap |
| [Gate mechanism](#gate-mechanism) | A confidence gate, with an instability-gated fallback | The instability-gated fallback, plus a fragility-gated policy ([ADR 0006](../decisions/0006-gate-mechanism.md)) | Within the plan for the fallback, Addition for the fragility gate |
| [Edge corpus](#edge-corpus) | 8–12 real natural-language edge conditions | 12 real judgment conditions, drawn from the 35 found among 144 model-decided conditions in public pipelines, 70% of which are predicate-like. Build-warnings stays outside the corpus | Within the plan |
| [Scale](#scale) | About 2,600 calls for the whole study | 2,817 recorded calls in Milestone 1.5 alone | Drift |

## Gate Premise

The proposal's gate rests on supporting question 3 and evaluation question EQ2: the probability of the deciding token, p, should locate the decisions that flip. Section 3.13 and milestone M3 provide for the case where it does not: the gate then keys on each edge's instability measured during calibration, the instability-gated fallback.

Experiment 1 brought the premise check forward from M3, and Experiments 2 to 5 ended in outcome B. Build-warnings flips while its first call gives yes a probability of 0.9933, outside both the pilot's predicted range of 0.3 to 0.7 and the proposal's uncertainty band of 0.1 to 0.9. Moving to the fallback is the proposal's own plan, not drift.

## Serving Condition

The proposal replays each edge under a pinned serving configuration (FR7) and measures the noise floor by replaying control edges across batch sizes (FR8).

The study's serving condition was initially pinned in every respect: one request at a time, temperature 0, a fixed seed and one-word answers. On that setup every replay was identical (Milestone 1). The condition evolved through the experiments: a server that batches up to 16 requests, then background traffic that was mixed, varied, high and constant. The study's primary case is now reasoning answers on a busy shared server, under the high or constant load.

[ADR 0007](../decisions/0007-evaluation-serving-condition.md) fixes the evaluation condition:

- Every policy runs under the constant load.
- The noise floor is the control edges' flip rate under that load, not across batch sizes.
- A pinned reference arm gives each edge's deterministic verdict.

## Deciding Token

The proposal reads p from the same call that makes the decision (FR1), on the assumption that p shows how close the decision is.

In a reasoning answer that ends with its verdict, the verdict token follows from the reasoning written before it. Build-warnings states yes with a probability of about 0.98 even in the runs where other answers flip to no. The instability sits earlier, at tokens in the middle of the reasoning whose two most likely choices are tied or nearly so (Experiment 5). The source the proposal cites for its band places nondeterminism at token probabilities between 0.1 and 0.9. Those mid-reasoning tokens are where it is found. The verdict token is not.

## Format Nondeterminism

The proposal studies run-to-run variation: the same question, asked again, routed differently. Experiment 6 adds a second kind: the same condition and pipeline state, asked in a different answer format, reach a different verdict. Each format alone is stable on a quiet server, so this kind comes from the model and the wording, not from the serving stack. It bears on supporting question 2, which asks whether ambiguity can be separated from serving-stack noise. The study now counts both kinds, as the [Milestone 1.5 explanation](../milestones/Milestone-1.5-Explanation.md#two-kinds-of-nondeterminism) describes.

## Resampling at Temperature 0

The proposal resolves an uncertain decision by re-evaluating it k times against the identical frozen state and taking the majority (FR3). At temperature 0 on a pinned server, every re-evaluation returns the same answer: Milestone 1's smoke test gave 30 identical answers in 30. The votes can differ only when the server adds batching noise, or when the resampled calls use a temperature above 0, which Experiment 1 notes would measure sampling rather than serving-stack variation. As written, the confidence-gated policy (P2) cannot change a decision on the serving setup the proposal pins. Under the constant load of [ADR 0007](../decisions/0007-evaluation-serving-condition.md), each vote meets a different server state, so the votes can differ.

## Gate Mechanism

The experiments point to gating on whether a decision is fragile: whether a near-tied token in the first answer, taken the other way, leads to the opposite verdict. That is neither the proposal's confidence gate nor its instability-gated fallback as written. It is described in [Per-Edge Fragility Gate](fragility-gate.md).

[ADR 0006](../decisions/0006-gate-mechanism.md) runs both: the fallback as P2, as Experiment 1's rule B requires, and the fragility gate as a new policy, P4, developed on the pilot edges and judged on the corpus. The decision changes:

- The runtime components R2 and R3.
- The premise check's signal.
- The wording of the research question.

## Edge Corpus

The proposal harvests 8–12 real natural-language edge conditions from the Attractor specification and public Attractor-style specifications (FR6, T07), and assumes they are representative of practice. Experiment 1 keeps its pilot edges out of that corpus, because they were chosen by the model's own probability.

The study's primary case is build-warnings, a seeded pilot edge. Edge conditions in Attractor-style pipelines are mostly if/else checks on pipeline state, such as an outcome equal to success, rather than natural-language judgments. Such conditions leave little for a gate to catch, and they are already typed predicates in all but name, which also bears on the predicate-hardened policy (P3) and on expressiveness coverage.

The harvest measured this ([Corpus Inventory](../../corpus/inventory.md)). In the Attractor specification, the product page's example edges and 13 public implementations, 101 of the 144 model-decided conditions are predicate-like (70%) and 35 are judgments (24%). The corpus is 12 of the 35 judgments, drawn by the rule in the [Selection Criteria](../../corpus/selection-criteria.md), so it needs no seeded edges.

Build-warnings stays outside the corpus, as Experiment 1 requires. It is the fragility gate's main development edge ([ADR 0006](../decisions/0006-gate-mechanism.md)) and the positive control of every evaluation run, reported separately from the corpus ([ADR 0007](../decisions/0007-evaluation-serving-condition.md)).

## Scale

The proposal sizes the whole study at about 2,600 inference calls. Milestone 1.5 recorded 2,817 calls across its six experiments, and Milestone 1.5 grew from one planned pilot to six experiments. Each was planned and tracked as its own task. Milestones M2 to M7 have not started, and several of their tasks no longer fit as written.
