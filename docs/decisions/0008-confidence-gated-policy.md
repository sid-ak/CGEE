# 0008. Confidence-Gated Policy on Verdict Log-Odds

- Status: Accepted
- Date: 2026-12-07
- Task: before T13 (#20)

## Context

The proposal's gate resamples a decision when the probability of its verdict token lies in a band such as 0.1 to 0.9. [ADR 0006](0006-gate-mechanism.md) set it aside: in reasoning answers the verdict token is nearly settled, and build-warnings flips while its verdict probability is about 0.98, outside any such band.

Experiments 7 to 9 looked for an edge-level signal in one answer:

- [Experiment 7](../experiments/07-instability-predictors.md): none of the 18 corpus edges and negative controls flipped, so no signal could be tested.
- [Experiment 8](../experiments/08-boundary-set.md) and [Experiment 9](../experiments/09-single-borderline-item.md): of 9 corpus snapshots nudged toward the model's boundary, one flipped, boundary-drift-detected. With build-warnings, the positive control, 2 of the 28 edges tested on the busy server flip.

Counted from the busy-server records outside any registered test, with `cgee.predictors.verdict_log_odds`, the verdict log-odds, log(p / (1 − p)) of the verdict the answer took, separate the two flipping edges from the rest:

| Threshold on verdict log-odds | Answers not below it, of the 250 on the 2 flipping edges | Answers below it, of the 980 on the 26 stable edges |
|---|---|---|
| 3 | 206 | 65 (6.6%) |
| 4 | 80 | 104 (10.6%) |
| 5 | 1 | 104 (10.6%) |
| 6 | 0 | 105 (10.7%) |
| 7 | 0 | 160 (16.3%) |

The highest verdict log-odds of any answer on a flipping edge is 5.12, a build-warnings answer, and many build-warnings answers lie just under 5.

The proposal's signal works on another scale: not a band around 0.5, but a cutoff near certainty. The threshold above was read from the same data it is shown on, with 2 flipping edges, so it is a hypothesis to be tested on new replays.

## Options Considered

1. Fit the threshold later, on the final runs. The final runs would then be both fitting and evaluation data.
2. Drop the confidence gate. This discards the one signal that separated the flipping edges.
3. Fix the threshold now, before any final run, and evaluate it on the final runs as a fifth policy.

## Decision

Option 3. P5, confidence-gated:

- One reasoning answer. When its verdict log-odds are below 6, a verdict probability below 0.9975, k more answers are asked and the route is the majority of those k. When the majority does not lead by the settlement margin, the transition escalates.
- k and the settlement margin are P2's, from gate configuration `calibration-1`: 3 and 1. The first answer is not one of the k votes, as in P2.
- An answer with no verdict has log-odds 0, so it is resampled.
- The threshold, 6, is the smallest whole number at which every answer of both flipping edges falls below it. It is fixed by this record and is not refitted on any later data.
- P5 needs per-token probabilities of the verdict token, and nothing else from the serving stack.

## Consequences

- P5 joins the final runs, 50 replays of every corpus edge and of the positive control, like P1, P2 and P4. It also joins T15's pilot.
- The runtime of T13 implements P5 alongside P2 and P4. The gate configuration records P5's threshold in a version 3.
- The premise check (EQ2) gains a direct form: whether P5's gated answers come from edges whose P1 minority share is higher.
- On the corpus, where no edge flipped in calibration, P5 would have resampled 94 of the 600 calibration answers, 15.7%: 49 of corpus-critical-issue-found's 50 and 45 of corpus-port-relevant's 50, the two edges whose answers are least confident. That cost buys nothing if those edges stay stable in the final runs, and the final runs measure it.
