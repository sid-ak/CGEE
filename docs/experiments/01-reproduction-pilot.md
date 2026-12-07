# Experiment 1: Reproduction Pilot

- Task: T06.1 (#84)
- Plan: registered in commit `14635f0` and amended in `645ed11`, both before any of its calls, and kept below as amended
- Results: [`analysis/pilot/results.md`](../../analysis/pilot/results.md), generated from `data/pilot/`
- Former number: ADR 0006

## Results

960 replays in 32 cells: 8 edges, two loads (`sequential` and `mixed`) and two answer formats (`one_word` and `reasoning`). No cell had a single minority answer, so the outcome is C.

One edge behaved differently between cells. Build-warnings with reasoning answers said yes 30 times on the quiet server, with probability 0.9933, and no 30 times under mixed load, at about 0.02. The two answers share their first 51 tokens. At the next token the model chose differently, and the reasoning followed that choice to the opposite verdict. Each load on its own was consistent, so this plan's within-cell measure scored it as zero. That observation led to [Experiment 2](02-varied-load.md).

## Plan

### Context

The study measures how often a routing decision changes when the same edge is evaluated again, and proposes a gate that spends extra model calls only where the first call's confidence says a change is likely. Both depend on decisions actually changing on the serving stack.

M1 found that they do not, under the settings it pinned. At batch size 1, temperature 0 and one-word answers, the model returned the same answer with the same probability on every replay (ADR 0002, T06 #13). A batch-size probe on a temporary server that batched up to 16 requests together moved the deciding probability of the smoke-test edge between 0.8454 and 0.8610, but the decision never changed.

This agrees with the literature the proposal cites. The judge-consistency studies that report flips measured setups with three conditions that M1 removed:

- Variable server load, which changes how requests are batched together, and with it the floating-point results.
- Long outputs, where a small numerical difference early in the answer can lead to a different answer later.
- Close-call items, whose deciding probability is near 0.5. The roughly 40% flip rate Ayyagari et al. report is for close calls.

The proposal equates confidence that wobbles inside a band with decisions that flip inside it. At temperature 0 the model always picks its most probable token, so a decision changes only when the probability of "yes" crosses about 0.5. An edge at 0.85 can wobble without ever flipping.

If flips cannot be produced under realistic conditions, the consistency case for the gate fails on a controlled stack. A small pilot tests this before the corpus is frozen and the gate is built. It also brings part of the premise check (EQ2) forward from M3.

### Options considered

Whether to run a pilot:

- Continue to M2 and M3 as planned: no delay, but the corpus, calibration and gate would be built on the assumption that edges flip, which M1 did not support.
- Use a temperature above 0 for every call: flips are certain, but they would measure sampling, not the serving-stack variation the proposal studies. This remains one of the options for the main study, decided after the pilot.
- Run a small pre-registered pilot that restores the three conditions and checks whether flips appear and whether the first call's confidence predicts them.

Where the pilot plan lives:

- A separate plan document, with dated changes in it.
- This record: the plan is a decision, and a change to it is a new record that supersedes this one, so every change keeps its date and reason.

How pilot records are stored:

- Decision-record schema version 2, adding the pilot's fields: the pilot and the main study would share a format, but version 2 would be designed before the pilot decides the main study's answer format, and possibly redesigned after it.
- A separate pilot record: the decision record stays at version 1, and version 2, if needed, is designed once, after the pilot.

### Decision

Run the reproduction pilot described below. Its design, measures and decision rules are fixed by this record, which is committed before any pilot call, including the screening calls that place edges in their bands. A change to the plan is a new record that supersedes this one.

#### Factors

| Factor | Levels |
| --- | --- |
| Server load | `sequential`: one request at a time. `mixed`: the replay's request runs while 15 background requests are kept in flight. |
| Answer format | `one_word`: the answer is one token, yes or no. `reasoning`: brief reasoning, then a final line `Final answer: yes` or `Final answer: no`. |
| Edge closeness | `clear`, `moderate` and `close`, set by screening (below). |

Server: both loads run on one temporary server with the pinned settings plus `--max-num-seqs 16`, so up to 16 requests share an engine step. The batch-size probe showed that sequential requests on that server return the same probabilities, to the last digit, as the pinned batch-size-1 server. The temporary server is recorded in `configs/pilot_server.yaml`, and the pinned server is restored after the pilot.

Mixed load:

- Each background request is a filler prompt of random length, between about 100 and 2,500 tokens, asking for a random number of output tokens, between 64 and 512. The lengths come from a seeded random generator.
- 15 workers each send one background request after another, with streaming on, until the replay's answer returns.
- The replay's request is sent only once every worker's first background request has streamed its first output, so all 15 are running on the server when the replay's request arrives. The lower limit of 64 output tokens keeps them running after their first output.
- Each record states how many background requests were in flight when the replay's request was sent: their first output had arrived and they had not finished.
- The exact batch composition at each step depends on timing and is not controlled, which is the condition under test.

Answer formats:

- Both formats use temperature 0, the pinned seed, and the model's thinking mode turned off.
- `one_word` uses the replay runner's existing question, with a limit of 1 output token.
- `reasoning` asks for a short explanation followed by the fixed final line, with a limit of 512 output tokens. The verdict is the first word after the last `Final answer:` in the output, read from the text, so a word that shares a token with punctuation, as in `: yes` or `yes.`, still counts. The verdict token is the token that holds the word's first letter. A replay whose word is neither yes nor no, or that has no `Final answer:`, for example one cut off at the limit, has no verdict.
- The full answer text and its tokens are stored for every replay.

Deciding probability: P(yes) is the probability the model gives to "yes" at the verdict position, summed over the top 20 alternatives whose letters alone spell "yes", ignoring case, spaces and punctuation. For `one_word` the verdict is the answer's first word.

#### Edges

- 6–8 provisional pilot edges, stored in `corpus/pilot/` and labelled as pilot. They never enter the M2 corpus. Choosing them by their probability is allowed only for that reason.
- Sources: mostly seeded edges written for the pilot, plus the smoke-test edge and one or two real routing questions from public Attractor-style specifications. A real question used here is left out of the corpus.
- Screening: each candidate is called once, `sequential`, in each format. Its closeness is set by the `one_word` P(yes):
  - `close`: 0.4 to 0.6.
  - `moderate`: 0.1 to 0.4, or 0.6 to 0.9.
  - `clear`: at most 0.05, or at least 0.95.
  - A value on a boundary takes the class nearer to 0.5, so 0.6 is `close` and 0.9 is `moderate`.
  - Any other value leaves the candidate unclassified, and it is dropped or replaced.
- The pilot runs at least two edges in each class.

#### Size

Each edge × 2 loads × 2 formats × 30 replays: 120 calls per edge, 720–960 calls in all. A cell is one edge under one load and one format. Each cell is one run in the run log.

#### Measures

For each cell of N = 30 replays, with nⱼ replays giving outcome j, where the outcomes are yes, no and no verdict:

1. Flip rate, the proposal's formula: 1 − Σⱼ nⱼ(nⱼ − 1) / [N(N − 1)].
2. Minority answers: N minus the count of the most common outcome, with its Clopper-Pearson 95% interval as a share of N.
3. The distribution of P(yes): minimum, median, maximum and the number of distinct values.
4. For `reasoning` cells, the first divergence position: the first token index at which the 30 token sequences are not all identical, or none when every replay is identical.

The first-call probability of a cell is P(yes) in replay 0 of the `sequential` cell with the same edge and format. Both load cells of an edge and format share it.

#### Decision rules

A meaningful flip is a cell with at least 3 minority answers out of 30. Sequential cells are expected to have none, because M1 found sequential replays identical.

The test that the first call's probability predicts the flips holds when both of these are true:

- Every cell with a meaningful flip has a first-call P(yes) between 0.3 and 0.7.
- No cell whose first-call P(yes) is at least 0.9 or at most 0.1 has a meaningful flip.

The second condition follows from the first. It is stated separately because it is the property the gate relies on: confident first calls are accepted without resampling.

The outcome is the first rule that applies:

- C. No `close` edge has a meaningful flip in any cell. The consistency case for the gate fails on this stack, and the author chooses between adding a hosted-API arm and reporting the measurement study.
- A. The predicts test holds. The gate goes ahead as proposed, and the conditions that produced the flips become the study's serving setup.
- B. The predicts test fails. The study uses the instability-gated fallback, which gates on each edge's measured instability rather than on the first call's confidence.

The analysis applies these rules by script, from the raw records, and reports every cell, whichever rule applies.

#### Records

- Pilot replays are written as pilot records, defined by `PilotRecord` in `src/cgee/schemas.py` and exported as `schemas/pilot_record.schema.json`. The decision record stays at version 1.
- Records go to `data/pilot/`, screening records to `data/pilot/screening/`. Every run, screening included, is logged in `data/run_log.jsonl` (ADR 0005).
- A failed cell is run again in full. The failed attempt stays in the run log, no records file is edited, and a cell that already has a records file is never run again.

#### What the outcome informs

The pilot does not decide the following. They stay with the author, and the outcome is evidence for each:

- The main study's source of run-to-run variation: batching only, a temperature above 0 for the resampled calls, or both.
- The main study's answer format.
- Whether the noise floor is measured as a flip rate, as the proposal states, or as a probability spread, since clear control edges may never flip.
- The corpus selection criteria, written before the corpus is frozen.

### Consequences

- M2's protocol (T09) and corpus harvest (T07) wait for the outcome, so neither is written twice.
- The pilot adds about 1,000 calls to the roughly 2,600 the proposal plans. Reasoning answers take longer than one-word answers, so a full pilot takes a few hours of GPU time.
- `scripts/serve.sh` passes any extra arguments to vLLM after the pinned flags, so the temporary server is started with the same script. When a flag is given twice, vLLM uses the last value and logs a duplicate-key warning. Started without extra arguments, the script starts the pinned server exactly as before, so the pinned environment manifest still describes it.
- Rule C does not end the project: the measurement study stands as a result, and a hosted-API arm remains open.
- The decision rules are deliberately coarse. With 6–8 edges they show whether the effect exists and where it falls, not its size. Effect sizes come from the main study.
