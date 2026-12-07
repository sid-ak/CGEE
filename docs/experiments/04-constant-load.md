# Experiment 4: Constant Load

- Task: T06.7 (#94)
- Plan: registered in commit `63db68f`, before any of its calls, and kept below as written
- Results: [`analysis/pilot_constant/results.md`](../../analysis/pilot_constant/results.md), generated from `data/pilot_constant/`
- Former number: ADR 0009

## Results

| Cell | Answers | Minority share (95% interval) | First-call probability |
|---|---|---|---|
| Build-warnings, reasoning | yes 149, no 51 | 25.5% (19.6% to 32.1%) | 0.9933 |
| Build-warnings, one word | yes 200 | 0% (0% to 1.8%) | 0.5626 |

With all 15 background requests on the server at every send, the reasoning answer flips 51 times in 200: outcome B within the cells and pooled. The interval overlaps the high load's 12.9% to 24.0%, so the run detects no difference between a moving and a fixed number of requests. Holding the number at 15 did not stop the flips.

Fifteen on the server is not fifteen producing output. A request that replaces a finished one reads its prompt first, for a fraction of a second, before its output starts. At the send of the 200 one-word replays, all 15 were on the server every time, and all 15 were producing output 71 times. At the minority answers' forks, 12 to 15 background requests were producing output, and in 24 of the 51 all 15 were, with none reading a prompt. The majority answers at the same tokens met 11 to 15. The forks fall at seven tokens: 8, 30, 47, 49, 50, 51 and 59.

## Plan

### Context

Under the high load (ADR 0008), build-warnings with reasoning answers gave no 36 times in 200, outcome B within one load condition. That load kept between 10 and 15 background requests running, and the number kept moving: 10 workers sent without pause and 5 paused at random.

Two things changed from one replay to the next under that load:

- How many requests were running.
- What the running requests were: their prompt lengths, how far each was into its answer, and which were reading a prompt at a given step.

The fork analysis showed every minority answer forking with 10 to 15 requests producing output, the same range the majority answers met. It cannot say whether the moving count matters.

ADRs 0006 to 0008 and their outcomes stand as recorded. This run is a separate decision with its own rules, fixed before any of its calls.

### Options considered

How to hold the count fixed:

- 15 workers that never pause: each sends its next background request as soon as the previous one finishes. The count of requests sent and not finished stays at 15, apart from the few milliseconds between one request's end and the next one's send. The contents of the batch still change.
- A fixed set of 15 background requests that all run longer than any replay: the batch's contents would barely change either, but a 512-token answer takes 3 to 5 seconds, so every background request would need thousands of output tokens and the run would take several times longer.

Which edge, and how many replays: the same as ADR 0008, so that the two cells differ only in the load.

### Decision

Run build-warnings in both answer formats, 200 replays each, under a fifth load level, `constant`, with the high load's streaming and timeline. Everything not stated here is as in ADR 0008.

#### Constant load

- 15 background workers start at the beginning of a cell and run until its last replay has returned.
- Every worker sends each background request as soon as its previous one finishes. None pauses.
- Background requests have ADR 0006's lengths: about 100 to 2,500 prompt tokens and 64 to 512 output tokens, streamed.
- The first replay waits until every worker's first background request has started producing output. Each replay is then sent after a random gap of 0.5 to 3 seconds from the previous replay's answer.
- With the server's limit of 16 requests per step, the replay and all 15 background requests fit in one batch, so no request waits in a queue.
- A new background request reads its prompt for a fraction of a second before its output starts. The count sent and not finished stays at 15. The count producing output dips below 15 while a new request reads its prompt, and the timeline records each such moment.
- Every random draw comes from a generator seeded by the cell, as in ADR 0007. Each worker's generator is seeded as under the high load, so the 10 workers that sent without pause there send the same sequence of background requests here.

#### Edge, formats and size

- `pilot-moderate-build-warnings`, both answer formats, `one_word` and `reasoning`.
- 1 edge × 2 formats × 200 replays: 2 cells, 400 calls, on the temporary pilot server (`configs/pilot_server.yaml`).
- First-call probability as in ADR 0008: 0.5625 for `one_word` and 0.9933 for `reasoning`.

The streaming check of ADR 0008 is not repeated: the server, its flags and the request format are unchanged.

#### Decision rules

ADR 0008's rules, with a meaningful flip at a minority share of at least 10%, 20 in 200:

- Applied to the two constant-load cells. This is the primary result.
- Applied to pooled cells holding every replay of the edge and format under every load: sequential and mixed (ADR 0006), varied (ADR 0007), high (ADR 0008) and constant, 490 replays. This is reported for continuity.

As in ADR 0008, a meaningful flip in the `reasoning` cell is outcome B, and one only in the `one_word` cell is outcome A.

The comparison with the high load is descriptive, and no rule depends on it: the two `reasoning` cells' minority shares are compared through their 95% Clopper-Pearson intervals. Intervals that do not overlap are read as a difference between the loads. Overlapping intervals are read as no difference this run can detect, not as evidence that the loads are the same.

#### Fork analysis and records

- The fork analysis of ADR 0008 is applied unchanged.
- Records go to `data/pilot_constant/`, in the pilot record format, with the load value `constant`. A constant-load record requires the background timeline, as a high-load record does. Every existing pilot record stays valid, so the format stays at version 1.
- Results go to `analysis/pilot_constant/results.md`, written by `cgee.pilot_analysis`, with the environment section of ADR 0008.
- Every run is logged in `data/run_log.jsonl` (ADR 0005).

### Consequences

- The pilot runner keeps the mixed, varied and high procedures unchanged, so every earlier run can still be reproduced.
- The run takes about 30 minutes.
- A minority share near the high load's 18% (36 in 200) would place the cause of the flips in the batch's changing contents, which a busy shared server always has, rather than in a changing count of requests.
