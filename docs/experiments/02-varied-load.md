# Experiment 2: Varied Load

- Task: T06.5 (#90)
- Plan: registered in commit `030081d`, before any of its calls, and kept below as written
- Results: [`analysis/pilot_varied/results.md`](../../analysis/pilot_varied/results.md), generated from `data/pilot_varied/`
- Former number: ADR 0007

## Results

480 replays with 1 to 15 background requests running. Within the varied cells the outcome stays C: build-warnings with reasoning answers gave no twice in 30, below 3 in 30. Pooled across all loads the same edge gave no 32 times in 90, a meaningful flip from a first call at 0.9933, outside 0.3 to 0.7: outcome B.

The varied load also produced variation the regular mixed load had hidden. Most reasoning cells diverge within the cell, between tokens 7 and 52, and one-word cells have up to 10 distinct probabilities.

## Plan

### Context

The reproduction pilot (ADR 0006) ended in outcome C: in none of its 32 cells did a single replay give a different answer from the other 29. ADR 0006 and that outcome stand as recorded.

One result falls outside what ADR 0006 counted. On the build-warnings edge, with reasoning answers:

- The sequential cell answered yes 30 times, with P(yes) 0.9933.
- The mixed cell answered no 30 times, with P(yes) between 0.020 and 0.026.
- The two answers share their first 51 tokens. At the next token the model chose differently, and the rest of the reasoning followed that choice to the opposite verdict.

A pipeline cannot choose how busy its server is when a question arrives. The same input getting yes at one moment and no at another is therefore run-to-run non-determinism under realistic conditions, even though each answer was consistent within its own load condition. ADR 0006 measured disagreement only within one condition, so it scored this as zero.

The pilot's mixed condition was also more regular than real traffic:

- Each replay waited until all 15 background requests were running, and the next replay waited until they had all finished.
- Every replay therefore met almost the same server state. A mixed cell had at most 8 distinct values of P(yes) in 30 replays, against 12 in 30 in the earlier batch-size probe, whose requests arrived at random moments.

This follow-up was prompted by a result seen after the pilot ran. It is a separate decision with its own rules, fixed before any of its calls, and it does not change how ADR 0006's outcome is read.

### Options considered

How to vary the load:

- Keep ADR 0006's mixed condition and run more replays: the condition would stay regular, so more replays would mostly repeat the same server state.
- Background traffic that runs for a whole cell, with random gaps between background requests and replays sent at random moments: the number of requests in flight rises and falls, as on a shared server.

How to count flips:

- Within each load condition only, as ADR 0006 does.
- Also across load conditions: pool every replay of one edge and format, whatever the load, because a caller sees all of them.

### Decision

Run a follow-up pilot under a third load level, `varied`, and apply ADR 0006's rules both to the varied cells and to pooled cells. Everything not stated here is as in ADR 0006.

#### Varied load

- 15 background workers start at the beginning of a cell and run until its last replay has returned.
- Each worker waits a random idle gap of 0 to 3 seconds before each background request, so the number in flight rises and falls.
- Background requests have ADR 0006's lengths: about 100 to 2,500 prompt tokens and 64 to 512 output tokens, streamed.
- Each replay is sent after a random gap of 0.5 to 3 seconds from the previous replay's answer, the first one after the same kind of gap from the start of the background traffic.
- Each record states how many background requests were in flight when its request was sent.
- Every random draw comes from a generator seeded by the cell, so the sequence of gaps and lengths repeats when the pilot is run again. The batch composition at each step still depends on timing, which is the condition under test.

#### Edges, formats and size

- The 8 edges of ADR 0006's run, with the closeness classes their screening gave them.
- Both answer formats, `one_word` and `reasoning`.
- 8 edges × 2 formats × 30 replays: 16 cells, 480 calls, on the same temporary server (`configs/pilot_server.yaml`).

#### First-call probability

The first-call P(yes) of an edge and format is replay 0 of ADR 0006's sequential cell for that edge and format. Sequential replays were identical in every cell, so they are not run again.

#### Pooled cells

A pooled cell holds every replay of one edge and format across all three loads: the sequential and mixed cells of ADR 0006 and the varied cell of this pilot, 90 replays. Its flip rate and minority answers are computed as for any cell. A meaningful flip in a pooled cell is a minority share of at least 10%, which is ADR 0006's 3 in 30, scaled to the pooled count.

#### Decision rules

ADR 0006's rules (outcome C first, then the predicts test that separates A from B) are applied twice, and both outcomes are reported:

- To the varied cells, with ADR 0006's threshold of 3 minority answers in 30: flips within one load condition.
- To the pooled cells, with the 10% threshold: flips across the load conditions a pipeline meets.

The pooled outcome is the primary result, because it matches what a pipeline on a shared server would see.

#### Pilot 1 under the pooled view

Pooling ADR 0006's sequential and mixed cells alone already gives the build-warnings edge, with reasoning answers, 30 minority answers in 60. That is a meaningful flip on a close-call edge, with a first-call P(yes) of 0.9933, outside the predicted range. This is recorded as an observation made after the run, and it is the reason the pooled measure exists. It is not a pre-registered result. This follow-up is where the pooled measure is fixed before the data.

#### Records

- Records go to `data/pilot_varied/`, in the pilot record format, with the load value `varied`. Adding the value leaves every existing pilot record valid, so the format stays at version 1.
- Results go to `analysis/pilot_varied/results.md`, written by `cgee.pilot_analysis`.
- Every run is logged in `data/run_log.jsonl` (ADR 0005).

### Consequences

- The pilot runner keeps ADR 0006's mixed procedure unchanged, so the first pilot can still be reproduced, and adds the varied procedure beside it.
- The analysis gains options for the data folder, the folder that supplies first-call probabilities, and the cells the rules apply to. Its defaults still regenerate the first pilot's results unchanged.
- The run takes about 30 minutes, because no replay waits for the background traffic to drain.
- If the pooled outcome is B, the evidence points to the instability-gated fallback: on the one edge seen so far, a first call at 0.9933 still flipped across loads.
