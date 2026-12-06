# Experiment 6: Verdict First

- Task: T06.9 (#98)
- Plan: registered in commit `f63937e`, before any of its calls, and kept below as written
- Results: [`analysis/pilot_verdict_first/results.md`](../../analysis/pilot_verdict_first/results.md), generated from `data/pilot_verdict_first/`
- Former number: ADR 0011

## Results

| Cell | Answers | Minority share (95% interval) | First-call probability |
|---|---|---|---|
| Build-warnings, verdict first, constant load | no 50 | 0% (0% to 7.1%) | 0.3543 |

Asked for its verdict first, build-warnings said no every time, with P(yes) between 0.33 and 0.38: outcome C. The gap between yes and no at the verdict was 4 to 6 steps of 0.125 below a tie in every answer, 5 steps in 47 of the 50. Load moved it by a step either way, as it did the one-word answer, but never near a tie.

The paragraph did not vary either. All 50 answers, and the quiet-server first call, were the same text token for token: "no", then a paragraph that argues the large chunk and the two code warnings should be resolved before shipping. Read by hand, the paragraph supports the verdict it follows. A 3-replay trial before the run, into a scratch folder that is not part of the records, gave one answer with different wording and the same verdict.

### Verdict by Answer Format

| Format | Usual verdict | P(yes) |
|---|---|---|
| One word | yes | about 0.56 |
| Verdict first, then reasoning | no | about 0.35 |
| Reasoning, then verdict | yes, and no 1 time in 5 under load | about 0.98 for yes |

Each format is stable or unstable in its own way, and the formats do not agree with one another on this edge.

### Correction to the Plan's Context

The plan's context says every flip in Experiment 5 was locked in where the two most likely tokens were tied or one step of 0.125 apart. The records show gaps of up to two steps: in the constant-load cell, 4 of the 43 no answers were locked in at token 30 with `" chunk"` two steps ahead of `" large"`. The plan is kept as registered, and its decision rules do not depend on that statement.

## Plan

### Context

In reasoning answers that end with the verdict, build-warnings flipped under load: 32 and 43 times in 200 under the high and constant loads (ADR 0010). Every flip was locked in at a word in the middle of the reasoning where the two most likely tokens were exactly tied, or one step of 0.125 apart in log-probability. The reasoning then followed that word to the opposite verdict, which the model stated with a probability of 0.71 to 0.98.

One-word answers to the same edge never flipped in 490 replays. Their verdict is the first token, decided before any other text, and its probability of yes stayed between 0.53 and 0.59.

The researcher considers build-warnings, with reasoning answers under the constant or high load, the case that matters most for this study. This run asks whether putting the verdict first, before the reasoning, keeps it from flipping in that case.

ADRs 0006 to 0010 and their outcomes stand as recorded. This run is a separate decision with its own rules, fixed before any of its calls.

### Decision

Ask build-warnings in a new answer format, `verdict_first`, 50 times under the constant load, with the 5 most likely tokens kept at every answer token. Everything not stated here is as in ADR 0010.

#### Verdict-first format

- The question is the reasoning format's, with its last instruction replaced: the reply must start with exactly one word, yes or no, on its own line, followed by a short paragraph explaining the reasoning.
- The verdict is the first word of the reply, read as for a one-word answer. Its probability of yes is summed over every spelling of yes at the token that holds it.
- Answers are limited to 512 tokens, as reasoning answers are.

#### Cells

- Edge: `pilot-moderate-build-warnings`.
- Load: `constant` (ADR 0009), with a replay gap of 0 to 1 second (ADR 0010).
- 50 replays in one stage, with no top-up.

#### First-call probability

This format has not been asked before, so its first call is asked for this run: one replay on the pilot server with no other request running, recorded as a sequential cell of 1. Its probability of yes is the first-call probability.

#### Decision rules

ADR 0006's rules, with a meaningful flip at a minority share of at least 10%, which is 5 in 50. The cell's minority share is reported with its 95% Clopper-Pearson interval. With 0 minority answers in 50 its upper end is 7.1%.

#### Descriptive analysis

No rule depends on these.

- The sections of ADR 0010: lock-in points with the margin there, verdict probability by route, and the server state at each fork.
- The gap in log-probability between yes and no at the verdict token, in steps of 0.125, for every replay.
- Each distinct answer text is read by hand, and its paragraph classed as supporting the verdict it follows or arguing against it. This reading is reported as a judgment, not as a measured value.

#### Records

- Records go to `data/pilot_verdict_first/`, with the first call in `data/pilot_verdict_first/first_call/`.
- Results go to `analysis/pilot_verdict_first/results.md`, written by `cgee.pilot_analysis`.
- Every run is logged in `data/run_log.jsonl` (ADR 0005).
- The pilot record format gains the value `verdict_first`. Every existing record stays valid, so the format stays at version 1.

### Consequences

- The runner's default answer formats stay one-word and reasoning, so earlier commands, screening and the streaming check behave as before.
- The run takes about 5 minutes.
- If the verdict does not flip while the paragraphs vary, asking for the verdict first is a candidate way to keep this case stable, at the cost of reasoning written after the decision rather than before it.
