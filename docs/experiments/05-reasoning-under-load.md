# Experiment 5: Reasoning Under Load

- Task: T06.8 (#96)
- Plan: registered in commit `1ab25b3`, before any of its calls, and kept below as written
- Results: [`analysis/pilot_reasoning/results.md`](../../analysis/pilot_reasoning/results.md), generated from `data/pilot_reasoning/`
- Former number: ADR 0010

## Results

The plan covered all 8 pilot edges. The researcher stopped the run after the first two, review-approve and build-warnings. The stopped cell is logged as failed, with no records kept.

| Cell | Answers | Minority share (95% interval) | First-call probability |
|---|---|---|---|
| Build-warnings, high load | yes 168, no 32 | 16.0% (11.2% to 21.8%) | 0.9933 |
| Build-warnings, constant load | yes 157, no 43 | 21.5% (16.0% to 27.8%) | 0.9933 |
| Review-approve, high load | no 50 | 0% (0% to 7.1%) | 0.0003 |
| Review-approve, constant load | no 50 | 0% (0% to 7.1%) | 0.0003 |

Build-warnings flips under both loads, as in Experiments 3 and 4, so the outcome is B within the cells and pooled. Review-approve, the other close-call edge, said no in all 100 replays with a probability of no above 0.999, so it stopped at 50 replays per load.

### Lock-In Points

A minority answer is locked in at the first token after which every answer that starts the same way reaches the same verdict. At token 51, after "future compatibility risks", the yes answers had `" that"` ahead of `","` by a log-probability of 0.125. Every answer locked into no there had the two exactly level, and took `","`:

| Answer | Most likely token | Second | Log-probabilities |
|---|---|---|---|
| Went on to yes | `" that"` | `","` | −0.6529 and −0.7779 |
| Went on to no | `","` | `" that"` | −0.7168 and −0.7168 |

The same holds at every lock-in point in both cells. The gap between the two candidate tokens was always exactly 0, 0.125 or 0.25 in log-probability, never a value in between. That spacing fits scores rounded to a 16-bit number format (bfloat16), whose values at this size lie 0.125 apart. The scores sit on a rounding boundary, and the small numerical differences that batching introduces decide whether the two round to the same value or one step apart. That reading is not yet verified: which number format vLLM computes these scores in is still to be checked.

### How Ties Are Broken

Counted from the kept alternatives of the 400 build-warnings answers, outside the generated results file:

| Gap between the two most likely tokens | Share of the 33,800 answer tokens |
|---|---|
| Exactly tied | 4.6% (1,561) |
| One step of 0.125 | 4.8% (1,627) |
| Two or three steps | 7.2% (2,435) |
| Four steps or more | 83.4% (28,177) |

- A tie is not broken at random. At each tied position the same token won every time: `" and"` over `" but"` at token 8 in 381 of 381 ties, and `" status"` over `" requirement"` at token 22 in 319 of 319. Which rule picks the winner is not verified.
- What batching changes is the gap between the two tokens, by a step or two: the first ahead, the two tied, or the second ahead. A flip happens when the state reached leads to the other verdict. At token 51 the tie itself goes to `","`, which leads to no. At token 22 the tie goes to `" status"`, which leads to yes, and the flips come when `" requirement"` moves one step ahead.
- Most near-ties are between words that lead to the same verdict, such as `" warning"` and `" notice"`. The lock-in tables in the results file list eight positions across both cells where a choice changed the verdict: tokens 8, 22, 30, 47, 49, 50, 51 and 63.

### Verdict Probability

The verdict itself gives little warning. Every yes answer stated its verdict with a probability between 0.974 and 0.994. A no answer's verdict probability ranged from 0.71 to 0.98, so a less certain verdict came only with a no, but many no answers were as confident as the yes answers.

## Plan

### Context

Under the high load (ADR 0008) and the constant load (ADR 0009), build-warnings with reasoning answers gave no 36 and 51 times in 200. Each of those no answers was locked in by a one-word swap: after one token, every answer that started the same way ended no. For example, after "future compatibility risks", `" that"` led on to a yes and `","` to a no. Six different swaps did this, at tokens 8 to 59.

Two things are not known:

- Whether other edges flip under these loads. The other 7 pilot edges were asked in reasoning format only under the sequential, mixed and varied loads.
- How close each swap was. The runner asks the server for the 20 most likely tokens at every answer token, but the record kept them only at the verdict.

The researcher narrowed the study to the conditions they consider realistic: reasoning answers on a busy shared server, meaning the high and constant loads. One-word answers and a quiet server are out of this run.

ADRs 0006 to 0009 and their outcomes stand as recorded. This run is a separate decision with its own rules, fixed before any of its calls.

### Options considered

How many replays per cell:

- 200 per cell for all 16 cells: about 4.5 hours, most of it on edges that have never flipped.
- Two stages: 50 replays per cell, then 150 more only for a cell whose first 50 hold any minority answer. With 0 minority answers in 50, the 95% interval's upper end is 7.1%, below the 10% threshold, so a cell that stops at 50 cannot hold a meaningful flip at that confidence. A cell that flips 10% of the time shows a minority answer in its first 50 with probability 99.5%.

The gap between replays:

- 0.5 to 3 seconds, as before.
- 0 to 1 second. Under the high and constant loads, the background traffic changes continuously, so a short random gap still sends each replay at a random point in it. The long gap was needed under the varied load, where the server could go quiet.

How many alternatives to keep at each token:

- All 20: about 200 MB of records in git.
- The 5 most likely: a swap between two near-tied tokens involves the two most likely, so 5 covers it with room to spare, at about a quarter of the size.

### Decision

Run all 8 pilot edges, reasoning answers only, under the high and constant loads, in two stages, with the top 5 alternatives kept at every answer token. Everything not stated here is as in ADR 0009.

#### Cells

- Edges: the 8 pilot edges of ADR 0006, with the closeness classes from its screening.
- Format: `reasoning` only.
- Loads: `high` (ADR 0008) and `constant` (ADR 0009), unchanged.
- 8 edges × 2 loads: 16 cells, on the temporary pilot server (`configs/pilot_server.yaml`).

#### Two stages

- Stage 1: 50 replays in every cell, replay indices 0 to 49.
- Stage 2: when a cell's stage 1 holds at least one minority answer, 150 more replays, indices 50 to 199, run straight after it. Otherwise the cell stops at 50.
- Each stage is its own logged run, with its own records file. Stage 2 starts fresh background traffic, seeded by the edge, the format and its first replay index, so it does not repeat stage 1's background requests. Stage 1 keeps the seeds of ADRs 0007 to 0009.
- The analysis merges a cell's stages into one cell of 50 or 200 replays. Two records files of one cell are accepted only when their replay indices continue one another without overlap. Two runs of the same replays are still refused.

#### Replay gap

Each replay is sent after a random gap of 0 to 1 second from the previous replay's answer, drawn from the cell's seeded generator.

#### Token alternatives

- Every record keeps the 5 most likely tokens at each answer token, with their log-probabilities, in the order the server gave them.
- At temperature 0 the chosen token is the most likely one, so the chosen token and its nearest rival are the first two alternatives.
- The new field is optional. Every existing pilot record stays valid, so the format stays at version 1.

#### First-call probability

As in ADR 0007: replay 0 of ADR 0006's sequential reasoning cell for the same edge.

#### Decision rules

ADR 0006's rules, with a meaningful flip at a minority share of at least 10%: 5 in 50, or 20 in 200.

- Applied to the 16 cells. This is the primary result.
- Applied to pooled cells holding both loads' replays of one edge, since a pipeline on a busy server meets either. Only this run's cells are pooled. The earlier runs' cells are not.

Every cell's minority share is reported with its 95% Clopper-Pearson interval.

#### Descriptive analysis

No rule depends on these sections.

- Lock-in points. For each minority answer, the first token after which every answer in its cell that starts the same way gives the same verdict. The rows group the minority answers by that token. The other token is the one most often taken there by answers with the same start.
- Margin at each lock-in point. In each answer locked in there, the probability of the token it chose and of the other token, and the gap between them. The same is reported for the answers with the same start that took the other token. When the other token is not among an answer's 5 alternatives, that answer is counted as such rather than given a gap.
- Verdict probability by route: for each cell, the probability of the verdict given, smallest, median and largest, for yes answers and for no answers.
- The server state at each fork, as in ADR 0008.

#### Records

- Records go to `data/pilot_reasoning/`, in the pilot record format.
- Results go to `analysis/pilot_reasoning/results.md`, written by `cgee.pilot_analysis`, with the environment section of ADR 0008.
- Every run is logged in `data/run_log.jsonl` (ADR 0005).

### Consequences

- The runner gains options for the answer formats, the replay gap, the number of alternatives kept and the stage-2 size. Without them it behaves as before, so every earlier run can still be reproduced.
- The run takes about 1.25 hours if only build-warnings is topped up, and about 10 minutes more for each other cell that is.
- These cells differ from ADR 0008 and 0009's build-warnings cells in the replay gap as well as in the kept alternatives, so they are reported separately rather than pooled with them.
