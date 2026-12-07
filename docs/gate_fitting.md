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
