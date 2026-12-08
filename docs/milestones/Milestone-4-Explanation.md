# Milestone 4: Tested Runtime Gate

## Goal

The gated evaluator itself: a runtime that makes one routing decision under any of the study's model-based policies, tested on recorded model answers, tried on a few edges under load, and shown working inside a pipeline executor. Alongside it, the predicate-hardened policy's rewrites, which measure how many conditions a fixed rule can state at all. The milestone is met when the runtime passes its component tests and a pipeline's dry run traces every decision.

## Outline

- [What Was](#what-was)
- [Overview](#overview)
- [Components](#components)
    - [Confidence Gate Revisited](#confidence-gate-revisited)
    - [Runtime Gate](#runtime-gate)
    - [Component Tests](#component-tests)
    - [Typed-Predicate Rewrites](#typed-predicate-rewrites)
    - [Executor Harness](#executor-harness)
    - [Policy Pilot](#policy-pilot)
- [Learnings](#learnings)
- [Try It Out](#try-it-out)
- [What's Next?](#whats-next)

## What Was

At the end of [Milestone 3](Milestone-3-Explanation.md) the project had:

- Calibration of the frozen corpus: no corpus edge or negative control changed its answer in 50 replays on the busy server, while the positive control, build-warnings, did.
- Gate configuration `calibration-1`: P2 gates no corpus edge, and P4 branches the first exact tie on the pinned server.
- [Experiment 7](../experiments/07-instability-predictors.md), whether one answer predicts its edge's instability, not decidable for want of flipping edges.

The proposal's confidence gate had not been tested on edges that flip, and no gate existed as code that a pipeline could call.

## Overview

Milestone 4 tests the confidence gate once more, then builds and tries the runtime:

- Two experiments nudge corpus snapshots toward the model's boundary, and a decision record adds a confidence-gated policy, P5, with a cutoff fixed before any final run.
- The runtime decides one transition under P1, P2, P4 or P5, reading its settings from the gate configuration, and records every call.
- Component tests run every path of every gate on real recorded answers.
- Each corpus condition is rewritten as a typed rule, with a verdict on whether the rule keeps its meaning.
- A minimal Attractor-style executor routes a pipeline's conditions through the gate.
- A pilot tries every policy on four edges under load and estimates the final runs' cost.

The part of the architecture this milestone builds is outlined in red:

![Milestone 4 in the architecture: the runtime gate](../assets/milestone-4.svg)

## Components

| Component | Role |
|---|---|
| [Confidence Gate Revisited](#confidence-gate-revisited) | Experiments 8 and 9, and P5 in ADR 0008 |
| [Runtime Gate](#runtime-gate) | One decision under any model-based policy, with escalation and a full trace |
| [Component Tests](#component-tests) | Every gate path on recorded model answers |
| [Typed-Predicate Rewrites](#typed-predicate-rewrites) | P3: each condition as a rule, and whether it keeps its meaning |
| [Executor Harness](#executor-harness) | The gate inside a pipeline, and the dry run |
| [Policy Pilot](#policy-pilot) | Every policy on four edges under load, the metrics and the cost |

### Confidence Gate Revisited

#### Boundary Edges ([Experiment 8](../experiments/08-boundary-set.md), [Experiment 9](../experiments/09-single-borderline-item.md))

A confidence gate can only be tested on edges that flip. Build-warnings flips because its question turns on whether a build with warnings is "clean", and the verdict is decided by tied words early in the reasoning. The experiments looked for more such edges by editing corpus snapshots part of the way toward the verdict the model did not give:

- Of 9 nudged snapshots, one flipped: a drift check whose only remaining evidence is one undocumented field, 7 in 50.
- Three crossed the boundary outright, from every answer no to every answer yes, and five kept their verdict. The model's boundary is narrow: evidence moves the verdict from one side to the other with no replays in between.
- A sibling of the flipping edge, with a different single item, did not flip. What flips depends on the particular evidence, not on its shape.

#### P5 ([ADR 0008](../decisions/0008-confidence-gated-policy.md))

The two flipping edges are among the least confident in the whole set, with median verdict log-odds near 4. Corpus-port-relevant sits between them, at 3.75, and the two critical-issue edges are less confident still. None of those three flipped, so low confidence alone does not mean a flip. P5 resamples a first answer whose verdict log-odds are below 6, a verdict probability below 0.9975. On the existing records that cutoff gates every answer of both flipping edges and 10.7% of the others. It was read from the same data, so it is fixed now and judged on the final runs.

### Runtime Gate

#### One Decision (`src/cgee/runtime.py`)

The runtime has the proposal's five parts:

- R1: one reasoning answer, keeping the 5 most likely tokens at every answer token.
- R2: the gate. P2 looks up the edge's calibration flip rate, P5 reads the answer's verdict log-odds, and P4 branches the answer at its near-ties.
- R3: the resolver. P2 and P5 ask k more answers and take the majority; P4's branches are its resolver.
- R4: escalation. A vote that does not lead by the margin, or a branch that reaches the other verdict, goes to the edge's typed rule when it keeps the condition's meaning, and otherwise to a person.
- R5: the trace. The decision record keeps every call in order, and an escalation names the near-tie and its two tokens.

The caller supplies how a request is sent, so the same runtime runs on the pinned server, under the constant load, or on recorded answers. All settings come from the gate configuration: version 3, `calibration-2`, adds P5's cutoff to `calibration-1`.

#### Where P4's Branches Run

P4's frozen setting runs branches on the pinned server, and the GPU holds one server at a time. Runs under load therefore ask P4's first answers on the busy server and finish the decisions on the pinned server afterwards. Branches there repeat exactly, so the order does not change a decision.

### Component Tests

#### Recorded Answers (`tests/test_runtime.py`, `tests/fixtures/recorded_calls.json`)

Five real answers and seven real branches were copied from the calibration and fragility records, each naming its source. The tests run every path on them:

- P1 takes the first answer.
- P2 accepts an ungated edge after one call, settles a gated edge on its vote, escalates a split vote, and refuses an edge without a flip rate.
- P5 accepts a confident answer and votes on build-warnings' unsure one.
- P4 escalates when the branch at token 8 turns build-warnings' verdict, accepts smoke-tests-pass after two branches that keep it, and accepts an answer with no tie after one call.

### Typed-Predicate Rewrites

#### Rules and Verdicts (`src/cgee/predicates.py`, [`analysis/predicates/results.md`](../../analysis/predicates/results.md))

Each corpus condition is rewritten as a rule over typed state, the facts of its snapshot that a pipeline records mechanically. A rewrite keeps the condition's meaning when the condition, or its source, names a mechanical criterion over those facts. Otherwise the rule settles by fiat what the condition leaves to judgment.

- 3 of 12 keep their meaning: drift-detected, game-logic-coverage, whose source asks for more than 80% coverage, and semantic-fidelity.
- 8 have a rule that does not keep their meaning, and critical-issue-found has none.
- Two of the three meaning-preserving rules disagree with the model. Coverage at 81.3% passes the rule, and the model said no because the win check was untested. The fidelity review lists two behavioral differences, and the model said the review passes.

### Executor Harness

#### Dry Run (`src/cgee/executor.py`, `configs/pipelines/dry_run.dot`)

The executor walks a DOT pipeline from its start node to its exit. A routing node is bound to a corpus edge, and the gate decides it through the same interface a single model call would have, so the graph is not changed. An escalation to a person stops the run at the review node. Each routing decision is one logged run, written to the trace folder. The dry run on the pinned server, under P5 and under P4, went from start to exit through both routing nodes, and every traced decision validated against the decision record schema.

### Policy Pilot

#### Results ([`analysis/policy_pilot/results.md`](../../analysis/policy_pilot/results.md))

10 decisions per edge under each policy, on three corpus edges and build-warnings, under the constant load:

- The corpus edges took one route under every policy.
- On build-warnings, P1 flipped 3 times in 10. P5 voted on every decision and flipped once. P4 escalated the 7 decisions whose first answer said yes and accepted the 3 that said no.
- P5 costs 3 to 4 calls per decision on the two corpus edges whose answers mostly sit below its cutoff, with nothing to correct there.
- The final runs take about 6 hours of server time, half the protocol's estimate. The pilot's four corrections for protocol version 2 are in the [protocol](../protocol_v1.md#corrections-for-version-2).

## Learnings

Four problems surfaced while building this milestone. Each one changed the code or a document.

1. ADR 0008 first fixed P5's cutoff at 5, from shares rounded to two decimals. One build-warnings answer of 250 sits at 5.12, so the stated rule gave 6. Review caught it, and the counts in the record are now counts of exceptions.
2. The same count put build-warnings among Experiment 9's 27 edges, which it is not: 2 of 28 edges flip.
3. The pilot's first busy run built background timelines while background requests were still running, and the record format needs their finish times. Tests on recorded answers could not catch it, because those answers carried complete timelines. The fix waits for those requests to finish, and one live call checked it before the run.
4. The repository requires every records file in `data/` to come from a logged run with a unique ID. The pilot's branch step reused the busy step's run ID, and the executor's first dry run wrote an unlogged trace. The branch step now takes its own ID. The four branch runs with repeated IDs were first renamed in place, and review pointed out that raw records are never edited, so they were removed and the branch step run again. The executor now logs each decision as a run, and the dry run was run again.

## Try It Out

Run these from the repository root, with [uv](https://docs.astral.sh/uv/) installed. None needs the server.

1. Run the runtime and rewrite tests:

    ```bash
    uv run pytest tests/test_runtime.py tests/test_predicates.py
    ```

    All pass. They cover every gate path, the executor's routing, the pilot's report, and the rewrites.

2. Regenerate the rewrites and confirm nothing changes:

    ```bash
    uv run python -m cgee.predicates > /dev/null
    git diff --exit-code analysis/predicates/
    ```

    No diff.

3. Read the expressiveness coverage:

    ```bash
    grep "Expressiveness coverage" analysis/predicates/results.md
    ```

    `Expressiveness coverage: 3 of 12 corpus edges (25%) have a rewrite that preserves meaning.`

4. Read P5's cutoff from the gate configuration:

    ```bash
    grep -A1 '"confidence"' configs/gate_config.json
    ```

    `"confidence": {` and `"log_odds_threshold": 6.0`.

## What's Next?

Milestone 4 closes with the mid-project presentation and its feedback, which the researcher gives and applies. Milestone 5 then collects the final data:

- Protocol version 2, with the pilot's corrections.
- The final runs: every corpus edge 50 times under P1, P2, P4 and P5 on the busy server, P4 finished on the pinned server, and P3 evaluated once per edge.
- Validation of every record and an index of the evidence.
