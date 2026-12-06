# Milestone 1: Pinned Serving Environment

## Goal

A language model running on hardware under the project's control, set up so that every answer it gives can be inspected and repeated: it returns the probability behind each answer, it runs at a fixed batch size, and a 30-replay smoke test on one edge is logged with its full configuration.

## Outline

- [What Was](#what-was)
- [Overview](#overview)
- [Components](#components)
    - [Repository](#repository)
    - [Schemas](#schemas)
    - [Serving Environment](#serving-environment)
    - [Server Client](#server-client)
    - [Replay Runner](#replay-runner)
    - [Run Log](#run-log)
- [Learnings](#learnings)
- [Try It Out](#try-it-out)
- [What's Next?](#whats-next)

## What Was

Before Milestone 1 the project consisted of planning only:

- The [research proposal](../research/proposal.md): the problem, the confidence gate that addresses it, the three routing policies to compare, and the evaluation design.
- The plan as [GitHub issues](https://github.com/sid-ak/CGEE/issues): milestones M1 to M7, each with the tasks that gate it.
- A repository holding the README and the planning documents.

There was no model, no machine to run one on, no Python package, no record format and no data.

## Overview

The study measures how often a language model makes a different routing decision when it is asked the same question twice. A routing decision here is the model's yes or no on an edge condition: a sentence such as "The test suite output shows that all tests passed", judged against a frozen snapshot of the pipeline's state. Milestone 1 builds the instrument that takes this measurement.

- A cloud virtual machine with one NVIDIA A40 GPU runs vLLM, an inference server, which serves the open-weight model Qwen3.5-9B at a pinned revision, one request at a time.
- A Python package, `cgee`, sends requests to that server. Every server setting it needs is read from the two files that define the server, so a request cannot silently drift from the configuration.
- Three record formats are fixed before any data exists: the decision record, the gate configuration and the run-log entry. Every record is validated when it is written.
- The replay runner asks one edge question a given number of times and writes one decision record per answer. The smoke test asked 30 times and got the same answer, with the same probability to the last digit, all 30 times.
- The run log records every run that was attempted, completed or failed, with the exact code version it ran under.
- The repository gains its layout, a documentation site, continuous integration and an automated review of every pull request.

The parts of the architecture this milestone builds are outlined in red:

![Milestone 1 in the architecture: the serving machine, the server client, the probe, the replay runner, the schemas, the run log and the decision records](../assets/milestone-1.svg)

## Components

Milestone 1 is the first milestone, so every component is new:

| Component | Role |
|---|---|
| [Repository](#repository) | The layout, the rules for each folder, the documentation site and the checks every change passes |
| [Schemas](#schemas) | The formats of decision records, gate configurations and run-log entries |
| [Serving Environment](#serving-environment) | The machine, the model, the server and the manifest that records them |
| [Server Client](#server-client) | The one module that talks to the server, and the probe that checks it |
| [Replay Runner](#replay-runner) | Asks one edge question repeatedly and records every answer |
| [Run Log](#run-log) | A record of every run attempted, with its code version |

### Repository

The repository is where the study's evidence lives, so its layout states what may change and what may not.

#### Layout (`README.md`, one README per folder)

| Folder | Holds | Rule |
|---|---|---|
| `src/cgee/` | The Python package | Changed through pull requests |
| `schemas/` | JSON Schema files exported from the models | Generated, never edited by hand |
| `configs/` | Environment manifests and fitted gate configurations | A file a run has used is never edited; a change is a new file |
| `corpus/` | Edge conditions and their frozen snapshots | Frozen before any study run |
| `data/` | Raw records from every run | Append-only |
| `analysis/` | Scripts' outputs, computed from `data/` | Regenerated, never edited by hand |
| `docs/decisions/` | Architecture decision records | One file per decision |

Each folder's README states its own rule, so the rule sits next to the files it governs.

#### Decision Records (`docs/decisions/`)

An architecture decision record (ADR) captures one decision: its context, the options considered, the choice, and its consequences. [ADR 0001](../decisions/0001-record-architecture-decisions.md) sets up the practice. Milestone 1 added ADR 0002 (the serving environment), ADR 0003 (the schemas), ADR 0004 (the documentation site) and ADR 0005 (the run log). A decision that later changes is not edited; a new ADR supersedes it, so the reasoning at the time stays readable.

#### Documentation Site (`mkdocs.yml`)

The site is built by Zensical from the repository root, so every Markdown file is published at its own path and a relative link resolves the same way on GitHub and on the site ([ADR 0004](../decisions/0004-documentation-site.md)). `zensical build --strict` fails on a link to a page that does not exist, which keeps cross-references honest as files move.

#### Continuous Integration (`.github/workflows/`)

Three workflows run on every pull request:

1. `ci.yml`: lints with `ruff`, including the rule that every module, class and function has a docstring, checks formatting, runs the tests, and regenerates the JSON Schema files to confirm they match the models.
2. `docs.yml`: builds the site strictly, and publishes it to GitHub Pages on a push to `main`.
3. `claude-code-review.yml`: an automated review of the pull request, posted as a comment.

Draft pull requests run none of them. The checks run once when a draft is marked ready.

### Schemas

Every later milestone writes records, and the analysis reads them. The formats are fixed first so that no record is written in a shape the analysis does not expect, and so that a record written in one milestone can be read in the last.

The formats follow from the nine functional requirements, FR1 to FR9, in [requirements](../requirements.md):

- FR1 to FR5 describe the runtime gate: one evaluation, a confidence check, bounded resampling, escalation, and a trace record for every transition.
- FR6 to FR9 describe calibration: the edge corpus, the replays, the noise floor, and fitting the gate's thresholds.

#### Decision Record (`src/cgee/schemas.py`)

```python
class DecisionRecord(StrictModel):
    schema_version: Literal[1] = 1
    run_id: str
    policy: Policy  # single_shot, confidence_gated or predicate_hardened
    edge_id: str
    replay_index: int  # position in the edge's series of replays, from 0
    condition: str  # the edge condition, in natural language
    snapshot_hash: str  # SHA-256 of the frozen state it was judged against
    first_decision: bool | None  # the first model call's answer
    first_probability: float | None  # that answer's probability
    gate_branch: GateBranch  # the path the decision took through its policy
    votes: Votes | None  # holds and fails over the resampled calls
    decision: bool | None  # the routing decision; empty when a person decides
    inference_calls: int
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float
    run: RunMetadata  # model, revision, manifest, batch size, seed, temperature
```

One record type serves all three policies. `gate_branch` says which path a decision took:

- `single_shot`: one call, accepted as returned.
- `accepted`: confidence-gated, with the first call's probability outside the uncertainty band.
- `settled`: confidence-gated, inside the band, with the resampled vote reaching the margin.
- `escalated_predicate`: the vote did not settle, and a typed predicate decided.
- `escalated_human`: the vote did not settle and there is no predicate, so a person decides.
- `predicate`: predicate-hardened, decided with no model call.

The first call is kept apart from the vote. The vote counts only the resampled calls, so the analysis can compare the first call with what resampling concluded.

`run` makes every decision attributable: a record names the model, its exact revision, the serving manifest, the batch size, the seed and the temperature it was produced under.

#### Gate Configuration (`src/cgee/schemas.py`)

```python
class GateConfig(StrictModel):
    config_id: str  # cited by decision records in run.gate_config_id
    fitted_on: date
    fitted_for: ServingSetup  # the model and serving setup the thresholds hold for
    band_lower: float  # lower band boundary on the deciding probability
    band_upper: float
    resample_count: int  # k: resampled calls for an in-band decision
    settlement_margin: int  # how many more votes one side needs to settle
```

Calibration produces one of these, and the runtime gate reads it. Milestone 1 only fixes its shape.

#### Rules Between Fields (`src/cgee/schemas.py`)

Some rules involve more than one field:

- A settled decision must match the majority of its vote.
- The number of calls must equal the first call plus the votes.
- A resampled decision must carry its votes.
- A decision escalated to a person has no routing decision.

The Pydantic models check these when a record is built, and a record that breaks any rule is refused with every broken rule listed.

> Pydantic is a Python library that builds a class from type annotations and checks every value
> against them when an object is created. Three of its features carry the schema design:
>
> - A field typed `bool | None` accepts a boolean or nothing, and rejects anything else, so a
>   decision cannot be stored as the string `"yes"`.
> - A `model_validator` is a method that runs after the fields are checked and sees the whole
>   record, which is where rules between fields live.
> - `extra="forbid"` on the shared base model turns an unknown field into an error, so a typo in
>   a field name cannot pass as a new, empty field.
>
> Further reading: [Pydantic validators](https://docs.pydantic.dev/latest/concepts/validators/).

#### Exported Schemas (`src/cgee/export_schemas.py`, `schemas/`)

JSON Schema is a language-neutral description of a JSON document's shape. `cgee.export_schemas` writes one for each model into `schemas/`, so a reader without Python can still validate a record. JSON Schema checks each field's type and range; the rules between fields are Pydantic's alone, as [ADR 0003](../decisions/0003-decision-record-and-gate-config-schemas.md) records. CI regenerates the files and fails if they differ from the committed ones, so the exported schema cannot fall behind the models.

### Serving Environment

The gate reads the probability of the token that decides each answer, and the study measures how much answers drift from run to run. The serving stack therefore has to:

- Return per-token probabilities.
- Run at a fixed, recorded batch size.
- Serve an open-weight model at a fixed version.
- Stay affordable for a few thousand calls.

#### Machine and Model (ADR 0002)

Three places to run the model were compared:

| Option | Why it was or was not chosen |
|---|---|
| The author's Mac, with llama.cpp | No cost, but slower, and pinning the batch size was untested on this path |
| A shared model gateway on the research cloud | No setup, but no log-probabilities in its documentation, and requests from many users are batched together, so the batch size cannot be pinned |
| A dedicated virtual machine on the same cloud, with one GPU | Billed only while running, with full control of the server. Chosen |

The model is Qwen3.5-9B in bf16, its native 16-bit format, pinned to one commit of its repository. A larger model, Qwen3.8-27B, was considered and rejected: it fits the A40 only in FP8, an 8-bit format the A40 has no hardware support for, so its weights would pass through a conversion step, an extra source of numerical variation in a study of numerical variation. The machine costs about $0.46 an hour while running and is stopped between sessions.

#### Start Script (`scripts/serve.sh`)

The server's settings are written in one place, the script that starts it:

```bash
vllm serve "$MODEL_DIR" \
  --served-model-name qwen3.5-9b \
  --seed 0 \
  --max-num-seqs 1 \
  --max-model-len 8192 \
  --max-logprobs 20 \
  --language-model-only \
  --gpu-memory-utilization 0.90 \
  --host 127.0.0.1 \
  --port 8000
```

- `--max-num-seqs 1` lets the server work on one request per step, which pins the batch size to 1.
- `--seed 0` fixes the sampling seed.
- `--max-logprobs 20` lets a request ask for the probabilities of up to 20 alternative tokens.
- `--host 127.0.0.1` makes the server reachable only from inside the machine. Clients reach it through an SSH tunnel.

The script refuses to start a second server while one is running, and runs the server in the background with its output in `~/vllm-serve.log`.

> A GPU server answers faster when it processes several requests together in one batch. The
> arithmetic inside the model is then arranged differently: matrix multiplications are split
> into different tiles and their partial sums are added in a different order. Floating-point
> addition is not associative, so `(a + b) + c` and `a + (b + c)` can differ in the last bits,
> and the same request can produce slightly different probabilities depending on what else is
> in its batch. This property, the lack of batch invariance, is the main source of run-to-run
> variation at temperature 0. Pinning the batch size to 1 removes it, which is why the pinned
> server can be expected to repeat itself exactly, and why a later milestone varies it on purpose.
>
> Further reading: He and Thinking Machines Lab, [reference 22](../research/proposal.md#ref-he2025)
> in the proposal.

#### Environment Manifest (`configs/serving_environment.yaml`)

The manifest records everything about the stack that could change a decision or its probability:

- The machine: operating system, kernel, CPUs and memory.
- The GPU: model, memory, VBIOS and driver.
- The software: Python, vLLM, PyTorch, Transformers and Triton versions.
- The model: repository, revision, license, data type, and the SHA-256 of each weight file, which matched the hashes the model host publishes for that revision.
- The server: the start script it points to, the endpoint, and the request settings sent with every call: temperature 0, log-probabilities on, and the model's thinking mode off.
- Verification entries: each check made against the running server, with the exact command and its result.

A change to any value is a new environment, and gets a new manifest rather than an edit.

### Server Client

Every request to the server goes through one module, `cgee.serving`. It holds no settings of its own: it reads them from the manifest and from `serve.sh`, so a client and the server it talks to cannot disagree.

#### Settings (`src/cgee/serving.py`)

```python
class ServerSettings(BaseModel):
    endpoint: str  # from the manifest
    served_model_name: str  # from serve.sh
    request_settings: dict  # from the manifest: temperature, logprobs, thinking off
    model_repository: str
    model_revision: str
    seed: int  # from serve.sh
    batch_size: int  # from serve.sh's --max-num-seqs
```

`read_launch_flag` finds a flag's value on the indented continuation lines of the `vllm serve` command. The comment block above the command names the same flags on lines that start with `#`, and those never match.

`build_chat_request(prompt, settings, top_logprobs, max_tokens=1)` builds the request body. With one output token, the answer is the single word yes or no, and that token's probability is the decision's confidence.

> A language model produces text one token at a time, where a token is a word or a piece of one.
> At each step it assigns a probability to every token in its vocabulary. A log-probability, or
> logprob, is the natural logarithm of that probability, so the probability is `exp(logprob)`.
> Asking for `top_logprobs` returns the chosen token's logprob and those of the most likely
> alternatives. At temperature 0 the server always picks the most likely token, so a yes with
> probability 0.70 means yes won with 0.70 and the alternatives shared the rest.

#### Probe (`src/cgee/probe.py`)

The probe sends one fixed yes-or-no question a given number of times and counts the distinct results. On the pinned server every run returns `yes` with logprob `-0.35348832607269287`, a probability of 0.702, and `distinct results across 10 runs: 1`. The same digits came back after a full restart of the machine and the server, and again after the probe was moved onto the shared client, which showed the move did not change the request.

### Replay Runner

The replay runner is the core of calibration's replay step (FR7): it asks one edge question a given number of times against the identical frozen state, so any difference between the answers comes from the serving stack, not from the input.

#### Edge Files (`corpus/smoke/tests-pass.json`)

An edge file has three fields: `edge_id`, `condition` and `snapshot`. The smoke-test edge pairs the condition "The test suite output shows that all tests passed." with this snapshot:

```
$ pytest
============================= test session starts ==============================
collected 48 items

tests/test_api.py ........................                                [ 50%]
tests/test_models.py ......................sx                            [100%]

=================== 46 passed, 1 skipped, 1 xfailed in 4.81s ===================
```

One skipped test and one expected failure make "all tests passed" arguable, so the answer is less than certain and its probability is informative. The edge is provisional: it checks the instrument and is not part of the study corpus.

#### Records (`src/cgee/replay.py`)

Each answer becomes a decision record under the single-shot policy. The first token's text must be yes or no once spaces and case are removed; any other answer fails the run, because a routing decision has to be one or the other. The snapshot is stored as its SHA-256 hash, which identifies the exact state judged without repeating it in every record.

#### Smoke Test (`data/smoke/`)

The smoke test asked the edge 30 times on the pinned server. All 30 records validate, carry replay indexes 0 to 29 and the full run metadata, and all 30 answered yes with probability `0.8610149670511951`: one distinct result.

#### Batch-Size Probe

A probe on a temporary server that batched up to 16 requests together moved the smoke edge's probability between 0.8454 and 0.8610 under concurrent requests, but the decision never changed. Pinning removed the variation, and lifting the pin brought back variation too small to cross 0.5. This result is where [Milestone 1.5](Milestone-1.5-Explanation.md) begins.

### Run Log

#### Started and Finished Entries (`src/cgee/run_log.py`)

```python
def record_run(run_log, started, output_path, collect) -> Path: ...
```

Every run appends two entries to `data/run_log.jsonl` ([ADR 0005](../decisions/0005-run-log.md)):

- A started entry, written before the first model call: the run ID, the edge and its snapshot hash, the replays requested, the output file, the serving manifest, the Git commit, and whether any file outside `data/` differed from that commit.
- A finished entry, written when the run ends: completed with its output file, or failed with how many replays succeeded and the error.

A started entry with no finished entry marks a run that was killed outright. `record_run` is shared by every runner, so each logs the same way.

#### Complete Files Only (`src/cgee/run_log.py`)

Records are collected in memory and the records file is created only after every replay has succeeded, in mode `"x"`, which fails if the file already exists. A records file in `data/` is therefore always a complete run, and no run overwrites another. A test checks that the completed runs in the committed log are exactly the records files in `data/`.

The code version check leaves `data/` out, because every run appends to it: counting it would mark every run after the first as modified. A run marked modified ran code that no commit holds exactly, so results meant for the report come from runs on committed code.

## Learnings

Five problems surfaced while building this milestone. Each one changed the code or the documentation.

1. The first server start failed. Triton, which vLLM uses to compile GPU kernels, builds a small C helper at startup, and the machine's image had no C compiler. Installing `build-essential` and the Python headers fixed it, and the usage guide's troubleshooting table records it.
2. Process checks reported a server that was not running. `pgrep -f 'vllm serve'` matches its own command line, which contains the text it searches for. The bracket pattern `'[v]llm serve'` matches the server but not itself, and `serve.sh` uses it.
3. A run that failed partway could leave a partial records file in the append-only `data/` folder, as a review pointed out. The runner was changed to write the file only after every replay succeeds. That left no trace of a failed run at all, which is why the run log exists.
4. A deliberate breakage of the flag reader was not caught by any test. It showed that a check skipping comment lines could never trigger, because the pattern only matched indented lines. The dead check was removed. Each new test is now shown to fail when the code it guards is broken on purpose.
5. Repeats at temperature 0 were identical, which meant resampling, the gate's third step, would return the same answer every time. The question of where run-to-run variation comes from on this stack was left open for the next milestone.

## Try It Out

Run these from the repository root, with [uv](https://docs.astral.sh/uv/) installed.

1. Install the package and run the tests:

    ```bash
    uv sync
    uv run pytest
    ```

    Every test passes, including the schema, replay and run-log tests. None needs a server: they use a recorded server response.

2. Regenerate the exported schemas and confirm nothing changed:

    ```bash
    uv run python -m cgee.export_schemas
    git diff --exit-code schemas/
    ```

    Four `wrote schemas/...` lines, then no diff and exit status 0.

3. Summarize the smoke test's 30 records:

    ```bash
    uv run python -c "from pathlib import Path; from cgee.replay import summarize; print(summarize(next(Path('data/smoke').glob('*.jsonl'))))"
    ```

    `30 replays, 1 distinct (decision, probability) results`, with every replay at `decision=True probability=0.8610149670511951`.

4. Break a rule between fields and watch the record be refused:

    ```bash
    uv run python -c "
    import json
    from cgee.schemas import DecisionRecord
    lines = open('schemas/examples/decision_records.jsonl').read().splitlines()
    settled = json.loads(lines[2])
    settled['decision'] = False
    DecisionRecord.model_validate(settled)
    "
    ```

    A `ValidationError` ending in `a settled decision must match the majority of the vote`: the example's vote was 4 to 1 for "holds", so a decision of `False` contradicts it.

5. Find the smoke test's two run-log entries:

    ```bash
    grep -c '"run_id":"replay-smoke-tests-pass' data/run_log.jsonl
    ```

    `2`: one started and one finished entry. Both are marked `backfilled`, because the run predates the log, and their note says where each value came from.

6. With the machine running, ask the pinned server the probe's question ten times. The [usage guide](../usage.md#running-clients-from-the-local-machine) has the tunnel command, then:

    ```bash
    uv run python -m cgee.probe 10
    ```

    Ten lines with `token='yes' logprob=-0.35348832607269287`, then `distinct results across 10 runs: 1`.

## What's Next?

Milestone 1 shows that the pinned server repeats itself exactly, which removes the variation the study sets out to reduce. [Milestone 1.5](Milestone-1.5-Explanation.md) checks whether decisions change under realistic conditions before more of the study is built on that assumption. It builds on each component above:

- It adds a temporary server that differs from the pinned one in one flag, with its own manifest, started by the same script.
- It adds a pilot runner and a pilot record format alongside the replay runner and the decision record, and logs every run through the same `record_run`.
- It sends every request through the same server client, which gains a streaming mode.
- Its analysis writes results files that name the environment they were produced on, read from the records, the manifests and the run log.
