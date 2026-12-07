# Gate Fitting Rules

These rules turn the calibration data into the settings of the two gated policies of [ADR 0006](decisions/0006-gate-mechanism.md). They are committed before the calibration results are read, so the settings cannot be chosen for the results they give. The fitted settings are saved as the gate configuration and tagged (T12), and they do not change during the final runs.

## Instability-Gated Policy (P2)

The inputs are the busy-arm calibration records of [evaluation protocol v1](protocol_v1.md): each corpus edge's flip rate and minority share under the constant load, and each negative control's flip rate. A route is yes, no or no verdict, as the protocol counts them. The positive control is reported, never fitted on.

1. Threshold: the largest flip rate among the negative controls. A corpus edge is gated when its calibration flip rate is above the threshold, so it flipped more than any edge whose answer is not in question. When every negative control's flip rate is 0, any flip gates an edge.
2. Resample count k: the smallest odd k among 3, 5, 7 and 9 for which, at every gated edge, a majority of k votes takes the edge's calibration majority route with probability at least 0.9. Each vote is taken to follow the route of a replay drawn at random from the edge's calibration replays. When no k reaches 0.9 at some gated edge, k is 9, and that edge's undecided votes escalate.
3. Settlement margin: the smallest lead, from 1 up to k, by which the majority must win for the vote to settle, such that at every gated edge a vote settles on a route other than the calibration majority with probability at most 0.05. A vote that does not reach the margin escalates.
4. Cost check: the expected calls per transition across the corpus are 1 + k times the share of gated corpus edges. They are compared with 40% of the uniform-resampling bound, k + 1, and the result is reported. A failed check does not change the settings: it is the cost criterion's finding.

## Fragility-Gated Policy (P4)

The inputs are the branch records of the fragility prototype on the pilot edges (T11.1). The corpus edges are never used.

1. Near-tie gap and branch limit: the smallest gap, and then the smallest branch limit, that flag every pilot edge known to flip and no pilot edge known not to, as `cgee.fragility report` finds them.
2. Branch server: the server on which the branches reproduced the positive control's lock-in points. When both did, the pinned server, because its branches repeat exactly.
3. When no setting separates the pilot edges, or the branches do not reproduce the lock-in points, P4 is dropped before any corpus run, as ADR 0006 provides, and the result is reported.

## Predictors of Instability

Both gated policies rest on locating the unstable decisions. Before the calibration results are read, this section fixes which signals are tested as predictors of an edge's instability, and how. The test extends the premise check of [ADR 0006](decisions/0006-gate-mechanism.md) from P4's flag to every signal below.

### Edges and Outcome

- The edges: the 12 corpus edges and the 6 negative controls, 18 in all. The positive control is reported beside them and left out of the test, because it was chosen for flipping.
- The outcome: each edge's flip rate on the busy server in calibration, over the routes yes, no and no verdict, from all its calibration replays.

### Predictors

Each predictor is computed from one answer: the edge's first reasoning answer on the pinned server, before its verdict token. The signals need nothing beyond that answer, except the last two:

1. Verdict log-odds, primary: log(p / (1 − p)), where p is the probability of the verdict token the answer took. Lower predicts more flips. An answer with no verdict counts as 0. This is the proposal's confidence signal on a scale that separates 0.98 from 0.9999.
2. Near-tie count, primary: the positions where the most likely token leads the second by at most 0.25 in log-probability. Higher predicts more flips.
3. Exact-tie count: the positions where the two are level. Higher predicts more flips.
4. Mean entropy: at each position, the entropy of the 5 kept probabilities after scaling them to sum to 1, averaged over the positions. Higher predicts more flips.
5. In the proposal's band: whether p lies between 0.1 and 0.9.
6. Format disagreement: whether the pinned verdict-first answer reaches a different verdict.
7. P4's flag: whether the fragility gate, at the settings frozen in this configuration, flags the answer. Computed only if P4 is not dropped.

### Test

1. Each of predictors 1 to 4 is compared with the flip rate by Spearman's rank correlation across the 18 edges, tied values taking their average rank. Its p-value is the share of 10,000 random reorderings of the flip rates, drawn with `random.Random(0)`, whose correlation is at least as strong in the predicted direction.
2. Predictors 5 to 7 split the edges in two. The pooled minority share of each group is reported with its 95% Clopper-Pearson interval.
3. A continuous predictor locates instability when its correlation is in the predicted direction with a p-value below 0.05. A binary one does when the flagged group's interval lies wholly above the other group's.
4. Predictors 1 and 2 are the primary ones. The other five are reported in full, as exploratory: with seven tests, one passing by chance is not unlikely.
5. When fewer than 3 of the 18 edges flip at all in calibration, the test is reported as not decidable, and the predictors' values are reported without a verdict.
