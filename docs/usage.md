# Usage Guide

How to reach the serving machine, start the model server and run basic checks. This guide grows as components are added.

## Serving environment

The decision model runs on a cloud virtual machine, `cgee-serve`, with one NVIDIA A40 GPU, serving Qwen3.5-9B through vLLM. The exact stack (driver, library versions, model revision and weight hashes) is recorded in [configs/serving_environment.yaml](../configs/serving_environment.yaml), and the reasons for it in [ADR 0002](decisions/0002-serving-environment.md).

The machine bills per hour only while it is running, so it is stopped between work sessions.

## SSH access

Access goes through the compute platform's SSH proxy. The proxy host and port are on the VM's Access page in the compute console. The proxy only accepts connections from addresses that have signed in to the console, so a new network needs one console sign-in first.

One-time setup on the local machine, adding an alias to `~/.ssh/config`:

```
Host cgee-serve
    HostName <proxy-host>
    Port <proxy-port>
    User ubuntu
    IdentityFile ~/.ssh/id_ed25519
```

Commands:

1. `ssh cgee-serve`: open a shell on the VM.
2. `ssh cgee-serve 'nvidia-smi'`: run one command and return.
3. `scp local_file.py cgee-serve:~/`: copy a file to the VM's home directory.
4. `scp cgee-serve:~/results.json .`: copy a file back.

## VM lifecycle

The VM is started and stopped from the compute console (Virtual Machines → `cgee-serve` → Start or Stop).

- Stop: keeps the disk and everything installed, and pauses billing.
- Start: the GPU is attached at boot. In testing, the A40 returned to the shared pool after a stop, so a start can queue if no A40 is free.
- A VM left stopped for 14 days has its disk moved to archive storage. The next start takes a few minutes longer while it is restored.
- Delete erases the disk. Results are copied off the VM before any delete.

## Model server

The server does not start on boot. [scripts/serve.sh](../scripts/serve.sh) starts it with the pinned settings, each explained in the script's comments, and refuses to start a second copy.

1. `scp scripts/serve.sh cgee-serve:~/`: copy the start script to the VM (needed once, and again after it changes).
2. `ssh cgee-serve 'bash ~/serve.sh'`: start the server in the background, logging to `~/vllm-serve.log`.
3. `ssh cgee-serve 'curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/health'`: prints `200` once the server is ready, about two minutes after starting.
4. `ssh cgee-serve 'tail -f ~/vllm-serve.log'`: follow the server log, where `Application startup complete.` marks readiness.
5. `ssh cgee-serve "pkill -f '[v]llm serve'"`: stop the server. The brackets stop the pattern from matching the `pkill` command itself.

## Running clients from the local machine

The server only listens inside the VM. The probe and the replay runner run from the repository on the local machine, through an SSH tunnel that makes the server's port appear locally, so the VM needs no copy of the Python package.

1. `ssh -f -N -o ExitOnForwardFailure=yes -L 8000:127.0.0.1:8000 cgee-serve`: open the tunnel in the background. It forwards local port 8000 to the server.
2. `curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/health`: prints `200` when the tunnel and the server are up.
3. `uv run python -m cgee.probe 10`: sends one yes/no edge question ten times and prints the answer token's probability for each. The last line, `distinct results across 10 runs: 1`, means every repeat was identical.
4. `uv run python -m cgee.replay corpus/smoke/tests-pass.json --replays 30 --output-dir data/smoke`: replays the smoke-test edge 30 times and writes one decision record per replay to a new file in `data/smoke/`, then prints how many distinct results there were. The run, and any failed attempt, is also logged in `data/run_log.jsonl`. Commit both after a run.
5. `pkill -f 'ssh -f -N -o ExitOnForwardFailure=yes -L 8000'`: close the tunnel.

Both clients read the model, the request settings, the seed and the batch size from `configs/serving_environment.yaml` and `scripts/serve.sh`, so a request always matches the pinned server.

## Reproduction pilot

The pilot runs on a temporary server: the pinned server with `--max-num-seqs 16`, so that concurrent requests are batched together. That server is recorded in [configs/pilot_server.yaml](../configs/pilot_server.yaml), and the pilot's design and decision rules are in [Experiment 1](experiments/01-reproduction-pilot.md). Every pilot run, screening included, is logged in `data/run_log.jsonl`.

1. Start the temporary server:
    1. `scp scripts/serve.sh cgee-serve:~/`: copy the start script, which passes extra arguments on to vLLM.
    2. `ssh cgee-serve "pkill -f '[v]llm serve'"`: stop the pinned server.
    3. `ssh cgee-serve 'bash ~/serve.sh --max-num-seqs 16'`: start the temporary server with the pilot manifest's extra flag.
    4. `ssh cgee-serve "grep -i -E 'duplicate keys|max_num_seqs' ~/vllm-serve.log"`: shows vLLM's warning that `--max-num-seqs` was given twice. vLLM uses the last value, 16.
2. Open the tunnel and check the server, as in steps 1 and 2 of the section above.
3. `uv run python -m cgee.pilot screen corpus/pilot/*.json corpus/smoke/tests-pass.json`: calls each candidate edge once per answer format and prints its probability of "yes" and its closeness class. The author approves the edge set from this list.
4. `uv run python -m cgee.pilot run <approved edge files>`: runs every cell of the pilot, 30 replays each, into `data/pilot/`. It stops at the first failed cell. Running the same command again skips every cell that already has a records file, so it runs the failed cell again in full and continues with the rest.
5. `uv run python -m cgee.pilot_analysis`: computes the measures and the outcome, A, B or C, and writes them to `analysis/pilot/results.md`.
6. Restore the pinned server:
    1. `ssh cgee-serve "pkill -f '[v]llm serve'"`: stop the temporary server.
    2. `ssh cgee-serve 'bash ~/serve.sh'`: start the pinned server.
    3. `uv run python -m cgee.probe 10`: once the health check returns `200`, prints `distinct results across 10 runs: 1`, as the pinned server always has.
7. Commit `data/pilot/`, `data/run_log.jsonl` and `analysis/pilot/results.md`.

## Varied-load follow-up

The follow-up runs the same eight pilot edges under background traffic that varies for the whole cell, as [Experiment 2](experiments/02-varied-load.md) describes. It uses the same temporary server as the pilot, and takes about 30 minutes.

1. Start the temporary server and open the tunnel, as in steps 1 and 2 of the section above.
2. `uv run python -m cgee.pilot run corpus/pilot/close-review-approve.json corpus/pilot/moderate-build-warnings.json corpus/pilot/moderate-deploy-healthy.json corpus/smoke/tests-pass.json corpus/pilot/moderate-review-nits.json corpus/pilot/clear-build-failed.json corpus/pilot/clear-tests-green.json corpus/pilot/clear-tests-red.json --loads varied --output-dir data/pilot_varied`: runs the 16 varied cells into `data/pilot_varied/`. Running it again skips completed cells.
3. `uv run python -m cgee.pilot_analysis --data-dir data/pilot_varied --baseline-dir data/pilot --results analysis/pilot_varied/results.md`: computes the varied cells and the pooled cells, and both outcomes.
4. Restore the pinned server, as in step 6 of the section above.
5. Commit `data/pilot_varied/`, `data/run_log.jsonl` and `analysis/pilot_varied/results.md`.

## High-load pilot

The high-load run asks build-warnings 200 times in each answer format while 10 to 15 background requests are running, and records a timeline of every answer, as [Experiment 3](experiments/03-high-load.md) describes. It uses the same temporary server as the pilot, and takes about 30 minutes.

1. Start the temporary server and open the tunnel, as in steps 1 and 2 of the reproduction pilot section.
2. `uv run python -m cgee.pilot check-streaming corpus/pilot/moderate-build-warnings.json`: with no other request running, asks each format once with streaming and once without. Both lines must say `identical`.
3. `uv run python -m cgee.pilot run corpus/pilot/moderate-build-warnings.json --replays 200 --loads high --output-dir data/pilot_high`: runs the 2 high-load cells into `data/pilot_high/`. Running it again skips completed cells.
4. `uv run python -m cgee.pilot_analysis --data-dir data/pilot_high --baseline-dir data/pilot --pool-dir data/pilot_varied --results analysis/pilot_high/results.md`: computes the high-load cells, the pooled cells across every load, both outcomes, and the server state at each fork.
5. Restore the pinned server, as in step 6 of the reproduction pilot section.
6. Commit `data/pilot_high/`, `data/run_log.jsonl` and `analysis/pilot_high/results.md`.

## Constant-load pilot

The constant-load run asks build-warnings 200 times in each answer format while all 15 background requests stay in flight, each replaced as soon as it finishes, as [Experiment 4](experiments/04-constant-load.md) describes. It records the same timeline as the high-load run, uses the same temporary server, and takes about 30 minutes.

1. Start the temporary server and open the tunnel, as in steps 1 and 2 of the reproduction pilot section.
2. `uv run python -m cgee.pilot run corpus/pilot/moderate-build-warnings.json --replays 200 --loads constant --output-dir data/pilot_constant`: runs the 2 constant-load cells into `data/pilot_constant/`. Running it again skips completed cells.
3. `uv run python -m cgee.pilot_analysis --data-dir data/pilot_constant --baseline-dir data/pilot --pool-dir data/pilot_varied --pool-dir data/pilot_high --results analysis/pilot_constant/results.md`: computes the constant-load cells, the pooled cells across every load, both outcomes, and the server state at each fork.
4. Restore the pinned server, as in step 6 of the reproduction pilot section.
5. Commit `data/pilot_constant/`, `data/run_log.jsonl` and `analysis/pilot_constant/results.md`.

## Reasoning under load

This run asks all 8 pilot edges for reasoning answers under the high and constant loads, keeping the 5 most likely tokens at every answer token, as [Experiment 5](experiments/05-reasoning-under-load.md) describes. Each cell runs 50 replays, then 150 more only when the first 50 hold a minority answer. It uses the same temporary server as the pilot, and takes about 1.25 hours if only build-warnings is topped up. Running the command again continues with the edges not yet run, skipping every completed stage.

1. Start the temporary server and open the tunnel, as in steps 1 and 2 of the reproduction pilot section.
2. `uv run python -m cgee.pilot run corpus/pilot/close-review-approve.json corpus/pilot/moderate-build-warnings.json corpus/pilot/moderate-deploy-healthy.json corpus/smoke/tests-pass.json corpus/pilot/moderate-review-nits.json corpus/pilot/clear-build-failed.json corpus/pilot/clear-tests-green.json corpus/pilot/clear-tests-red.json --loads high,constant --formats reasoning --replays 50 --top-up 150 --replay-gap 0,1 --alternatives 5 --output-dir data/pilot_reasoning`: runs the 16 cells into `data/pilot_reasoning/`, each stage its own records file. Running it again skips completed stages.
3. `uv run python -m cgee.pilot_analysis --data-dir data/pilot_reasoning --first-call-dir data/pilot --title "Reasoning Under Load Results" --results analysis/pilot_reasoning/results.md`: computes the cells, both loads pooled, both outcomes, where each minority answer was locked in and the margin there, the verdict probability by route, and the server state at each fork.
4. Restore the pinned server, as in step 6 of the reproduction pilot section.
5. Commit `data/pilot_reasoning/`, `data/run_log.jsonl` and `analysis/pilot_reasoning/results.md`.

## Verdict-first pilot

This run asks build-warnings to answer yes or no first and then explain, 50 times under the constant load, as [Experiment 6](experiments/06-verdict-first.md) describes. It uses the same temporary server as the pilot, and takes about 5 minutes.

1. Start the temporary server and open the tunnel, as in steps 1 and 2 of the reproduction pilot section.
2. `uv run python -m cgee.pilot run corpus/pilot/moderate-build-warnings.json --loads sequential --formats verdict_first --replays 1 --alternatives 5 --output-dir data/pilot_verdict_first/first_call`: asks the question once with no other request running, for the first-call probability.
3. `uv run python -m cgee.pilot run corpus/pilot/moderate-build-warnings.json --loads constant --formats verdict_first --replays 50 --replay-gap 0,1 --alternatives 5 --output-dir data/pilot_verdict_first`: runs the constant-load cell into `data/pilot_verdict_first/`.
4. `uv run python -m cgee.pilot_analysis --data-dir data/pilot_verdict_first --first-call-dir data/pilot_verdict_first/first_call --title "Verdict-First Results" --results analysis/pilot_verdict_first/results.md`: computes the cell, its outcome, the lock-in points, the verdict probability and the gap between yes and no at the verdict.
5. Restore the pinned server, as in step 6 of the reproduction pilot section.
6. Commit `data/pilot_verdict_first/`, `data/run_log.jsonl` and `analysis/pilot_verdict_first/results.md`.

## Calibration

Calibration asks every edge of the frozen corpus, the 12 corpus edges and the 7 controls, as [evaluation protocol v1](protocol_v1.md) describes. The busy arm runs on the temporary server under the constant load, 50 reasoning replays per edge, then 150 more for every edge whose first 50 hold a minority answer and always for the positive control. The pinned arm asks each edge 3 times in the reasoning format and once with the verdict first, on the pinned server. Both write into `data/raw/calibration/`, and running either command again skips every completed stage.

1. Start the temporary server and open the tunnel, as in steps 1 and 2 of the reproduction pilot section.
2. `uv run python -m cgee.study busy`: runs the busy arm.
3. Restore the pinned server, as in step 6 of the reproduction pilot section.
4. `uv run python -m cgee.study pinned`: runs the pinned arm.
5. `uv run python -m cgee.calibration`: writes each edge's counts, minority share, flip rate and delta from the noise floor, the pinned arm's format agreement, and the environment to `analysis/calibration/results.md`.
6. Commit `data/raw/calibration/`, `data/run_log.jsonl` and `analysis/calibration/results.md`.

## Fragility prototype

The prototype asks each of the 8 pilot edges on the pinned server, branches each first answer at every near-tie up to a gap of 0.5, and finds the near-tie gap and branch limit that flag exactly the pilot edges known to flip. The branches run on the pinned server and again on the busy server, to probe where they should run. Each edge's branching is one logged run, a few seconds long.

1. With the pinned server up and the tunnel open, `uv run python -m cgee.study pinned corpus/pilot/clear-build-failed.json corpus/pilot/clear-tests-green.json corpus/pilot/clear-tests-red.json corpus/pilot/close-review-approve.json corpus/pilot/moderate-build-warnings.json corpus/pilot/moderate-deploy-healthy.json corpus/pilot/moderate-review-nits.json corpus/smoke/tests-pass.json --output-dir data/raw/fragility/first_answers`: asks each pilot edge as the pinned arm does, for its first answer.
2. `uv run python -m cgee.fragility branch corpus/pilot/clear-build-failed.json corpus/pilot/clear-tests-green.json corpus/pilot/clear-tests-red.json corpus/pilot/close-review-approve.json corpus/pilot/moderate-build-warnings.json corpus/pilot/moderate-deploy-healthy.json corpus/pilot/moderate-review-nits.json corpus/smoke/tests-pass.json --records-dir data/raw/fragility/first_answers --output-dir data/raw/fragility/branches`: branches the first answers on the pinned server.
3. Start the temporary server, as in step 1 of the reproduction pilot section, and repeat step 2 with `--load constant`: branches the same answers under the constant load.
4. `uv run python -m cgee.fragility report --records-dir data/raw/fragility/first_answers --branches-dir data/raw/fragility/branches --fragile pilot-moderate-build-warnings --forks pilot-moderate-build-warnings:8,22,30,47,49,50,51,63 --results analysis/fragility/results.md`: writes the flags by gap and branch limit, the fitted setting, build-warnings' lock-in points and the cost, for each branch server.

## Instability predictors and gate fit

[Experiment 7](experiments/07-instability-predictors.md) reads the calibration records, and P4's flag needs each edge's first busy-server answer branched at the frozen setting. The gate fit then writes the configuration.

1. With the pinned server up, `uv run python -m cgee.fragility branch corpus/edges/*.json corpus/controls/*.json corpus/pilot/moderate-build-warnings.json --records-dir data/raw/calibration --output-dir data/raw/fragility/corpus_branches --max-gap 0.0 --source-load constant`: branches each edge's busy replay 0 at its exact ties. An answer with no near-tie is skipped.
2. `uv run python -m cgee.predictors --branches-dir data/raw/fragility/corpus_branches --p4-gap 0.0 --p4-limit 1 --p4-load sequential`: writes `analysis/instability_predictors/results.md`.
3. `uv run python -m cgee.gate_fit --p4-gap 0.0 --p4-limit 1 --p4-load sequential`: fits P2, records P4's setting, and writes `configs/gate_config.json` and `analysis/gate_fit/results.md`.

## Typed-predicate rewrites

P3's rewrites are code in `src/cgee/predicates.py` and need no server.

1. `uv run python -m cgee.predicates`: writes each corpus edge's rule, its route on the frozen snapshot, whether it preserves the condition's meaning, and the expressiveness coverage to `analysis/predicates/results.md`.

## Policy pilot

The pilot makes 10 decisions per edge under each policy with the runtime gate, on three corpus edges and the positive control. It takes about 40 minutes of busy-server time and a few minutes on the pinned server.

1. Start the temporary server and open the tunnel, as in steps 1 and 2 of the reproduction pilot section.
2. `uv run python -m cgee.policy_pilot busy corpus/edges/corpus-critical-issue-found.json corpus/edges/corpus-port-relevant.json corpus/edges/corpus-game-logic-coverage.json --replays 10`: decides the corpus edges under P1, P2 and P5, and saves P4's first answers.
3. `uv run python -m cgee.policy_pilot busy corpus/pilot/moderate-build-warnings.json --replays 10 --policies single_shot,fragility_gated,confidence_gated`: the positive control, which P2 cannot decide because the gate configuration has no flip rate for it.
4. Restore the pinned server, as in step 6 of the reproduction pilot section.
5. `uv run python -m cgee.policy_pilot branch`: finishes P4's decisions from the saved first answers.
6. `uv run python -m cgee.policy_pilot report`: writes the metrics and the final-run estimate to `analysis/policy_pilot/results.md`.

## Executor dry run

The executor walks `configs/pipelines/dry_run.dot` and routes its two conditions through the runtime gate on the pinned server. Each run writes its decisions to a new trace file and checks each one against the decision record schema.

1. With the pinned server up and the tunnel open, `uv run python -m cgee.executor configs/pipelines/dry_run.dot --policy confidence_gated --bind check_coverage=corpus/edges/corpus-game-logic-coverage.json --bind check_drift=corpus/edges/corpus-drift-detected.json --trace data/raw/dry_run/trace-confidence_gated.jsonl`: prints the path taken and each decision.
2. The same with `--policy fragility_gated` and `--trace data/raw/dry_run/trace-fragility_gated.jsonl`: runs P4, whose branches run on the same pinned server.

## Basic checks

Run on the VM after `ssh cgee-serve`.

1. `nvidia-smi`: GPU, driver version and memory use. With the server running, about 40 GB is in use: vLLM reserves 90% of GPU memory at startup for the model and its request cache.
2. `pgrep -fa '[v]llm serve'`: shows whether the server process is running.
3. `free -g`: memory on the VM. Most of the "used" memory is file cache from reading the model weights, which Linux releases on demand.
4. A single yes/no request that returns the probability of the answer token:

   ```
   curl -s http://127.0.0.1:8000/v1/chat/completions \
     -H 'Content-Type: application/json' \
     -d '{
       "model": "qwen3.5-9b",
       "messages": [{"role": "user", "content": "Is 7 a prime number? Answer with exactly one word: yes or no."}],
       "max_tokens": 1,
       "temperature": 0,
       "logprobs": true,
       "top_logprobs": 5,
       "chat_template_kwargs": {"enable_thinking": false}
     }'
   ```

   - `logprob` in `choices[0].logprobs.content[0]` is the natural log of the token's probability, so the probability is `exp(logprob)`.
   - `"enable_thinking": false` stops Qwen3.5 from writing reasoning text first, so the first token is the answer.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Connection reset by peer` on SSH | The VM is still booting, or the current network has not signed in to the console. | Wait a minute and retry, or sign in to the console from this network. |
| `RuntimeError: Failed to find C compiler` in the server log | Triton compiles a small C helper at startup and needs `gcc` and Python headers. | `sudo apt-get install -y build-essential python3.12-dev` (already installed on `cgee-serve`). |
| A process check always reports "running", or `pkill` ends the SSH command early | `pgrep -f` and `pkill -f` match their own command line when it contains the search text. | Use a bracket pattern such as `'[v]llm serve'`. |
| Health check returns `000` | The server is still loading or has failed. | `grep -i error ~/vllm-serve.log`. |
