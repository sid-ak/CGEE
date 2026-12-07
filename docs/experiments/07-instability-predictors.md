# Experiment 7: Predicting Instability From One Answer

- Task: T12 (#19)
- Plan: the gate fitting rules were registered in commit `29b98db` and the predictor test in this page's commit. Both came before any calibration result was read, while calibration's calls were under way. This experiment makes no calls of its own beyond the fragility checks of the predictor test's last signal. It analyzes the calibration records that [evaluation protocol v1](../protocol_v1.md) governs.
- Results: [`analysis/instability_predictors/results.md`](../../analysis/instability_predictors/results.md), generated from `data/raw/calibration/` and the branches in `data/raw/fragility/corpus_branches/`. The fit is in [`analysis/gate_fit/results.md`](../../analysis/gate_fit/results.md) and [`configs/gate_config.json`](../../configs/gate_config.json).

## Results

### Predictor Test: Not Decidable

None of the 18 edges flipped. Every corpus edge and every negative control took one route in all 50 of its busy-server replays, 900 answers in all, so no edge reached the second stage. Rule 6 applies: with fewer than 3 flipping edges, no signal can be tested, and every correlation is 0 with a shuffle p-value of 1.

The positive control flipped as before, 35 minority answers in 200 (17.5%, interval 12.5% to 23.5%), within the intervals of the pilot's constant-load runs. The busy server was therefore as noisy as in Experiments 4 and 5. The corpus edges did not flip under it.

Without a verdict, three observations are recorded:

- The proposal's band would gate stable edges. On corpus-critical-issue-found, 78% of answers have a verdict probability between 0.1 and 0.9, and on corpus-port-relevant 24%. Neither flipped in 50 replays.
- Near-ties are common on edges that never flip. The median answer has between 0 and 21 near-ties within 0.25, and every negative control but one has at least one.
- Format disagreement marks two corpus edges, critical-issue-found and drift-detected: their pinned verdict-first answer reaches no where the reasoning answer reaches yes. Neither flipped under load, so that disagreement is a different instability from run-to-run flips. Under the format nondeterminism the study counts, both are unstable.

P4, at the setting frozen below, flags none of the 18 edges' first busy answers. 11 of them have an exact tie before the verdict, and the branch from the first tie reached the same verdict every time.

### Gate Fit

By the rules below, from `uv run python -m cgee.gate_fit --p4-gap 0.0 --p4-limit 1 --p4-load sequential`:

- P2: the largest negative-control flip rate is 0, so any flip would gate a corpus edge, and none flipped. No corpus edge is gated. The resample count is 3 and the margin 1, the smallest values, and P2 costs 1 call per transition, inside the cost bound of 1.6.
- P4: the fragility prototype on the pilot edges ([results](../../analysis/fragility/results.md)) found that a near-tie gap of 0 and a branch limit of 1 flag build-warnings and no other pilot edge. Build-warnings' branches, against the eight lock-in points of Experiment 5:
    - Reached the opposite verdict at tokens 8, 22, 49 and 51, by the same swap of words the load runs made.
    - Reached the same verdict at token 30, by the same swap.
    - Token 63 is a near-tie on the pinned answer, but between other words than the load runs' swap, and its branch reached the same verdict.
    - Tokens 47 and 50 are not near-ties on the pinned answer: those lock-ins lie on answers whose earlier tokens differ from it. Token 50's swap is token 49's, one position later.
- P4 is kept: a setting separates the pilot edges, and the branches reproduce the lock-in points that lie on the first answer's own path, all but token 30. That reading of the acceptance check is recorded in the [Milestone 3 explanation](../milestones/Milestone-3-Explanation.md#learnings).
- The pinned and the busy branch server gave the same flags and the same lock-in results, so branches run on the pinned server.

The configuration is `calibration-1`.

## Plan

### Context

The proposal's gate reads the probability of the verdict token and resamples when it falls inside a band such as 0.1 to 0.9. In reasoning answers the verdict token is already settled: build-warnings states its verdict at about 0.98, yet its minority share under the constant load is 25.5% and 21.5% ([Experiment 4](04-constant-load.md), [Experiment 5](05-reasoning-under-load.md)). That band cannot see it.

The confidence is not empty, only on the wrong scale. Counted from the 5 most likely tokens kept at every token of Experiment 5's answers, outside its results file, over the tokens before the verdict:

| Signal, per answer, median | Build-warnings, 400 answers, flips | Review-approve, 100 answers, never flips |
|---|---|---|
| Probability of the verdict token | 0.982 (lowest 0.706) | 1.000 (lowest 0.999) |
| Near-ties, gap of at most 0.25 | 11 | 3 |
| Exact ties | 4 | 1 |
| Mean entropy of the 5 kept tokens | 0.66 | 0.53 |

Two edges cannot show that any of these signals predicts instability. This experiment tests them on the calibration edges.

The gate is meant for serving stacks outside the operator's control ([ADR 0007](../decisions/0007-evaluation-serving-condition.md)), where a pipeline sees one answer from a busy server and no pinned answer exists. The signals are therefore read from the busy server's answers, each of which is one answer a pipeline could have received.

The fitting rules of the two gated policies of [ADR 0006](../decisions/0006-gate-mechanism.md) are registered here as well, because they read the same calibration records and were fixed under the same condition: before any result was read.

### Decision

#### Edges and Outcome

- The edges: the 12 corpus edges and the 6 negative controls, 18 in all. The positive control is reported beside them and left out of the tests, because it was chosen for flipping.
- The outcome: each edge's flip rate on the busy server in calibration, over the routes yes, no and no verdict, from all its calibration replays.

#### Answers

Every reasoning answer of the busy-server calibration is used, from both stages. Each is a single answer as a pipeline would receive it, so no replay is singled out.

#### Signals

Computed from one answer, over the tokens before its verdict token:

1. Verdict log-odds, primary: log(p / (1 − p)), where p is the probability of the verdict token the answer took. Lower predicts more flips. An answer with no verdict counts as 0.
2. Near-tie count, primary: the positions where the most likely token leads the second by at most 0.25 in log-probability. Higher predicts more flips.
3. Exact-tie count: the positions where the two are level. Higher predicts more flips.
4. Mean entropy: at each position, the entropy of the 5 kept probabilities after scaling them to sum to 1, averaged over the positions. Higher predicts more flips.
5. In the proposal's band: whether p lies between 0.1 and 0.9. For an edge, the share of its answers in the band. Higher predicts more flips.

Two further signals need more than the one answer, and are each computed once per edge:

6. Format disagreement: whether the edge's pinned verdict-first answer reaches a different verdict from its pinned reasoning answer.
7. P4's flag: whether the fragility gate, at the settings frozen in the gate configuration, flags the edge's first busy-server answer, replay 0. Computed only if P4 is not dropped.

#### Tests

1. Per-answer test, primary. For each of signals 1 to 4, every answer is paired with its edge's flip rate, and the pairs of all 18 edges are compared by Spearman's rank correlation, tied values taking their average rank. Answers of one edge are not independent, so the p-value comes from reordering whole edges: the flip rates are shuffled among the edges 10,000 times, drawn with `random.Random(0)`, each edge's answers keeping their shuffled rate, and the p-value is the share of shuffles whose correlation is at least as strong in the predicted direction.
2. Per-edge test. For each of signals 1 to 5, the median of the signal over an edge's answers is compared with its flip rate across the 18 edges, by Spearman's rank correlation with the same shuffles.
3. Signals 6 and 7 split the edges in two. The pooled minority share of each group is reported with its 95% Clopper-Pearson interval.
4. A signal locates instability when its correlation is in the predicted direction with a p-value below 0.05, in the per-answer test for signals 1 to 4 and in the per-edge test for signal 5. Signals 6 and 7 do when the flagged group's interval lies wholly above the other group's.
5. Signals 1 and 2 are the primary ones. The other five are reported in full, as exploratory: with seven signals, one passing by chance is not unlikely.
6. When fewer than 3 of the 18 edges flip at all in calibration, the tests are reported as not decidable, and the signals' values are reported without a verdict.
7. For comparison, signals 1 to 4 are also computed on each edge's pinned reasoning answer and reported beside the busy-server results, without a verdict.

#### Gate Fitting Rules

Registered in commit `29b98db`, and kept here as written there.

##### Instability-Gated Policy (P2)

The inputs are the busy-arm calibration records of evaluation protocol v1: each corpus edge's flip rate and minority share under the constant load, and each negative control's flip rate. A route is yes, no or no verdict, as the protocol counts them. The positive control is reported, never fitted on.

1. Threshold: the largest flip rate among the negative controls. A corpus edge is gated when its calibration flip rate is above the threshold, so it flipped more than any edge whose answer is not in question. When every negative control's flip rate is 0, any flip gates an edge.
2. Resample count k: the smallest odd k among 3, 5, 7 and 9 for which, at every gated edge, a majority of k votes takes the edge's calibration majority route with probability at least 0.9. Each vote is taken to follow the route of a replay drawn at random from the edge's calibration replays. When no k reaches 0.9 at some gated edge, k is 9, and that edge's undecided votes escalate.
3. Settlement margin: the smallest lead, from 1 up to k, by which the majority must win for the vote to settle, such that at every gated edge a vote settles on a route other than the calibration majority with probability at most 0.05. A vote that does not reach the margin escalates.
4. Cost check: the expected calls per transition across the corpus are 1 + k times the share of gated corpus edges. They are compared with 40% of the uniform-resampling bound, k + 1, and the result is reported. A failed check does not change the settings: it is the cost criterion's finding.

##### Fragility-Gated Policy (P4)

The inputs are the branch records of the fragility prototype on the pilot edges (T11.1). The corpus edges are never used.

1. Near-tie gap and branch limit: the smallest gap, and then the smallest branch limit, that flag every pilot edge known to flip and no pilot edge known not to, as `cgee.fragility report` finds them.
2. Branch server: the server on which the branches reproduced the positive control's lock-in points. When both did, the pinned server, because its branches repeat exactly.
3. When no setting separates the pilot edges, or the branches do not reproduce the lock-in points, P4 is dropped before any corpus run, as ADR 0006 provides, and the result is reported.

### Consequences

- If a free signal, 1 to 4, locates instability, a gate on it needs nothing from the serving stack beyond per-token probabilities. That would be a candidate for a corrected confidence-gated policy, decided in a new decision record before the study freeze.
- If none does, the report states that one answer's confidence does not locate unstable decisions on this stack, and the gated policies rest on measured instability (P2) and on branching (P4).
- The gate configuration of T12 records the fitted P2 and P4 settings, whatever this experiment finds.
