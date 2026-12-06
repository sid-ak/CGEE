# Milestone 1.5: Reproduction Pilot

## Goal

A small, pre-registered check, made before the corpus and the gate are built, of two things: whether the model's routing decisions change from one run to the next on this stack under realistic conditions, and whether the confidence of the first answer predicts which decisions change. The milestone is met when the outcome, A, B or C, is recorded against rules written before any data.

## Outline

- [What Was](#what-was)
- [Overview](#overview)
- [Components](#components)
    - [Pilot Plan](#pilot-plan)
    - [Pilot Edges](#pilot-edges)
    - [Temporary Server](#temporary-server)
    - [Pilot Runner](#pilot-runner)
    - [Pilot Analysis](#pilot-analysis)
    - [Results](#results)
- [Learnings](#learnings)
- [Try It Out](#try-it-out)
- [What's Next?](#whats-next)

## What Was

At the end of [Milestone 1](Milestone-1-Explanation.md) the project had:

- A pinned model server: Qwen3.5-9B on vLLM, one request at a time, at temperature 0.
- A replay runner that asks one edge question repeatedly and writes one decision record per answer, and a run log of every run.
- A smoke test whose 30 answers were identical to the last digit, and a batch-size probe in which the probability moved slightly under concurrent requests but the decision never changed.

That result put the study's premise in question. The gate exists to catch decisions that flip, and on the pinned server nothing flipped. The flips reported in the literature come from three conditions the pinned setup had removed:

- Variable server load, which changes how requests are batched together, and with it the floating-point results.
- Long outputs, where a small numerical difference early in the answer can lead to a different answer later.
- Close-call items, whose deciding probability is near 0.5. At temperature 0 a decision changes only when its probability crosses 0.5, so a wobble in confidence is not a flip.

Milestone 2, the frozen edge corpus, was next in the plan. Its selection criteria and its protocol depend on whether and where flips happen, so Milestone 1.5 was inserted before it.

## Overview

Milestone 1.5 puts the three conditions back, one at a time and together, and measures what happens.

- A pilot plan, committed before any pilot call, fixes the design, the measures and the rules that turn the data into an outcome.
- Eight provisional pilot edges cover clear, moderate and close-call confidence. They are chosen by the model's own probability, which is allowed only because they never enter the study corpus.
- A temporary server differs from the pinned one in one flag, so that up to 16 requests share a batch.
- A pilot runner asks each edge in up to three answer formats, a one-word answer, a short reasoning that ends in a verdict, and a verdict followed by its reasoning, under five levels of server load.
- A pilot analysis computes the flip measures, applies the rules, and writes a results file that names the environment it was produced on.

Six experiments were run, each with its own plan committed before it:

| Run | Experiment | Replays | Outcome within one load | Outcome across loads |
|---|---|---|---|---|
| Pilot: 8 edges, quiet and busy server | [1](../experiments/01-reproduction-pilot.md) | 960 | C | not in its plan |
| Follow-up: 8 edges, load varying from 1 to 15 requests | [2](../experiments/02-varied-load.md) | 480 | C | B |
| High load: 1 edge, 10 to 15 requests | [3](../experiments/03-high-load.md) | 400 | B | B |
| Constant load: 1 edge, 15 requests always on the server | [4](../experiments/04-constant-load.md) | 400 | B | B |
| Reasoning under load: 2 edges, high and constant load, every token's alternatives | [5](../experiments/05-reasoning-under-load.md) | 500 | B | B |
| Verdict first: build-warnings, constant load | [6](../experiments/06-verdict-first.md) | 51 | C | C |

The final reading is B: decisions do flip on this stack under realistic load, and the first answer's confidence does not predict which ones.

The runs also show a second kind of nondeterminism: asking the same question in a different format changes the verdict. The study counts both kinds, as described under [Two Kinds of Nondeterminism](#two-kinds-of-nondeterminism).

The parts of the architecture this milestone builds are outlined in red:

![Milestone 1.5 in the architecture: the start script, the pilot server manifest, the pilot runner, the pilot analysis, the pilot records and the pilot results](../assets/milestone-1.5.svg)

## Components

Milestone 1.5 builds on Milestone 1's server client, run log and start script, and adds:

| Component | Role |
|---|---|
| [Pilot Plan](#pilot-plan) | The design, measures and decision rules, fixed before any data |
| [Pilot Edges](#pilot-edges) | The questions asked, and how they were placed in confidence classes |
| [Temporary Server](#temporary-server) | The pinned server with one flag changed, and its manifest |
| [Pilot Runner](#pilot-runner) | Asks each edge under each load and answer format, and records every answer |
| [Pilot Analysis](#pilot-analysis) | The measures, the rules, pooled cells, forks and the environment section |
| [Results](#results) | What the six runs found |

### Pilot Plan

#### Pre-Registration (Experiment 1)

A pre-registered plan is written down before the data it governs exists, so the data cannot shape the rules it is judged by. The pilot's plan is committed before any pilot call. A change to it is a new experiment rather than an edit, so every change keeps its reason and its place in the history: Experiments 2 to 6 each add a run without changing what Experiment 1 decided. The plans were first registered as ADRs 0006 to 0011 and moved to [Experiments](../experiments/README.md), because they plan measurements rather than decide how the code is built.

#### Design (Experiment 1)

The pilot crosses two factors, each switching one of the removed conditions back on:

- Load: `sequential`, one request at a time as on the pinned server, and `mixed`, with 15 background requests running alongside.
- Answer format: `one_word`, the replay runner's yes-or-no question limited to one token, and `reasoning`, a few sentences of explanation ending in the fixed line `Final answer: yes` or `Final answer: no`, limited to 512 tokens.

Edges are chosen across three closeness classes, which switches the third condition on. Each combination of edge, load and format is a cell, asked 30 times.

#### Measures (`src/cgee/pilot_analysis.py`)

- Flip rate: the share of pairs of replays in a cell that took different routes, `1 - Σ n(n-1) / N(N-1)`, where `N` is the number of replays and `n` the number that took each route. Thirty identical answers give 0; an even split of 30 gives about 0.52.
- Minority count: how many replays took the less common route.
- First divergence: the first token position at which the answers in a cell are not all the same.
- First-call probability: the probability of yes on replay 0 of the sequential cell, the confidence a gate would have seen.

Each minority share is reported with a 95% Clopper-Pearson interval.

> A share measured on 30 replays is uncertain: 0 flips in 30 does not show the true rate is 0.
> A confidence interval gives the range of true rates the data is consistent with. The
> Clopper-Pearson interval is built directly from the binomial distribution, the distribution
> of the number of successes in a fixed number of independent trials, rather than from a normal
> approximation, so it stays valid for small counts and for shares near 0. For 0 flips in 30 its
> upper end is 0.116: the true flip rate could still be as high as 11.6%. The analysis computes
> the bounds by bisection, halving the search range until the binomial tail probability meets
> the target.
>
> Further reading: [binomial proportion confidence intervals](https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval#Clopper%E2%80%93Pearson_interval).

#### Decision Rules (`src/cgee/pilot_analysis.py`)

A meaningful flip is at least 3 minority answers in 30, a share of at least 10%. The rules are applied in order:

1. C: no close-call edge has a meaningful flip in any cell. The consistency case for the gate fails on this stack.
2. A: the predicts test holds. Every cell with a meaningful flip has a first-call probability between 0.3 and 0.7, so the first answer's confidence locates the unstable decisions and the gate goes ahead as proposed.
3. B: the predicts test fails. Decisions flip where the first answer was confident, so the study uses the instability-gated fallback, which gates on each edge's measured instability rather than on the first call's confidence.

#### Follow-Ups (Experiments 2 to 6)

Experiment 2 adds a third load, `varied`, and a second way to count: pooled cells, which hold every replay of one edge and format across every load. A pipeline cannot choose how busy its server is when a question arrives, so a yes on a quiet server and a no on a busy one is a flip from the pipeline's point of view, even when each load on its own is consistent. The threshold for a pooled cell is the same 10% share, scaled to its size.

Experiment 3 adds a fourth load, `high`, which holds 10 to 15 requests on the server throughout, runs the one edge that flipped 200 times per format, and records a timeline of every answer.

Experiment 4 adds a fifth load, `constant`, which keeps all 15 background requests on the server throughout, and runs the same edge the same way. It asks whether the flips need the number of running requests to move.

Experiment 5 narrows the study to the conditions the researcher considers realistic: reasoning answers under the high and constant loads. It keeps the 5 most likely tokens at every answer token, so the margin at the token where an answer flips can be read. Each cell runs 50 replays, and 150 more only when the first 50 hold a minority answer. The plan covered all 8 pilot edges; the researcher stopped the run after the first two, review-approve and build-warnings.

Experiment 6 asks build-warnings for its verdict first, then its reasoning, under the constant load, 50 times. It tests whether a verdict decided at the first token, as in a one-word answer, stays stable when a paragraph follows it.

### Pilot Edges

#### Candidates (`corpus/pilot/`)

The pilot edges are provisional and labelled as pilot. Most are seeded, written for the pilot in the style of real routing questions. One comes from the Attractor specification's review gate, its Approve and Fix choice, and is therefore kept out of the study corpus. The smoke-test edge takes part too.

An edge file adds two fields to Milestone 1's three: `intended_closeness`, the class it was written for, and `source`. The edge that later flipped is `pilot-moderate-build-warnings`:

```
Condition: The build is clean and ready to ship.

$ npm run build
vite v6.1.0 building for production...
✓ 412 modules transformed.
(!) Some chunks are larger than 500 kB after minification.
warning: src/cart/useCart.ts (88:7): 'legacyTotal' is assigned a value but never used
warning: src/api/client.ts (14:1): 'fetchWithRetry' is deprecated and will be removed in v3
dist/index.html                   0.46 kB
dist/assets/index-4f2a9c1b.js   742.18 kB
✓ built in 6.92s
```

The build succeeded with warnings, so whether it is "clean and ready to ship" is a judgment call.

#### Screening (`cgee.pilot screen`, `data/pilot/screening/`)

Each candidate is asked once in each format on a quiet server, and its one-word probability of yes sets its closeness class:

| Class | Probability of yes |
|---|---|
| close | 0.4 to 0.6 |
| moderate | 0.1 to 0.4, or 0.6 to 0.9 |
| clear | 0.05 or below, or 0.95 or above |

A value on a boundary takes the class nearer 0.5. Of the first nine candidates only the smoke-test edge landed in the moderate class, so four more were written and screened. The set run was every close and moderate edge, three and two, plus the three edges written as clear: eight edges. The build-warnings edge was written as moderate and screened as close, at 0.5626.

### Temporary Server

#### One Flag Changed (`configs/pilot_server.yaml`, `scripts/serve.sh`)

Batching needs a server that accepts more than one request per step. The temporary server is the pinned server with one flag changed:

```yaml
base_manifest: configs/serving_environment.yaml
extra_server_flags:
  --max-num-seqs: 16          # up to 16 requests per engine step, instead of 1
```

`serve.sh` now passes any extra arguments to vLLM after the pinned flags, so `bash ~/serve.sh --max-num-seqs 16` starts it. vLLM takes the last value of a flag given twice and logs a duplicate-key warning. That behaviour was read in vLLM's argument parser before relying on it, and checked in the live server's log, which listed `'max_num_seqs': 16`. Started without arguments, the script starts the pinned server exactly as before, so the pinned manifest still describes it.

#### Verification (`configs/pilot_server.yaml`)

The manifest's verification entries record each check against the running temporary server: the batch limit in the log, that the first streamed chunk marks a request whose answer has started, and that a streamed answer is identical to an unstreamed one. After each run the pinned server is restored and the probe is run, and it returns the same logprob as on the first day.

### Pilot Runner

#### Answer Formats (`src/cgee/pilot.py`)

```python
MAX_TOKENS = {AnswerFormat.ONE_WORD: 1, AnswerFormat.REASONING: 512, AnswerFormat.VERDICT_FIRST: 512}
```

The reasoning question asks for a short explanation and the fixed last line. The verdict-first question shares its start, then asks for yes or no as the reply's first word, followed by a short paragraph; its verdict is read from the first word, as a one-word answer's is. Thinking mode stays off in every format, so the explanation is the answer itself, not a hidden preamble.

#### Verdict and Probability of Yes (`src/cgee/pilot.py`)

`find_verdict` takes the first word after the last `Final answer:` in the text. Reading the word from the text, rather than taking a whole token, keeps the verdict when the tokenizer joins it to punctuation, as in `: yes` or `yes.`. The verdict token is the token holding the word's first letter.

`yes_probability` sums the probability of every alternative at that position whose letters alone spell yes: `yes`, ` Yes`, `: yes` and `yes.` all count, and `yesterday` does not. The runner asks for the top 20 alternatives, the server's maximum, so that every spelling is included.

> A tokenizer splits text into tokens by frequency, not by word boundaries, so the same word can
> arrive as different tokens depending on what surrounds it. ` yes` with a leading space is one
> token, `yes` without it another, and `: yes` can be a third. Taking one spelling's probability
> would undercount yes whenever the model spread its probability across spellings. Summing over
> every spelling gives the probability of the decision rather than of one string.

#### Loads (`src/cgee/pilot.py`)

| Load | Background requests | How replays are sent | Run |
|---|---|---|---|
| `sequential` | None | One after another | Pilot |
| `mixed` | 15, started afresh for each replay | Once every background request has started output, and the next replay waits until they all finish | Pilot |
| `varied` | 15 workers for the whole cell, each pausing 0 to 3 seconds at random before each request | After a random gap of 0.5 to 3 seconds | Follow-up |
| `high` | 15 workers for the whole cell: 10 never pause, 5 pause 0 to 3 seconds | After a random gap of 0.5 to 3 seconds, once every worker is running | High load |
| `constant` | 15 workers for the whole cell, none pausing | As under `high` | Constant load |

Each record states how many background requests were in flight when its request was sent: those whose first output had arrived and that had not finished.

#### Background Traffic (`BackgroundLoad`, `src/cgee/pilot.py`)

```python
class BackgroundLoad:
    def __init__(self, settings, send_filler, seed, idle_gaps): ...
    def start(self) -> None: ...
    def wait_until_running(self) -> None: ...
    def in_flight_at(self, moment: float) -> int: ...
    def stop(self) -> None: ...
```

One class implements every load that has background traffic. There is one worker thread per entry of `idle_gaps`, a (shortest, longest) pause in seconds; a worker whose range is (0, 0) never pauses. Each background request is a filler prompt of about 100 to 2,500 tokens asking for 64 to 512 output tokens, streamed. Each prompt starts with a random request number, so no two share a beginning and the server cannot reuse one prompt's cached work for another.

Every random draw comes from a seeded generator, one per worker. Under the varied and high loads the seed is the cell's: a CRC-32 checksum of the edge and format, combined with the worker's number. Python's own string hash changes between runs, so it is not used. Under the mixed load, whose traffic starts afresh for each replay, the seed is the replay's index. The sequence of pauses and lengths therefore repeats when a run is repeated. The batch composition at each step still depends on timing, which is the condition under test.

> A request's place in a batch cannot be read from outside the server. What the client can
> observe is a streamed response: the server sends each piece of the answer as it is generated,
> as a Server-Sent Events stream of `data:` lines, so the first piece marks the moment the
> request is running. The mixed load waits for that first piece from every background request
> before sending the replay, which guarantees the replay arrives while all 15 are on the server.
>
> Further reading: [Server-Sent Events](https://html.spec.whatwg.org/multipage/server-sent-events.html).

#### Timeline (`src/cgee/pilot.py`, `src/cgee/serving.py`)

Under the high and constant loads, each replay's own answer is streamed too, and the record gains:

- `token_times_ms`: the arrival time of each answer token, in milliseconds after the request was sent.
- `background_timeline`: every background request on the server at some point during the answer, with when it was sent, when its first output arrived, when it finished, and its prompt and output token counts.

`assemble_stream` rebuilds the streamed chunks into the response a request without streaming returns, so the rest of the runner is unchanged. Before the run, `check-streaming` asked the edge once each way on a quiet server: the two answers had the same tokens, the same logprobs and alternatives at every token, and the same text, finish reason and counts.

#### Records (`PilotRecord`, `src/cgee/schemas.py`)

The pilot record is its own format, alongside the decision record rather than a new version of it, because the pilot measures answer formats the study has not yet chosen. It stores the full answer text and tokens, the verdict, its position and probability, the load and the in-flight count, and the run metadata. Its rules between fields include:

- A verdict comes with its position and probability, or none of the three is set.
- A sequential replay has no background requests, and a mixed-load replay has at least one.
- Only a high-load or constant-load replay has a timeline, and it has one arrival time per answer token.
- A record that keeps token alternatives has one list of them per answer token.

Each cell is one run, logged through Milestone 1's `record_run`, and its records file is written only when all its replays succeed. `run` skips any cell that already has a records file, so after a failure the same command runs the failed cell again and continues, without running a completed cell twice.

### Pilot Analysis

#### Cells and Outcome (`src/cgee/pilot_analysis.py`)

`cgee.pilot_analysis` reads every records file in a folder, one cell each, and refuses a folder in which one cell has two records files: choosing between two runs after seeing them is the choice pre-registration rules out. It writes one table row per cell and the outcome with its reasons.

#### Pooled Cells (`pool_cells`, `only_analysed_edges`)

For a follow-up, `--baseline-dir` names the first pilot's folder, whose sequential cells give the first-call probabilities, and `--pool-dir` names further folders. Pooled cells merge every replay of one edge and format across the folders, keeping only the edges the run asked about. The threshold is compared as a share, `minority × 30 ≥ 3 × replays`, so 3 in 30, 9 in 90 and 20 in 200 are all 10%.

#### Server State at Each Fork (`fork_table`)

For a cell with timelines, the analysis finds where each minority answer left the majority's path: the first token at which it differs from the majority answer it shares the longest start with. At that token's arrival time it counts the background requests producing output and those still reading their prompt, and compares them with the majority answers at the same token. The section is descriptive; no rule depends on it.

#### Lock-In Points (`lock_in_table`)

For records that keep token alternatives, the analysis finds where each minority answer was locked in: the first token after which every answer in the cell that started the same way reached the same verdict. It names the rival token, the one most often taken there by answers with the same start, and reads from each answer's kept alternatives the gap in probability between the token it took and the rival. Stages of one cell, recorded as separate files whose replay indices continue one another, are merged first.

#### Environment Section (`environment_section`)

Every results file ends with the environment its numbers were produced on, generated rather than written by hand:

- The model and revision, the batch size, the seed and the temperature, from the records.
- The machine, GPU, software and the changed server flag, from the manifests the records name.
- Each run's code commit and whether it had uncommitted changes, from the run log.

It describes exactly the records the results use, not every file the analysis read.

### Results

Each experiment's page holds its results, above the plan it was judged by:

- [Experiment 1: Reproduction Pilot](../experiments/01-reproduction-pilot.md): outcome C, but one edge said yes on a quiet server and no on a busy one.
- [Experiment 2: Varied Load](../experiments/02-varied-load.md): C within the varied cells, B with every load pooled.
- [Experiment 3: High Load](../experiments/03-high-load.md): B. Build-warnings' reasoning answer flips within one load, and the answers part at a handful of tokens mid-reasoning.
- [Experiment 4: Constant Load](../experiments/04-constant-load.md): B. Holding 15 requests on the server did not stop the flips.
- [Experiment 5: Reasoning Under Load](../experiments/05-reasoning-under-load.md): B. Every flip is locked in where two tokens are tied or one step apart, and how those ties are broken.
- [Experiment 6: Verdict First](../experiments/06-verdict-first.md): C. Asked for its verdict first, build-warnings says no every time, and the three answer formats disagree.

#### Two Kinds of Nondeterminism

The study counts two kinds of nondeterminism, because both leave a pipeline's route undecided by the pipeline state alone:

| Kind | What changes | What stays the same | Evidence |
|---|---|---|---|
| Run-to-run | Nothing the pipeline controls: only the other requests sharing the server | The question, its format, the model and its settings, temperature 0 | Experiments [3](../experiments/03-high-load.md), [4](../experiments/04-constant-load.md) and [5](../experiments/05-reasoning-under-load.md) |
| Format | How the question asks for the answer: one word, verdict first, or reasoning then verdict | The condition, the pipeline state, the model and its settings | [Experiment 6](../experiments/06-verdict-first.md#verdict-by-answer-format), and learning 6 |

On a quiet server the one-word and reasoning formats each gave one answer in all 30 replays, and the verdict-first first call matched all 50 of its replays under load, so format nondeterminism does not come from the serving stack. It comes from the model: the answer is not fixed by the decision being asked about, only by the decision together with the wording around it. Two pipelines that ask about the same state in different formats route differently, as two runs of one pipeline do under load. A gate that steadies one format's answer does not make the decision itself stable.

## Learnings

Ten problems surfaced while building and running this milestone. Each one changed the code, the plan or the way runs are made.

1. Waiting for every background request to start was not proof that the replay arrived after them. The first mixed-load design released the replay once all workers had been started, which says nothing about whether their requests had reached the server. The replay now waits for each background request's first streamed output, and counts only the requests running at the moment it is sent.
2. Rerunning after a failure would have run completed cells again. `run` now skips any cell with a records file, so the same command resumes where a run stopped.
3. The verdict word was sometimes merged with punctuation into one token, `: yes` or `yes.`, and a whole-token match missed it. The verdict is now read as a word from the text, and the probability of yes is summed over every spelling.
4. Four new edge files were committed while the first run was going, so ten run-log entries are marked as run on modified code, though the program code never changed. Later work during a run was done in a separate working copy, so the run's checkout stayed untouched.
5. The mixed load was too regular to show run-to-run variation: every replay met almost the same server state, with at most 8 distinct probabilities per cell. Counting flips only within one load also scored a yes on a quiet server and a no on a busy one as zero. Experiment 2 added a load that varies and counted flips across loads.
6. The answer format changed the verdict itself, not only its stability. The review-approve edge said yes at 0.59 in one word and no, at almost 0, after reasoning. Build-warnings said yes at 0.56 in one word and yes at 0.99 after reasoning, and only the reasoning answer flipped under load.
7. A trial of the timeline showed that background requests still running when an answer ended had no finish time or token counts. Records under the high load are now built after the background traffic stops, when every request has reported its counts.
8. The first environment section counted every run in every folder the analysis read: 50 runs, 2 with uncommitted changes, for a results file built from 8 runs, none of them modified. It now describes only the records the results use.
9. The constant load was meant to hold 15 background requests running throughout an answer. As built, it holds 15 on the server, and the number producing output dips whenever a new request reads its prompt. Holding 15 producing for a whole answer needs background requests started together, with fixed output lengths, and replays sent only while none of them can finish.
10. The record kept the server's alternatives only at the verdict, so the first five runs could show where answers split but not how close the split was. The reasoning-under-load run keeps the 5 most likely tokens at every answer token, at about 26 KB per record.

## Try It Out

Run these from the repository root, with [uv](https://docs.astral.sh/uv/) installed. None of the first four needs the server.

1. Run the pilot's tests:

    ```bash
    uv run pytest tests/test_pilot.py tests/test_pilot_analysis.py
    ```

    All pass. They use stand-ins for the server, including background requests that report their first output on a timer.

2. Regenerate all six results files from the raw records and confirm they are unchanged:

    ```bash
    uv run python -m cgee.pilot_analysis
    uv run python -m cgee.pilot_analysis --data-dir data/pilot_varied --baseline-dir data/pilot --results analysis/pilot_varied/results.md
    uv run python -m cgee.pilot_analysis --data-dir data/pilot_high --baseline-dir data/pilot --pool-dir data/pilot_varied --results analysis/pilot_high/results.md
    uv run python -m cgee.pilot_analysis --data-dir data/pilot_constant --baseline-dir data/pilot --pool-dir data/pilot_varied --pool-dir data/pilot_high --results analysis/pilot_constant/results.md
    uv run python -m cgee.pilot_analysis --data-dir data/pilot_reasoning --first-call-dir data/pilot --title "Reasoning Under Load Results" --results analysis/pilot_reasoning/results.md
    uv run python -m cgee.pilot_analysis --data-dir data/pilot_verdict_first --first-call-dir data/pilot_verdict_first/first_call --title "Verdict-First Results" --results analysis/pilot_verdict_first/results.md
    git diff --exit-code analysis/
    ```

    Each command prints its results file. No diff: every reported number comes from the records.

3. List the outcomes:

    ```bash
    grep "^## " analysis/pilot/results.md analysis/pilot_varied/results.md analysis/pilot_high/results.md analysis/pilot_constant/results.md analysis/pilot_reasoning/results.md analysis/pilot_verdict_first/results.md | grep -i outcome
    ```

    C for the pilot, C within cells and B pooled for the follow-up, B both ways for the high-load, constant-load and reasoning-under-load runs, and C both ways for the verdict-first run.

4. Compare a yes and a no answer from the high-load run:

    ```bash
    uv run python -c "
    from pathlib import Path
    from cgee.pilot import read_records
    path = sorted(Path('data/pilot_high').glob('*reasoning*'))[0]
    for record in read_records(path)[:2]:
        print(record.replay_index, record.verdict, round(record.yes_probability, 4))
    "
    ```

    `0 True 0.9841` and `1 False 0.0203`: the same question, asked a few seconds apart under the same load, decided both ways. The fork table at the end of `analysis/pilot_high/results.md` shows where replay 1 left the yes path.

5. With the machine running and the temporary server started as the [usage guide](../usage.md#reproduction-pilot) describes, check that streaming leaves answers unchanged:

    ```bash
    uv run python -m cgee.pilot check-streaming corpus/pilot/moderate-build-warnings.json
    ```

    Two lines, one per format, each ending `identical`. The [high-load section](../usage.md#high-load-pilot) of the usage guide has the full run.

6. See the tie at token 51 in the reasoning-under-load records:

    ```bash
    uv run python -c "
    from pathlib import Path
    from cgee.pilot import read_records
    shown = set()
    for path in sorted(Path('data/pilot_reasoning').glob('*build-warnings-reasoning-high*')):
        for record in read_records(path):
            if record.answer_tokens[48:51] == [' future', ' compatibility', ' risks'] and record.verdict not in shown:
                shown.add(record.verdict)
                top = record.token_alternatives[51][:2]
                print(record.replay_index, record.verdict, [(a.token, round(a.logprob, 4)) for a in top])
    "
    ```

    `13 False [(',', -0.7168), (' that', -0.7168)]` and `14 True [(' that', -0.6529), (',', -0.7779)]`: one answer had the two tokens exactly level and went on to no, the next had `" that"` one step ahead and went on to yes.

## What's Next?

The outcome is B, so the evidence points to the instability-gated fallback: gating on each edge's measured instability rather than on the first answer's confidence. The researcher decides the direction before Milestone 2 starts. Milestone 2 builds the frozen edge corpus, and takes from this milestone:

- Its selection criteria: close calls alone do not locate flips, and a confident reasoning answer can flip under load. The flips come from exact or one-step ties between two tokens in the middle of the reasoning.
- Its serving setup: the flips appear with batching on a busy server, whether the number of requests on it moves or stays at 15, and not on the pinned server.
- Its answer format: reasoning that ends in a verdict flips where a one-word answer, or a verdict given before its reasoning, does not. The three formats also reach different verdicts on build-warnings.
- Its measurement of the noise floor: a flip rate, counted within and across loads, with intervals.
- Its code: the pilot runner's background traffic, timeline and per-token alternatives, and the analysis's pooled cells, lock-in points and environment section.
