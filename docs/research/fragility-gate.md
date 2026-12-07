# Per-Edge Fragility Gate

The per-edge fragility gate is a proposed way for CGEE to decide which routing decisions to trust. It checks, from the first answer, whether the decision is fragile: whether a word the model was torn over, chosen the other way, would have led to the opposite verdict. A robust decision is accepted. A fragile one is not acted on blindly: it is escalated, and the word it hinges on is recorded. [ADR 0006](../decisions/0006-gate-mechanism.md) adopts it as a second gated policy, P4, alongside the instability-gated fallback. Its prototype was tested on the pilot edges in Milestone 3, with the results summarized under [Limits and Open Questions](#limits-and-open-questions). This page describes what it is and why the experiments point to it. The [Proposal Drift](proposal-drift.md#gate-mechanism) page records how it departs from the proposal.

## The Problem It Addresses

A routing decision is fragile when its outcome is set by something other than the pipeline state: the arithmetic of the server, or the wording of the question. The experiments found both on the build-warnings edge:

- Under load, its reasoning answer says yes about four times in five and no about one time in five (Experiments [3](../experiments/03-high-load.md), [4](../experiments/04-constant-load.md) and [5](../experiments/05-reasoning-under-load.md)).
- Asked in three answer formats, it says yes, no and yes ([Experiment 6](../experiments/06-verdict-first.md#verdict-by-answer-format)).

The proposal's gate reads the probability of the verdict token and resamples when that probability is uncertain. On build-warnings the verdict token gives yes a probability of about 0.98, so that gate accepts the answer without a second look.

A fragile decision is not repaired by making the server deterministic. On a server that runs one request at a time, build-warnings says yes every time, but that yes still rests on near-ties settled by one fixed tie-break and one exact sequence of arithmetic. A change of batch, hardware or wording can tip it. Determinism makes the answer repeatable, not well founded.

## How Ties Decide Answers

A language model writes an answer one token at a time, and at temperature 0 it takes the most likely token at each step. [Experiment 5](../experiments/05-reasoning-under-load.md#how-ties-are-broken) kept the five most likely tokens at every step and found:

- The two most likely tokens are often exactly tied or one step of 0.125 apart in log-probability, at about one token in ten.
- Most such near-ties are between words that lead to the same verdict, such as " warning" and " notice".
- A few lead to opposite verdicts. On build-warnings, " that" against "," after "future compatibility risks" decides whether the reasoning goes on to "should be addressed before shipping, but it is ready" or "meaning it is not ready to ship".
- Batching noise moves such a pair by a step or two: one token ahead, the two tied, or the other ahead. Whichever state is reached picks the word, and the reasoning follows the word to its verdict.

A near-tie that leads to opposite verdicts is a consequential near-tie. A decision with one is fragile. A decision with none is robust to these one-word changes.

## How It Would Work

For each edge evaluation:

1. Ask once, on a server that runs one request at a time, keeping the most likely tokens at every step of the answer. That server is deterministic, so every later step can be repeated exactly.
2. Find the near-ties before the verdict: the positions where the two most likely tokens are within a set gap in log-probability. The gap is fitted for each model and serving stack. On the pilot's model, log-probabilities fall on steps of 0.125, and the locked-in answers of Experiment 5 chose their token within two steps.
3. At each near-tie, take the other token, let the model finish the answer from there, and read its verdict. This is a branch.
4. If every branch reaches the first answer's verdict, the decision is robust, and it is accepted.
5. If any branch reaches the opposite verdict, the decision is fragile. It is escalated, and the record names the position and the two words it hinges on.

A second, optional check asks the question in a short answer format, one word or verdict first, and treats a verdict that differs from the reasoning answer's as a further sign of fragility.

The cost grows with the number of near-ties, not with a fixed resample count. On build-warnings an answer has about 80 tokens before its verdict, with about eight near-ties within one step and about eleven within two, so at most eleven extra completions, each shorter than the first answer because it starts partway through.

## How It Fits CGEE

The gate keeps CGEE's structure and changes what two runtime components do:

| Component | In the proposal | With the fragility gate |
| --- | --- | --- |
| R1 Single evaluation | One call, returning the decision and p | One call, returning the decision and the most likely tokens at every step |
| R2 Confidence gate | Accepts when p is outside the uncertainty band | Accepts when no near-tie leads to the opposite verdict |
| R3 Bounded resampler | Re-asks k times and takes the majority | Completes one branch per near-tie, deterministically |
| R4 Escalation handler | Hands an unsettled vote to a typed predicate or a person | Unchanged, for fragile decisions |
| R5 Trace log | One record per transition | Also records each consequential near-tie and its two words |

Calibration keeps its role of fixing the gate's settings above measured noise, but fits different settings:

- The near-tie gap that counts, in log-probability, fitted for the model and serving stack.
- The largest number of branches per decision.

The proposal's instability-gated fallback measures each edge's flip rate offline, by replaying it many times under load. The fragility gate decides per evaluation, from the first answer. The two are complementary: the fallback's measured flip rates are the reference a fragility gate is validated against.

## Value in the Bigger Picture

- It catches arbitrary decisions whatever their cause, whether batching noise or the wording of the question, because both act through the same near-ties.
- It works on a deterministic server, where resampling at temperature 0 returns the same answer every time and cannot detect anything.
- Every result can be repeated and explained. A fragile decision comes with the words it hinges on, which point to what is ambiguous in the edge condition.
- A robust decision is accepted after a check of its near-ties, and a fragile one costs at most one branch per near-tie, so the extra cost follows how torn the model was rather than a fixed resample count.
- It turns run-to-run flips from a nuisance to suppress into a signal: a decision that can flip is a decision the model has not settled, and the right response is escalation or a clearer condition, not a vote.

## Limits and Open Questions

- A branch changes one word. A flip that needs two near-ties to go the other way is not caught by single branches.
- It needs more of the serving stack than repeated calls do, as the [preconditions of ADR 0006](../decisions/0006-gate-mechanism.md#preconditions) set out.
- The prototype on the pilot edges ([results](../../analysis/fragility/results.md), [Experiment 7](../experiments/07-instability-predictors.md#gate-fit)):
    - Branching only the first exact tie, a near-tie gap of 0 and a branch limit of 1, flags build-warnings and no other pilot edge.
    - Wider settings also flag review-approve and smoke-tests-pass, which never flipped: each has one branch, at a gap of 0.375 or 0.5, that reaches the other verdict.
    - Build-warnings' branches reach the opposite verdict at four of the load runs' lock-in points, tokens 8, 22, 49 and 51, and the same verdict at token 30. The other lock-ins lie on answers whose earlier tokens differ from the pinned answer.
    - Branches on the pinned and the busy server gave the same flags.
    - A check costs one branch per near-tie branched, about 40 generated tokens each.
- The setting is fitted on one edge known to flip, so it is narrow. On the corpus, it flags none of the 18 edges' first busy answers, and none of them flipped in calibration, so the corpus has not yet shown whether it flags edges that do flip.
