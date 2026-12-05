# 0002. Serving Environment: vLLM and Qwen3.5-9B on an NVIDIA A40

- Status: Accepted
- Date: 2026-12-03
- Task: T05 (#12)

## Context

The confidence gate reads the probability of the token that decides each routing decision, and the study measures how much decisions drift from run to run. The serving stack therefore has to:

- Return per-token log-probabilities.
- Run with a fixed, recorded batch size, so that serving noise can be measured and held constant.
- Serve an open-weight model whose license permits research use, at a fixed version.
- Stay affordable for roughly 2,600 inference calls plus calibration sweeps.

The full stack is recorded in `configs/serving_environment.yaml`.

## Options considered

Where the model runs:

- llama.cpp on the author's Mac: no cost, but slower than a datacenter GPU, and batch-size pinning was not tested on this path.
- A shared model gateway offered by the research computing cloud: billed per token, with no setup. Its documentation does not mention log-probabilities, and requests from many users are batched together, so the batch size cannot be pinned.
- A dedicated virtual machine on the same cloud, with one passed-through GPU and its own inference server: billed per hour only while running, with full control of the server settings. GPUs offered were the NVIDIA A16 (16 GB) and the NVIDIA A40 (48 GB).

Which model:

- Qwen3.5-9B in bf16: 19.3 GB of weights, Apache 2.0, runs at its native precision on the A40.
- Qwen3.8-27B in FP8: newer and more capable, 30.9 GB, Apache 2.0. The A40 (Ampere) has no native FP8 support, so the weights would run through a conversion path, an extra source of numerical variation in a study of variation. In bf16 the model would need about 54 GB and does not fit.
- A 16 GB GPU (the A16, or the T4 from the original plan) cannot hold Qwen3.5-9B in bf16 together with its request cache.

## Decision

Serve Qwen3.5-9B in bf16, pinned to commit `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, with vLLM 0.34.0 on a dedicated cloud virtual machine with one NVIDIA A40. The server handles one request at a time (batch size 1) with a fixed seed, as set in `scripts/serve.sh`.

## Consequences

- Both properties the gate depends on are confirmed: on 2026-12-03 the server returned the deciding token's log-probability, and 10 identical requests gave identical tokens and log-probabilities, including after a full restart of the machine and the server.
- One request at a time is slower than batched serving. At about 2,600 calls the run time stays small. The calibration sweep (T10, T11) varies the batch size deliberately to measure the noise floor.
- The machine costs about $0.46 per hour while running and is stopped between sessions. After a stop the GPU returns to a shared pool, so a start can wait if no A40 is free.
- The model is a mid-sized open model rather than a frontier model. Results describe routing with this class of model. T31 (#38) re-runs P1 and P2 with a hosted model as a stretch goal.
- Revisit if the noise-floor sweep shows the batch-size pin does not hold, or if the A40 becomes unavailable for long periods.
