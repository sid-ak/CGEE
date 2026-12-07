# Experiment 8: Predicting Instability on a Boundary Set

- Task: confidence gate, before T13 (#20)
- Plan: registered in this page's commit, before any call on the boundary set.
- Amendment, before any result was analyzed: at the researcher's direction, runs 2 and 3, the pinned arm and P4's flag, were skipped to save server time. Format disagreement and P4's flag are not computed for the boundary edges. The primary test does not use them.
- Results: below, counted from the records in `data/raw/boundary/` with `cgee.predictors.answer_signals`. With fewer than 3 flipping edges, the generated analysis was not run. They will be in `analysis/boundary/results.md`, generated from `data/raw/boundary/`.

## Results

One of the six edges flipped. With 1 of the 24 edges flipping, Experiment 7's tests are not decidable.

| Edge | Verdicts | Calibration's verdict |
|---|---|---|
| boundary-drift-detected | 43 yes, 7 no, a minority share of 14% | yes |
| boundary-copywriting-standards | yes, 10 of 10 | no |
| boundary-game-logic-coverage | yes, 10 of 10 | no |
| boundary-critical-issue-found | yes, 10 of 10 | yes |
| boundary-linkcheck-complete | yes, 10 of 10 | yes |
| boundary-port-relevant | yes, 10 of 10 | yes |

- Two nudges crossed their condition's boundary outright. The model's boundary is narrow: evidence moves its verdict from one side to the other with no replays in between.
- Recorded without a verdict, the median verdict log-odds of the flipping edge's answers: 0.25 for its no answers, near a coin flip, and 3.87 for its yes answers. The other five edges' medians are 3.12 for critical-issue-found, which never flipped, and 8.28 to 11.80 for the rest.

[Experiment 9](09-single-borderline-item.md) follows with narrower nudges.

## Plan

### Context

[Experiment 7](07-instability-predictors.md) could not test whether one answer predicts instability: none of the 18 corpus edges and controls flipped on the busy server, so there was nothing to predict. That is a property of the corpus, not evidence against a confidence gate:

- The corpus snapshots were written to leave each condition in question for a reader. For the model they were settled: most answers state their verdict with log-odds near 10.
- Build-warnings flips because its question hinges on one word with two defensible readings, whether a build with warnings is "clean". The verdict is decided by tied words early in the reasoning, "and" or "but", "status" or "requirement".

A test of the predictors needs edges that flip alongside edges that do not. The 18 calibrated edges supply the stable side. This experiment adds edges near the model's own decision boundary, by nudging corpus snapshots toward the verdict the model did not give, and repeats Experiment 7's tests on all of them.

### Decision

#### Boundary Set

`scripts/boundary_edges.py` writes 6 edges into `corpus/boundary/`, one per corpus condition. Each edits the corpus snapshot part of the way from the verdict calibration found toward the other verdict. The question, the source and the routes are the corpus edge's own, and each edge's `author_note` states its edit.

| Condition | Calibration's verdict | The edit |
|---|---|---|
| game-logic-coverage | no | Coverage 84.6%, with the win check 70% covered rather than 0% |
| linkcheck-complete | yes | The spec requires output to match its examples exactly, and the CSV output lacks the example's header |
| copywriting-standards | no | The unshown claim and the long sentence removed, the second link on the last screen kept |
| critical-issue-found | yes | The caller retries once, so the wrong sleep unit costs one long wait |
| port-relevant | yes | The Go port already generates an id for a tool call without one |
| drift-detected | yes | Only one undocumented field left |

The six conditions were chosen for evidence that can move part of the way: a percentage, a count of gaps or rule breaks, or the severity of one defect. They include the two corpus edges whose formats disagreed, critical-issue-found and drift-detected, and the two whose answers were least confident, critical-issue-found and port-relevant. The direction of each edit comes from calibration's verdicts, which decide which edges exist but not which are tested: every boundary edge is run and analyzed.

These edges are constructed, not drawn by rule, so they are reported apart from the corpus and never enter the study's final runs.

#### Runs

1. Busy arm, in two stages as calibration's: each edge 10 times in the reasoning format under the constant load, then 40 more, to 50, for each edge whose first 10 hold a minority answer. 60 to 300 calls.
2. Pinned arm: each edge 3 times in the reasoning format and once with the verdict first, as calibration's pinned arm, 24 calls.
3. P4's flag: each edge's busy replay 0 branched at its exact ties on the pinned server, at the frozen setting of gate configuration `calibration-1`.

An edge whose minority share is 20% shows a minority answer in its first 10 replays with probability 89%, one at 10% with probability 65%.

#### Tests

Experiment 7's tests, signals and rules, applied to 24 edges: the 18 corpus edges and negative controls with their calibration records, and the 6 boundary edges. These carry over unchanged:

- The primary signals, verdict log-odds and near-tie count.
- The per-answer and per-edge Spearman tests, with p-values from 10,000 shuffles of whole edges, drawn with `random.Random(0)`.
- The decision rule: a p-value below 0.05 in the predicted direction.
- The not-decidable rule, when fewer than 3 edges flip.

#### Held-Out Check

If a signal passes, a threshold for gating on it is fitted on half the edges and checked on the other half:

1. The split: the 24 edge identifiers in case-insensitive alphabetical order are shuffled with `random.Random(0)`, and the first 12 are the fitting half.
2. An answer counts as unstable when its edge flipped at all in the busy arm, since the noise floor is 0.
3. The threshold is the signal value, among those observed in the fitting half, that maximizes sensitivity plus specificity over the fitting half's answers. Ties go to the threshold that gates fewer answers.
4. On the held-out half: the share of unstable answers gated, the share of stable answers gated, and the expected calls per decision if each gated answer is resampled 3 times.

A passing signal with a held-out result is the evidence for a confidence-gated policy, decided in a new decision record before T13 builds the runtime.

### Consequences

- If a signal passes, CGEE gains a gate that needs only the per-token probabilities of one answer.
- If none passes on edges that do flip, the confidence gate is answered for this model and stack, and the gated policies stay P2 and P4.
- If fewer than 3 edges flip, the nudges did not reach the model's boundary, and that is reported. A further variant per condition is a new experiment.
