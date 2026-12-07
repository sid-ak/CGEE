# Evaluation Protocol v1

This protocol fixes how the study collects and analyzes its data before any of that data exists, so the method cannot be adjusted to fit the results. It applies the decisions of [ADR 0006](decisions/0006-gate-mechanism.md), which fixes the policies, and [ADR 0007](decisions/0007-evaluation-serving-condition.md), which fixes the serving condition, to the frozen [edge corpus](../corpus/README.md).

Version 1 is a draft. Its analysis rules are provisional until the pilot of the policies (T15) has exercised them, and the final protocol is frozen with the study release (T21). Every change after this version is a new version with a change log entry stating what changed and why.

## Edges

The edges and their snapshots are frozen in [`corpus/manifest.json`](../corpus/manifest.json):

- 12 corpus edges: real judgment conditions from public Attractor-style pipelines, each with a snapshot that leaves the condition in question ([Corpus Inventory](../corpus/inventory.md)).
- 6 negative controls: real predicate-like conditions from the same harvest, each with a snapshot that settles it, three for yes and three for no.
- 1 positive control: the pilot edge build-warnings, whose minority share under the constant load was 51 in 200 (25.5%) in [Experiment 4](experiments/04-constant-load.md) and 43 in 200 (21.5%) in [Experiment 5](experiments/05-reasoning-under-load.md).

Results are reported per edge. The controls are reported apart from the corpus and never pooled with it.

## Serving Condition

As [ADR 0007](decisions/0007-evaluation-serving-condition.md) decides:

- Busy-server arm: the temporary pilot server (`configs/pilot_server.yaml`, up to 16 requests per step) under the constant load of [Experiment 4](experiments/04-constant-load.md), 15 background workers that never pause, with background traffic seeded by the edge and the replay's first index.
- Pinned reference arm: the pinned server (`configs/serving_environment.yaml`), one request at a time.
- Every replay runs at temperature 0, in the reasoning format of [Experiment 5](experiments/05-reasoning-under-load.md), with up to 512 answer tokens and the 5 most likely tokens kept at every answer token.
- Every record carries the server manifest, the snapshot hash, the load and the in-flight count, and every run is logged in the run log.

## Policies

Each policy decides one transition: one edge evaluated against its snapshot.

| Policy | One transition | Model calls |
| --- | --- | --- |
| P1, single-shot | One reasoning answer, whose verdict is the route | 1 |
| P2, instability-gated | One reasoning answer. When the edge's calibration flip rate is above the threshold, k more answers are asked and the route is the majority of those k. When the majority does not lead by the settlement margin, the transition escalates | 1, or 1 + k |
| P3, predicate-hardened | The edge's typed-predicate rewrite evaluated over the snapshot's typed state, with no model call | 0 |
| P4, fragility-gated | One reasoning answer. At each near-tie before its verdict, up to the branch limit, the answer is completed from the other token. When any branch reaches the opposite verdict, the transition escalates | 1 + one partial completion per branch |
| P5, confidence-gated | One reasoning answer. When its verdict log-odds are below 6, k more answers are asked and the route is their majority, as in P2. Added by [ADR 0008](decisions/0008-confidence-gated-policy.md) | 1, or 1 + k |

Details fixed here:

- A route is yes, no or escalate. An escalated transition takes the route of the edge's typed rule when T18 recorded a meaning-preserving rewrite for it. Otherwise it takes the route review, a route of its own, so that a policy cannot look consistent by hiding its escalations.
- P2's threshold, k and settlement margin are fitted in T12 from the calibration data, above the negative controls' flip rate. The first answer is not one of the k votes. The [preconditions of ADR 0006](decisions/0006-gate-mechanism.md#preconditions) state what this needs of the serving stack.
- P4's near-tie gap and branch limit are found on the pilot edges in T11.1 and frozen in T12, before any corpus run. A near-tie is a position before the verdict where the chosen token's log-probability leads the next one's by no more than the gap. When there are more near-ties than the branch limit, the closest ones are branched. Where branches run, on the busy server or the pinned one, is settled by T11.1's probe.
- P3 is deterministic, so it is evaluated once per edge rather than replayed. Its flip rate is 0 by construction. What it gives up is measured as expressiveness coverage.

## Procedure

| Step | What happens | Owner |
| --- | --- | --- |
| 1 | Freeze the corpus, the controls and their snapshot hashes | T07, T08 |
| 2 | Turn the pilot runner into the study runner, writing study records with the fields above, and add the pinned reference arm | T10 |
| 3 | Prototype the fragility gate on the pilot edges and find its near-tie gap and branch limit. Probe where branches run and whether batch-invariant kernels exist | T11.1 |
| 4 | Calibration on the busy server: every corpus edge and control under P1, in two stages | T11 |
| 5 | Pinned reference arm for every corpus edge and control | T11 |
| 6 | Fit P2's settings and freeze both gates' settings in a tagged gate configuration | T12 |
| 7 | Build and test the runtime gate for P2 and P4 | T13, T14 |
| 8 | Pilot P1, P2, P4 and P5 on a few edges and check that every metric computes. Re-estimate the cost of step 11, and correct this protocol as version 2 | T15 |
| 9 | Write the typed-predicate rewrites for P3, each with a verdict on whether it keeps the condition's meaning | T18 |
| 10 | Freeze the final protocol, the analysis rules and the case list, and tag the study release | T21 |
| 11 | Final runs on the busy server: every corpus edge under P1, P2, P4 and P5, with the controls alongside. P3 is evaluated once per edge | T23 |
| 12 | Compute every metric and assess each success criterion | T22, T24 |

## Replay Counts

Calibration (step 4) runs each edge under P1 in two stages, as [Experiment 5](experiments/05-reasoning-under-load.md) did:

- Stage 1: 50 replays of every corpus edge and every control.
- Stage 2: 150 more, to 200, for every edge whose first 50 hold any minority answer, and always for the positive control.
- With no minority answer in 50, the 95% upper bound of the minority share is 7.1%. An edge whose minority share is 10% shows a minority answer in its first 50 with probability 99.5%.

The pinned reference arm (step 5) asks each corpus edge and control 3 times in the reasoning format and once with the verdict first ([Experiment 6](experiments/06-verdict-first.md)).

The final runs (step 11) replay every corpus edge 50 times under each of P1, P2, P4 and P5 ([ADR 0008](decisions/0008-confidence-gated-policy.md)), so the four are compared at the same count on the same edges. The controls run alongside:

- Each negative control: 50 replays under P1, for the noise floor at the time of the final runs.
- The positive control: 50 replays under each of P1, P2, P4 and P5, reported apart from the corpus.

Expected volume, before T15 re-estimates it:

- Calibration: 950 replays in stage 1 and 1,050 in stage 2 if 7 edges reach it, about 2,000 on the busy server, and 76 on the pinned arm.
- Final runs: 2,250 first answers: 600 for each of P1, P2 and P4, 300 for the negative controls and 150 for the positive control. P2 adds about 1,750 resamples with k = 5 on 6 gated corpus edges and the positive control. P4 adds about 5,200 partial completions with 8 branches per answer. P5, added by ADR 0008, adds 650 first answers and, at the rates its threshold gated in calibration, about 430 resamples with k = 3: 15.7% of the corpus answers and every positive-control answer.
- In [Experiment 5](experiments/05-reasoning-under-load.md), build-warnings' two constant-load stages took 248 seconds for 50 reasoning replays and 735 seconds for 150, about 5 seconds each, by the run log. At that rate, and with a partial completion taking about half as long, the runs take about 12 hours of server time.

## Metrics

For an edge replayed N times under one policy, let n_j be the number of replays that take route j.

| Metric | Definition | Owner |
| --- | --- | --- |
| Flip rate | 1 − Σ_j n_j(n_j − 1) / [N(N − 1)], over the routes yes, no and review | T22, T24 |
| Minority share | The share of replays not taking the most common route, with a Clopper–Pearson 95% interval | T22, T24 |
| Noise floor | The flip rate of the 6 negative controls pooled, under P1, in the same run | T11, T24 |
| Noise-floor delta | An edge's flip rate minus the noise floor of the same run | T24 |
| Calls per transition | Mean model calls per transition, branch completions included | T24 |
| Generated tokens per transition | Mean answer tokens generated per transition, branch completions included | T24 |
| Escalation rate | The share of transitions that escalate | T24 |
| Expressiveness coverage | The share of corpus edges a policy states without changing the condition's meaning: P1, P2, P4 and P5 by construction, P3 by T18's verdicts | T18, T24 |
| Agreement | Krippendorff's alpha per policy, edges as units and replays as coders, reported as supplementary with the caveat that replays are not independent raters | T22, T24 |
| Fragility flag | Whether P4 flags an edge's pinned reasoning answer as fragile | T11.1, T24 |
| Format agreement | Whether an edge's pinned reasoning answer and its verdict-first answer reach the same verdict | T11, T24 |
| Uniform-resampling bound | k + 1 calls per transition, a first answer and k more for every transition as P2's gated edges get, with P2's fitted k, calculated rather than run | T24 |
| Pinning reference | Zero run-to-run flips on the pinned arm, at its measured seconds per replay against the busy server's | T11, T24 |

## Draft Analysis Rules

1. Baseline: report P1's flip rate and minority share for every edge from calibration, as the first measurement of edge-decision repeatability on a busy server.
2. Premise check (EQ2), with P4's flag: edges flagged fragile on the pinned arm are compared with edges flagged robust. The premise holds when the pooled P1 minority share of the fragile edges exceeds that of the robust edges, with non-overlapping 95% intervals. With fewer than 2 edges in either group, the check is reported as not decidable.
3. Noise floor: every corpus flip rate is reported beside its noise-floor delta. A noise floor above 0 is reported as a finding.
4. Positive control: the 95% interval of its calibration minority share must overlap the intervals of the pilot's two constant-load runs, given under [Edges](#edges). If it does not, the run is checked for a change in the serving condition before any corpus result is used.
5. Consistency, for P2 and P4 separately: the policy's noise-floor delta is no more than 50% of P1's, across the corpus and across the edges where P1 flips in the final runs.
6. Expressiveness: P2's and P4's coverage equals P1's.
7. Cost: P2's and P4's calls per transition are no more than 40% of the uniform-resampling bound. P4's generated tokens per transition are reported beside its calls, because its branches are partial completions.
8. Direction: across the corpus, the direction of the difference between P1 and each gated policy is summarized with a sign test.
9. Frontier: each policy is placed on consistency against expressiveness coverage, with calls per transition alongside, and each gated policy is compared with the line joining P1 and P3.
10. Every edge is reported, including those that never flip, so no edge can be left out after the results are seen.

## Corrections for Version 2

Step 8's pilot ([results](../analysis/policy_pilot/results.md)) ran P1, P2, P4 and P5 on three corpus edges and the positive control, 10 decisions each. Every metric computed from its records. It found these corrections, to be made in version 2:

1. P2 cannot decide the positive control: the gate configuration holds calibration flip rates for the corpus edges only, and the runtime refuses an edge without one. Version 2 either adds the positive control's flip rate to the configuration, which would gate it, or reports P2 on it as not run.
2. P4's branches run on the pinned server, which cannot run beside the busy server on the one GPU. P4's final runs therefore ask their first answers on the busy server and finish the decisions on the pinned server in a second step, as the pilot did. The pinned server's branches are deterministic, so the order does not change a decision.
3. Server time, from the pilot's seconds per decision: about 0.9 hours each for P1 and P4, 1.0 hours for P2 and 2.9 hours for P5 on the busy server, plus about 2 seconds per P4 branch on the pinned server. That is about 6 hours in all, half the estimate above. P5 costs most because 2 of the 12 corpus edges have nearly every first answer below its cutoff.
4. An escalation to a person is its own route, review, in the flip rate. On the positive control, P4 escalated 7 of 10 decisions and accepted 3, so its flip rate equals P1's. The report counts escalations beside each policy's flip rate, so that a policy that escalates often is not read as unstable.

## Change Log

- Version 1: first version.
