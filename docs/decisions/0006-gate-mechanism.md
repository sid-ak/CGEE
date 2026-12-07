# 0006. Gate Mechanism: Instability-Gated Fallback and Fragility-Gated Policy

- Status: Accepted
- Date: 2026-12-06
- Task: T12 (#19)

## Context

The proposal's gate reads the probability of the deciding token, p, from the first call, accepts the decision when p lies outside a calibrated band, and otherwise re-evaluates it k times and takes the majority (FR1 to FR3). Milestone 1.5 tested the premise behind it before the corpus was built:

- p does not locate the decisions that flip. Build-warnings' reasoning answer gave no 36 times in 200 under the high load ([Experiment 3](../experiments/03-high-load.md)) and 51 times in 200 under the constant load ([Experiment 4](../experiments/04-constant-load.md)), while its first call gives yes a probability of 0.9933. Both runs meet rule B of [Experiment 1](../experiments/01-reproduction-pilot.md).
- In a reasoning answer the verdict token is already settled. Every yes answer stated its verdict with a probability between 0.974 and 0.994, and many no answers were as confident. The flips are locked in earlier, at tokens whose two most likely choices are tied or within two steps of 0.125 in log-probability ([Experiment 5](../experiments/05-reasoning-under-load.md#lock-in-points)).
- At an exact tie the same token wins every time, and batching noise moves the pair by a step or two ([Experiment 5](../experiments/05-reasoning-under-load.md#how-ties-are-broken)). A near-tie in one answer therefore marks where another run can go the other way.
- The answer format changes the verdict on the same state: build-warnings says yes in one word, no with its verdict first and yes after reasoning ([Experiment 6](../experiments/06-verdict-first.md#verdict-by-answer-format)). A vote that steadies one format's answer does not make the decision itself stable.
- On a quiet server every re-evaluation at temperature 0 returns the same answer: each sequential cell of [Experiment 1](../experiments/01-reproduction-pilot.md) gave one answer in all 30 replays. A vote can only differ when the server adds batching noise.

[Experiment 1](../experiments/01-reproduction-pilot.md)'s rule B commits the study to the instability-gated fallback, which the proposal describes in Section 3.13: the gate keys on each edge's instability measured during calibration instead of on p. That fallback has one limit. It measures the instability of an edge on one frozen snapshot, while a pipeline meets new state on every run, so it cannot know in advance whether a new decision is unstable.

The [Per-Edge Fragility Gate](../research/fragility-gate.md) decides per evaluation instead. It branches at each near-tie in the first answer and asks whether the other token leads to the opposite verdict. It has not been tested.

## Options considered

- Fallback only: follows the pre-registered rule B. It steadies an unstable edge by majority vote, but it cannot judge a state it was not calibrated on, and it does not ask whether the steadied answer follows from the state.
- Fragility gate only: decides per evaluation and works on a deterministic server, where Experiment 1 shows a vote cannot. It drops the branch that rule B committed to, and it would have no measured reference to be validated against.
- Both, as two gated policies: keeps rule B's commitment and adds the per-evaluation mechanism. The fallback's measured flip rates are the reference for the fragility gate. The final runs grow by one policy.

## Decision

The study runs both gated policies alongside single-shot evaluation (P1) and the predicate-hardened policy (P3):

- P2, instability-gated: an edge whose flip rate in calibration, under the evaluation condition of [ADR 0007](0007-evaluation-serving-condition.md), exceeds a fitted threshold gets k re-evaluations, resolved by majority with a settlement margin, and escalates when the vote does not settle. Every other edge is accepted after one call. The threshold, k and the margin are fitted in T12 above the control edges' flip rate.
- P4, fragility-gated: the gate described in [Per-Edge Fragility Gate](../research/fragility-gate.md). Its near-tie gap and largest number of branches are fitted on the pilot edges only, which form its development set, and frozen before any corpus run. It is judged on the corpus edges. Build-warnings is its main development edge, because Experiment 5 recorded the lock-in points its branches must reproduce: tokens 8, 22, 30, 47, 49, 50, 51 and 63.

The premise check (EQ2) keeps its form and changes its signal:

- The check on p is recorded as answered by Experiments 3 to 5: p does not locate the flips.
- The check is run again with P4's flag: P1's flip rate on edges the flag marks fragile must clearly exceed its flip rate on edges it marks robust.

The success criteria of proposal Section 4.13 apply to P2 and P4 separately:

- Consistency: each gated policy's flip rate, after subtracting the control edges' flip rate, is no more than 50% of P1's. With no band, it is measured across the corpus, and also on the edges where P1 flips.
- Expressiveness: unchanged.
- Cost: mean calls per transition are no more than 40% of the uniform-resampling bound. For P4, generated tokens are reported as well, because its branches are partial completions.

The research question's mechanism changes from a gate on p to a gate on measured instability (P2) or on fragility (P4). The project keeps its name. Where P4's branch completions run, on the busy server or on a pinned endpoint, is settled by a probe in the fragility-gate prototype before T12 freezes the gate configuration.

## Preconditions

Each gated policy needs something of the serving stack, and the study states it rather than assuming it:

- P2 re-evaluates at temperature 0, the same setting as every other call, as the researcher decided. Its votes therefore differ only when the serving stack adds noise, as a shared, busy server does. On a stack that returns the same answer every time, P2's votes always agree and it can only accept.
- P4 needs the most likely tokens at every answer step and a way to continue an answer from a given prefix. Many hosted APIs offer one of these or neither, and there P4 cannot run. P2 needs only repeated calls.
- P4's near-tie gap is a log-probability threshold fitted for each model and serving stack. The steps of 0.125 that [Experiment 5](../experiments/05-reasoning-under-load.md#lock-in-points) found are a property of this model's number format, not of the gate.
- The study asks every condition through its own question and answer format, so that every edge is asked the same way. A pipeline's own nodes use their own prompts and outputs, such as a PASS line or a status file; the executor dry run (T19) checks the gate on those.

## Consequences

- The runtime components change:
    - R1 returns the most likely tokens at every answer token.
    - R2 and R3 have one variant per gated policy, chosen by the gate configuration.
    - R5 records each near-tie that leads to the opposite verdict.
- The gate configuration schema and the policy values in the decision record need a new version.
- The final runs hold four policies instead of three, and P4 adds one completion per near-tie.
- The band-conditional decomposition (proposal Figure 4.2) is replaced by a decomposition by P4's flag.
- If the prototype's branches do not reproduce the lock-in points the load runs reached on build-warnings, P4 is dropped before the corpus runs and the result is reported. P2 is unaffected.
