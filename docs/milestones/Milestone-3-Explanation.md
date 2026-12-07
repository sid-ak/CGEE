# Milestone 3: Calibration and Gate Configuration

## Goal

Measure how the model behaves on the frozen corpus before any gate is built, and set the gates' settings from that evidence. Calibration answers three questions:

- How often does each corpus edge take a different route when it is asked once, the single-shot policy P1, on a busy server?
- How much of that variation is serving noise, measured on negative controls whose answers are not in question?
- Which settings make each gated policy react to real instability rather than noise?

The milestone is met when the noise-floor table, the P1 baseline and the gate configuration for both gated policies are committed and tagged.

## Outline

- [What Was](#what-was)
- [Overview](#overview)
- [Components](#components)
    - [Study Runner](#study-runner)
    - [Calibration](#calibration)
    - [Fragility Prototype](#fragility-prototype)
    - [Instability Predictors](#instability-predictors)
    - [Gate Fit](#gate-fit)
- [Findings](#findings)
- [Learnings](#learnings)
- [Try It Out](#try-it-out)
- [What's Next?](#whats-next)

## What Was

At the end of [Milestone 2](Milestone-2-Explanation.md) the project had:

- A frozen corpus of 12 real judgment conditions, 6 negative controls and one positive control, each with a frozen pipeline state, hashed in a manifest and tagged `corpus-v1`.
- Two gated policies chosen in [ADR 0006](../decisions/0006-gate-mechanism.md):
    - P2, instability-gated: resample an edge whose measured flip rate is above the noise floor, and take a vote.
    - P4, fragility-gated: branch the first answer at its near-ties and escalate when a branch reaches the other verdict.
- A serving condition, [ADR 0007](../decisions/0007-evaluation-serving-condition.md): the gate is evaluated on a busy server that batches requests, because that is where decisions flip.
- [Evaluation protocol v1](../protocol_v1.md), which fixes the replay counts, the metrics and the order of the steps.

Neither gated policy had settings yet, and the corpus edges had never been asked under load.

## Overview

Milestone 3 runs the corpus and fixes the gates:

- A study runner asks every edge on the busy server under a constant load, and on the pinned server as a reference.
- Calibration counts each edge's routes, minority share and flip rate, and sets the noise floor from the negative controls.
- A prototype of the fragility gate is fitted on the pilot edges of Milestone 1.5, which form its development set, so the corpus stays unseen by it.
- [Experiment 7](../experiments/07-instability-predictors.md) tests whether any signal in one answer predicts how often its edge flips.
- A fitter applies the gate fitting rules, committed before any calibration result was read, and writes the gate configuration.

The main finding: none of the 12 corpus edges and none of the 6 negative controls changed its route in 50 replays on the busy server. The positive control flipped as often as in the pilot, so the server was as noisy as before. This is risk RK3 of the plan, edges that show no instability under load, and its fallback applies: run-to-run repeatability under load is reported as a finding, and the study leans on P4's fragility check and on format agreement, which do not need run-to-run flips.

The part of the architecture this milestone builds is outlined in red:

![Milestone 3 in the architecture: calibration](../assets/milestone-3.svg)

## Components

| Component | Role |
|---|---|
| [Study Runner](#study-runner) | Asks every edge on the busy and the pinned server, keeping every model call |
| [Calibration](#calibration) | Counts routes, flip rates and the noise floor, and compares the answer formats |
| [Fragility Prototype](#fragility-prototype) | Branches first answers at their near-ties and fits P4's settings on the pilot edges |
| [Instability Predictors](#instability-predictors) | Tests whether one answer's signals predict its edge's flip rate |
| [Gate Fit](#gate-fit) | Applies the registered fitting rules and writes the gate configuration |

### Study Runner

#### Decision Records With Every Call (`src/cgee/schemas.py`)

A decision record of version 2 holds a list of model calls rather than a single answer, because P2 and P4 make more than one call per decision. Each call keeps its whole answer, the probability of every answer token, and the 5 most likely alternatives at each token. The verdict's probability is stored for both yes and no. Deriving one from the other is wrong when the model can also produce a third token, which [Learnings](#learnings) records.

#### Busy and Pinned Arms (`src/cgee/study.py`)

- The busy arm runs on the temporary server, which batches up to 16 requests, while 15 background requests stay in flight. Each edge gets 50 reasoning replays, then 150 more if any of the first 50 took a minority route. The positive control always gets both stages.
- The pinned arm runs on the pinned server, which handles one request at a time. Each edge is asked 3 times in the reasoning format and once with the verdict first.
- With no edge files named, both arms take every edge from the frozen manifest, and refuse to start when any edge file no longer matches its hash. Running a command again skips every completed stage.

Calibration made 1,100 busy calls and 76 pinned calls. Every run is in `data/run_log.jsonl`, and every one ran on committed code.

### Calibration

#### Counts and Flip Rates (`src/cgee/calibration.py`)

For each edge the report counts the routes yes, no and no verdict, and gives two measures:

- The minority share: the fraction of replays not taking the most common route, with a 95% Clopper-Pearson interval.
- The flip rate: the fraction of pairs of replays that took different routes.

The noise floor is the mean flip rate of the negative controls. The report also checks that the positive control's minority share lies within the pilot's constant-load results, which shows the busy server was in the same state as in the pilot.

#### Results ([`analysis/calibration/results.md`](../../analysis/calibration/results.md))

| Edges | Replays each | Flipped |
|---|---|---|
| 12 corpus edges | 50 | none |
| 6 negative controls | 50 | none |
| Positive control, build-warnings | 200 | 35 minority answers, 17.5% (12.5% to 23.5%) |

- The noise floor is 0.
- The positive control's interval overlaps both pilot runs, 51 and 43 minority answers in 200.
- One negative control, batch-done, was written for yes and answered no every time. Its answer is stable, so it still measures noise, but its snapshot does not decide the question the way it was written to.
- On the pinned server every reasoning answer repeated word for word. Two corpus edges, critical-issue-found and drift-detected, reach yes in the reasoning format and no with the verdict first, as build-warnings does.

### Fragility Prototype

#### Branching (`src/cgee/fragility.py`)

A near-tie is a position before the verdict where the token the answer took leads the most likely other token by a small gap in log-probability. A branch continues the answer from the other token, using vLLM's `continue_final_message`, which completes a partial assistant message instead of starting a new one. The decision is flagged fragile when a branch reaches the opposite verdict.

The prototype branches every near-tie up to a gap of 0.5 once. A gate with any smaller gap and any branch limit branches a subset of those, so the report finds the right setting offline from one set of calls. The answers it branches are the pilot edges' first answers on the pinned server.

#### Fit ([`analysis/fragility/results.md`](../../analysis/fragility/results.md))

- The smallest setting that flags build-warnings, the only pilot edge known to flip, and no other is a gap of 0 with a branch limit of 1: branch only the first exact tie.
- Wider settings also flag review-approve and smoke-tests-pass, which never flipped.
- Build-warnings' branches were compared with the eight lock-in points of [Experiment 5](../experiments/05-reasoning-under-load.md), the tokens where the load runs' minority answers committed to the other verdict:
    - Tokens 8, 22, 49 and 51: the branch made the same swap of words and reached the opposite verdict.
    - Token 30: the same swap, and the same verdict.
    - Token 63: a near-tie between other words, and the same verdict.
    - Tokens 47 and 50: not near-ties on the pinned answer, because those lock-ins lie on answers whose earlier tokens differ from it.
- Branches on the pinned server and on the busy server gave the same flags, so P4's branches run on the pinned server, where they repeat exactly.
- One check costs one branch per near-tie branched, about 40 generated tokens each.

ADR 0006 drops P4 if its branches do not reproduce the lock-in points. P4 is kept, on the reading in [Learnings](#learnings).

### Instability Predictors

#### Experiment 7 (`src/cgee/predictors.py`)

The proposal's gate reads the probability of the verdict token. In reasoning answers that probability is near 1 even on build-warnings, so the experiment tests other signals read from one busy-server answer:

- The verdict's log-odds.
- The number of near-ties and of exact ties before the verdict.
- The mean entropy of the kept alternatives.
- Whether the verdict probability lies in the proposal's band of 0.1 to 0.9.
- Format disagreement and P4's flag, each computed once per edge.

Each signal is correlated with its edge's flip rate by Spearman's rank correlation. The p-value comes from shuffling the flip rates among whole edges, because the answers of one edge are not independent.

#### Results ([`analysis/instability_predictors/results.md`](../../analysis/instability_predictors/results.md))

With no flipping edge, the registered rule declares every test not decidable. Three observations are recorded without a verdict:

- The proposal's band would resample stable edges: 78% of critical-issue-found's answers and 24% of port-relevant's lie in it, and neither flipped.
- Near-ties are present on edges that never flip, negative controls included.
- P4 flags none of the 18 edges' first busy answers, consistent with none of them flipping.

### Gate Fit

#### Configuration `calibration-1` (`src/cgee/gate_fit.py`, [`configs/gate_config.json`](../../configs/gate_config.json))

| Policy | Setting | Value | Why |
|---|---|---|---|
| P2 | Threshold | 0 | The largest negative-control flip rate |
| P2 | Gated corpus edges | none | No corpus edge flipped |
| P2 | Resample count k | 3 | The smallest tried, since no edge is gated |
| P2 | Settlement margin | 1 | The smallest, for the same reason |
| P4 | Near-tie gap | 0 | The smallest that flags build-warnings |
| P4 | Branch limit | 1 | The smallest at that gap |
| P4 | Branch server | pinned | Both servers reproduced the same lock-ins |

P2's cost check is met trivially: with nothing gated, it costs one call per transition. Gate configuration version 2 holds P2's and P4's settings, or the reason P4 was dropped, and has no band.

## Findings

- On this corpus and this busy server, real judgment conditions did not flip run to run. The flips of Milestone 1.5 were real but belonged to an edge chosen for flipping, and the corpus drawn by rule did not contain another one.
- P2, which gates measured run-to-run flips, has nothing to gate on this corpus. Its configuration is valid, and the final runs will show whether it ever resamples.
- The instability that does appear on the corpus is format disagreement: 2 of 12 corpus edges reach a different verdict when the verdict comes first. The study counts that as nondeterminism, alongside run-to-run flips.
- P4 is fitted on one edge, so its setting is narrow. Whether it flags the edges that matter is tested in the final runs and the premise check.

## Learnings

Six problems surfaced while building this milestone. Each changed the code, the data or a document.

1. The probability of a no verdict was first computed as 1 minus the probability of yes. The model can produce a third token at the verdict, so the two do not sum to 1. Records now store both probabilities, and a test uses three outcomes.
2. Review found that branch records did not say which load their first answer was asked under, so a report could mix branches of pinned and busy answers. Each branch now records its source load, and every reader filters on it.
3. A file was moved into the checkout that calibration was running from, which would have marked later runs as run on modified code. It was removed within a minute, and long runs now run from a worktree of their own.
4. The lock-in check was first read by position. The load runs' lock-ins lie on many different answers, and a branch from one answer can only test the points on its own path. Compared by the words swapped, the branches reproduced the lock-ins on the pinned answer's path at tokens 8, 22, 49 and 51, and not at token 30. This page records that reading as the reason P4 is kept, with the miss at token 30 stated.
5. Branching each corpus edge's first answer failed on the first answer with no exact tie, because the run log refuses a run of no calls. Such an answer is now skipped, P4 passes it, and tests cover both.
6. The VM became unreachable during the busy-server probe of the pilot branches. The interrupted check stays in the run log as it ended, and that edge was branched again once the VM was back.

## Try It Out

Run these from the repository root, with [uv](https://docs.astral.sh/uv/) installed. None needs the server.

1. Run the milestone's tests:

    ```bash
    uv run pytest tests/test_study.py tests/test_calibration.py tests/test_fragility.py tests/test_predictors.py tests/test_gate_fit.py
    ```

    All pass. They cover the study records, merged stages, flip rates, near-ties and branches, the fitted setting, the signals and shuffle test, and the vote probabilities.

2. Regenerate the calibration report and confirm nothing changes:

    ```bash
    uv run python -m cgee.calibration > /dev/null
    git diff --exit-code analysis/calibration/
    ```

    No diff: the report comes from the committed records and run log.

3. Read the fragility prototype's fitted setting:

    ```bash
    grep "Fitted setting" analysis/fragility/results.md
    ```

    Twice, once per branch server: `Fitted setting: gap 0.0, branch limit 1, the smallest gap and then the smallest limit that flag exactly the edges known to flip.`

4. Fit the gate configuration again into a scratch folder:

    ```bash
    uv run python -m cgee.gate_fit --p4-gap 0.0 --p4-limit 1 --p4-load sequential --config /tmp/gate_config.json --results /tmp/gate_fit.md | grep "Gated"
    ```

    `- Gated corpus edges: 0 of 12.`

5. Read Experiment 7's outcome:

    ```bash
    grep "edges tested" analysis/instability_predictors/results.md
    ```

    `18 edges tested, 900 busy-server answers, 0 edges with any flip. Fewer than 3 edges flip, so the tests are not decidable.`

## What's Next?

Milestone 4 builds and tests the runtime gate:

- The runtime for P2 and P4: evaluation, the gate, the resolver, escalation and the trace log.
- Component tests with recorded model responses, so the runtime is tested without the server.
- The predicate rewrites for P3.
- A pilot of P1, P2 and P4 on a subset of edges, which re-estimates the final runs' cost.
- Integration into an Attractor-style executor, and the mid-project presentation.
