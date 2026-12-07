# Experiment 8: Predicting Instability on a Boundary Set

- Task: confidence gate, before T13 (#20)
- Plan: registered in this page's commit, before any call on the boundary set.
- Results: not yet run. They will be in `analysis/boundary/results.md`, generated from `data/raw/boundary/`.

## Results

Not yet run.

## Plan

### Context

[Experiment 7](07-instability-predictors.md) could not test whether one answer predicts instability: none of the 18 corpus edges and controls flipped on the busy server, so there was nothing to predict. That is a property of the corpus, not evidence against a confidence gate:

- The corpus snapshots were written to leave each condition in question for a reader. For the model they were settled: most answers state their verdict with log-odds near 10.
- Build-warnings flips because its question hinges on one word with two defensible readings, whether a build with warnings is "clean". The verdict is decided by tied words early in the reasoning, "and" or "but", "status" or "requirement".

A test of the predictors needs edges across the model's own decision boundary, some that flip and some that do not. This experiment builds them from the corpus, by moving each snapshot's evidence in steps, and repeats Experiment 7's tests on them.

### Decision

#### Boundary Set

`scripts/boundary_edges.py` writes 24 edges into `corpus/boundary/`: six corpus conditions, each in four steps.

- Step 1 edits the snapshot clearly toward no, and step 4 clearly toward yes.
- Steps 2 and 3 lie between them. For each condition, one of the two is the corpus snapshot unchanged.
- Each edit replaces exact text in the corpus snapshot. The question, the source and the routes are the corpus edge's own. Each edge's `author_note` states its edit.

| Condition | Step 1, toward no | Step 4, toward yes |
|---|---|---|
| game-logic-coverage | Coverage 58.6% | Coverage 94.8% |
| linkcheck-complete | A failing test | No gap from the spec |
| copywriting-standards | A superlative added | Every rule met |
| critical-issue-found | No bug | A buffer overflow added |
| port-relevant | A documentation-only change | The Go port has the bug |
| drift-detected | No drift | A threshold differing from both docs |

The six conditions were chosen for evidence that moves in steps: a percentage, a count of gaps or rule breaks, or the severity of one defect. They include the two corpus edges whose formats disagreed, critical-issue-found and drift-detected, and the two whose answers were least confident, critical-issue-found and port-relevant.

These edges are constructed, not drawn by rule, so they are reported apart from the corpus and never enter the study's final runs.

#### Runs

No edge is selected or dropped after any call, so the set the signals are tested on does not depend on the signals.

1. Pinned arm: each edge 3 times in the reasoning format and once with the verdict first, as calibration's pinned arm, 96 calls.
2. Busy arm: each edge 50 times in the reasoning format under the constant load, as calibration's first stage, with no second stage, 1,200 calls.
3. P4's flag: each edge's busy replay 0 branched at its exact ties on the pinned server, at the frozen setting of gate configuration `calibration-1`.

#### Tests

Experiment 7's tests, signals and rules, applied to the 24 boundary edges in place of the 18 corpus edges and controls. These carry over unchanged:

- The primary signals, verdict log-odds and near-tie count.
- The per-answer and per-edge Spearman tests, with p-values from 10,000 shuffles of whole edges, drawn with `random.Random(0)`.
- The decision rule: a p-value below 0.05 in the predicted direction.
- The not-decidable rule, when fewer than 3 edges flip.

#### Held-Out Check

If a signal passes, a threshold for gating on it is fitted on half the conditions and checked on the other half:

1. The split: the six conditions in case-insensitive alphabetical order are shuffled with `random.Random(0)`, and the first three are the fitting half.
2. An answer counts as unstable when its edge flipped at all in the busy arm, since the noise floor is 0.
3. The threshold is the signal value, among those observed in the fitting half, that maximizes sensitivity plus specificity over the fitting half's answers. Ties go to the threshold that gates fewer answers.
4. On the held-out half: the share of unstable answers gated, the share of stable answers gated, and the expected calls per decision if each gated answer is resampled 3 times.

A passing signal with a held-out result is the evidence for a confidence-gated policy, decided in a new decision record before T13 builds the runtime.

### Consequences

- If a signal passes, CGEE gains a gate that needs only the per-token probabilities of one answer.
- If none passes on edges that do flip, the confidence gate is answered for this model and stack, and the gated policies stay P2 and P4.
- If fewer than 3 edges flip, the boundary set did not reach the model's boundary, and that is reported.
