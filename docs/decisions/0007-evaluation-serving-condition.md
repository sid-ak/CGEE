# 0007. Evaluation Serving Condition: Constant Load With a Pinned Reference

- Status: Accepted
- Date: 2026-12-06
- Task: T09 (#16)

## Context

The proposal replays every edge under a pinned serving configuration (FR7) and measures the noise floor by replaying control edges across batch sizes (FR8). Milestone 1 and 1.5 showed:

- The pinned server, one request at a time at temperature 0, is fully deterministic. Milestone 1's smoke test gave 30 identical answers, and each sequential cell of [Experiment 1](../experiments/01-reproduction-pilot.md) gave one answer in all 30 replays. On it single-shot evaluation (P1) has a flip rate of 0, so a gate has nothing to reduce.
- Decisions flip within one load only when the load stays high. The mixed load met almost the same server state at every replay ([Experiment 1](../experiments/01-reproduction-pilot.md)), and the varied load let the server go quiet ([Experiment 2](../experiments/02-varied-load.md)): neither produced a meaningful flip within a cell. Build-warnings' reasoning answer flips under the high load, 36 in 200 ([Experiment 3](../experiments/03-high-load.md)), and the constant load, 51 in 200 ([Experiment 4](../experiments/04-constant-load.md)). In [Experiment 5](../experiments/05-reasoning-under-load.md) it gave 32 and 43 in 200, and the intervals of the two loads overlap.
- The edges written as clear never flipped under any load in Experiments 1 and 2, so a batch-size sweep of clear control edges measures a flip rate near 0.
- Reasoning answers flip where one-word answers ([Experiment 4](../experiments/04-constant-load.md), 0 in 200) and verdict-first answers ([Experiment 6](../experiments/06-verdict-first.md), 0 in 50) do not, and the three formats reach different verdicts on build-warnings.

Run-to-run flips can also be removed at the serving layer, at a cost in throughput: by running one request at a time, as the pinned server does, or by batch-invariant kernels ([[22]](../research/proposal.md#ref-he2025)). Whether vLLM 0.34.0 offers batch-invariant kernels for Qwen3.5-9B has not been checked.

## Options considered

- Pinned server, as proposed: matches FR7, but P1 never flips on it (Experiment 1), so only format variation could be measured.
- Busy server under the mixed or varied load: produced no meaningful flip within a cell (Experiments 1 and 2).
- Busy server under the high load: flips as often as the constant load (Experiment 5), but the number of requests on the server moves between 10 and 15, which is harder to state and to reproduce.
- Busy server under the constant load, with the pinned server as a reference arm: the condition a shared server meets, stated in one number, with the deterministic answer of every edge alongside it.

## Decision

The study's evaluation runs on a busy server under the constant load, with a pinned reference arm:

- Every policy's replays run on the temporary pilot server (`configs/pilot_server.yaml`, up to 16 requests per step) under the constant load as built in Experiment 4: 15 background workers that never pause.
- The answer format is reasoning ending in a verdict, as in Experiment 5, because it is the only format that flipped. The 5 most likely tokens are kept at every answer token, which Experiment 5 needed to read the margin at each lock-in point.
- The noise floor is the flip rate of the control edges under the same constant load. It replaces the batch-size sweep, which Experiments 1 and 2 show would measure near 0.
- The controls are of two kinds:
    - Negative controls: control edges whose answer is unambiguous, which should never flip.
    - A positive control: build-warnings, which flips at a known rate under this load, 21.5% to 25.5% in Experiments 4 and 5. It shows that a run can detect a flip. It stays outside the corpus, as Experiment 1 requires, and is reported separately from it.
- The pinned reference arm replays every corpus and control edge a few times on the pinned server, in reasoning format, and asks each once for its verdict first. It gives each edge's deterministic verdict and its format agreement, the second kind of nondeterminism that Experiment 6 found.
- Pinning is reported as a reference point beside the uniform-resampling bound: zero run-to-run flips, at the throughput cost measured on the pinned server.
- A probe checks whether vLLM 0.34.0 offers batch-invariant kernels for Qwen3.5-9B. If it does, they are added as a further reference point. If not, that is stated as a limitation.

Protocol v1 (T09) sets the replay counts.

## Consequences

- The study departs from FR7 and FR8 as written. [Proposal Drift](../research/proposal-drift.md#serving-condition) records it.
- The study runner needs the pilot runner's background load, and each replay's flip status depends on the traffic around it. A replay is reproducible in distribution, not exactly.
- Resampling (P2) can now produce votes that differ, because each vote meets a different server state.
- Runs take longer than on the pinned server, and the background requests add GPU time.
- If the negative controls flip under the constant load, the noise floor matters and is subtracted as the proposal planned. If batch-invariant kernels are available, they remove run-to-run flips on this stack only. The gate is meant for serving stacks outside the operator's control, such as hosted APIs and shared servers, where neither pinning nor such kernels are available, so the kernels are a reference point and do not change what the gate is judged on.
