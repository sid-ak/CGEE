# Experiment 3: High Load

- Task: T06.6 (#92)
- Plan: registered in commit `4a9abc6`, before any of its calls, and kept below as written
- Results: [`analysis/pilot_high/results.md`](../../analysis/pilot_high/results.md), generated from `data/pilot_high/`
- Former number: ADR 0008

## Results

| Cell | Answers | Minority share (95% interval) | First-call probability |
|---|---|---|---|
| Build-warnings, reasoning | yes 164, no 36 | 18% (12.9% to 24.0%) | 0.9933 |
| Build-warnings, one word | yes 200 | 0% (0% to 1.8%) | 0.5626 |

With 10 to 15 requests running, the reasoning answer flips 36 times in 200 within one load condition, well past 20 in 200, so the outcome is B within the cells as well as pooled. The flip no longer depends on pooling across loads. The one-word answer never flipped: its probability moved between 0.53 and 0.59 but never crossed 0.5.

The timeline shows the minority answers leaving the majority's path at only five tokens: 8, 30, 49, 50 and 51. At each fork 10 to 15 background requests were producing output, the same range as for the majority answers at the same token, so the number of requests running does not predict a flip. The answers part in the middle of the reasoning, well before the verdict, whose probability of 0.99 on the first call gave no sign of it.

## Plan

### Context

The varied-load follow-up (ADR 0007) found one edge that flips: build-warnings with reasoning answers.

- Within its varied cell it answered yes 28 times and no twice, below ADR 0006's threshold of 3 in 30.
- Pooled across every load it answered yes 58 times and no 32 times in 90, which met the threshold, so the pooled outcome was B.
- Both no answers were sent while 10 or more background requests were running: 10 and 15. The varied load let the number running fall as low as 1, and in about a fifth of that cell's replays it was below 10.
- The record of each replay held only the number running when its request was sent. A reasoning answer takes 3 to 5 seconds, and the two no answers left the yes answers' path at token 22 or later, by which time the background requests had changed. That number cannot say what the server was doing when the answer forked.

ADRs 0006 and 0007 and their outcomes stand as recorded. This run is a separate decision with its own rules, fixed before any of its calls.

### Options considered

Which edges, and how many replays:

- All 8 pilot edges at 30 replays: shows whether other edges flip under high load, but 2 flips in 30 cannot be told apart from 4 in 30.
- Build-warnings alone at 200 replays per format: measures the one edge known to flip closely enough to compare with the threshold.

How to hold the load at 10 to 15:

- 10 workers that send without pause, and 5 that pause at random: the number running stays between about 10 and 15 and keeps moving.
- Draw a target between 10 and 15 before each replay and start or hold workers to reach it: a more even spread, but more new code, and the target is hard to hold exactly while requests finish at their own pace.

What to record about the load:

- The number running when the request is sent, as before.
- A timeline: the arrival time of each token of the answer, and each background request that overlapped the answer, with when it was sent, when its output started and when it finished.

### Decision

Run build-warnings in both answer formats, 200 replays each, under a fourth load level, `high`, and record a timeline of every answer. Everything not stated here is as in ADR 0007, and through it ADR 0006.

#### High load

- 15 background workers start at the beginning of a cell and run until its last replay has returned.
- 10 of them send each background request as soon as their previous one finishes. The other 5 wait a random idle gap of 0 to 3 seconds before each one.
- Background requests have ADR 0006's lengths: about 100 to 2,500 prompt tokens and 64 to 512 output tokens, streamed.
- The first replay waits until every worker's first background request has started producing output. Each replay is then sent after a random gap of 0.5 to 3 seconds from the previous replay's answer.
- With the server's limit of 16 requests per step, the replay and all 15 background requests fit in one batch, so no request waits in a queue.
- Between two requests of a steady worker, the new one is reading its prompt for a fraction of a second before its output starts, so the number producing output can dip just below 10 at the moment a replay is sent.
- Every random draw comes from a generator seeded by the cell, as in ADR 0007.

#### Timeline

- Under the high load, each replay's answer is streamed, and the arrival time of each of its tokens is recorded, in milliseconds after the request was sent.
- Each record lists every background request whose time on the server overlapped the answer: when it was sent, when its first output arrived and when it finished, in milliseconds relative to the replay's send, with its prompt and output token counts.
- All times are taken on the client's clock, so each includes the network delay through the SSH tunnel, a few milliseconds that are roughly the same for every request.

#### Streaming check

Streaming changes how the answer is delivered, not how it is computed. This is checked before the run: on the pilot server with no other request running, build-warnings is asked in each format once without streaming and once with it. The two answers must have identical tokens, and identical logprobs at every token. If they differ, the run goes ahead without streaming: the background timeline is still recorded, and token arrival times are not. The check's result is recorded in `configs/pilot_server.yaml`.

#### Edge, formats and size

- `pilot-moderate-build-warnings`, whose screening put it in the close class (one-word P(yes) 0.5625).
- Both answer formats, `one_word` and `reasoning`.
- 1 edge × 2 formats × 200 replays: 2 cells, 400 calls, on the temporary pilot server (`configs/pilot_server.yaml`).

#### First-call probability

As in ADR 0007: replay 0 of ADR 0006's sequential cell for the same format. It is 0.5625 for `one_word` and 0.9933 for `reasoning`.

#### Decision rules

ADR 0006's rules are applied, with the threshold as a share, as in ADR 0007: a meaningful flip is a minority share of at least 10%, which is 20 in 200.

- To the two high-load cells: flips within one load condition that a busy shared server presents. This is the primary result, because it answers this run's question.
- To pooled cells holding every replay of the edge and format under every load: sequential and mixed (ADR 0006), varied (ADR 0007) and high, 290 replays. This is reported for continuity with ADR 0007. With 200 of its 290 replays under high load, its share mostly reflects the high load.

Every cell's minority share is reported with its 95% Clopper-Pearson interval.

The rules give a definite reading here: the `reasoning` cell's first call is 0.9933, outside the predicted range of 0.3 to 0.7, so a meaningful flip in it is outcome B. A meaningful flip only in the `one_word` cell, whose first call is 0.5625, is outcome A.

#### Fork analysis

This part is descriptive, and no rule depends on it.

- A cell's majority verdict is its more common verdict. For each replay with the minority verdict, its fork is the token where it leaves the majority's path: the length of the longest shared token prefix with any majority-verdict replay of the same cell.
- At the arrival time of the fork token, the analysis counts the background requests producing output (first output arrived, not finished) and those reading their prompt (sent, first output not yet arrived), and the prompt tokens being read.
- For comparison, it counts the same at the same token position in every majority-verdict replay.
- The server state at the fork step is one of many: every earlier step's numbers also shaped the answer. The analysis shows what was running when the paths parted, not that it caused the parting.

#### Records

- Records go to `data/pilot_high/`, in the pilot record format, with the load value `high`.
- The record gains two optional fields. `background_timeline` is required under the high load, and `token_times_ms` is filled in when the answer was streamed. Both are empty under every other load. Every existing pilot record stays valid, so the format stays at version 1.
- Results go to `analysis/pilot_high/results.md`, written by `cgee.pilot_analysis`.
- Every run is logged in `data/run_log.jsonl` (ADR 0005).

### Consequences

- The pilot runner keeps ADR 0006's mixed and ADR 0007's varied procedures unchanged, so both earlier runs can still be reproduced. The varied load still sends its replays without streaming.
- Every pilot results file gains an environment section generated from its records, the manifests they name and the run log: the model and its revision, the machine, GPU and software, the server flag the pilot changes, the seed and temperature, and the code version of each run. A results file then states both what was found and what it was found on. Regenerating the two earlier results files adds that section and changes nothing else.
- The run takes about 30 minutes: about 20 for the reasoning cell and 10 for the one-word cell.
- If the `reasoning` cell's minority share is 10% or more, a flip on this edge is a property of a busy server, not only of moving between loads, and the evidence for the instability-gated fallback no longer rests on pooling.
