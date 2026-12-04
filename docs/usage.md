# Usage Guide

How to reach the serving machine, start the model server and run basic checks. This guide grows as components are added.

## Serving environment

The decision model runs on a cloud virtual machine with one GPU:

- Machine: `cgee-serve`, Ubuntu 24.04, 8 vCPU, 32 GB RAM, 200 GB disk.
- GPU: NVIDIA A40 (46 GB), NVIDIA driver 620.70.06 (server branch, open kernel module).
- Inference server: vLLM 0.34.0 with PyTorch 2.14.0 (CUDA 13.0), in the Python environment `~/vllm-env`.
- Model: `Qwen/Qwen3.5-9B` in bf16, pinned to commit `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, stored in `~/models/Qwen3.5-9B`.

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

The server does not start on boot. After each VM start:

1. `ssh cgee-serve`: log in.
2. `source ~/vllm-env/bin/activate`: enter the Python environment.
3. Start the server in the background:

   ```
   nohup vllm serve ~/models/Qwen3.5-9B \
     --served-model-name qwen3.5-9b \
     --seed 0 \
     --max-num-seqs 1 \
     --max-model-len 8192 \
     --max-logprobs 20 \
     --language-model-only \
     --gpu-memory-utilization 0.90 \
     --host 127.0.0.1 --port 8000 \
     > ~/vllm-serve.log 2>&1 &
   ```

   - `--max-num-seqs 1` processes one request at a time, which pins the batch size.
   - `--language-model-only` turns off the model's image and video inputs.
   - `--host 127.0.0.1` keeps the server reachable only from inside the VM.
4. `curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/health`: prints `200` once the server is ready, about two minutes after starting.
5. `tail -f ~/vllm-serve.log`: follow the server log; `Application startup complete.` marks readiness.
6. `pkill -f '[v]llm serve'`: stop the server. The brackets stop the pattern from matching the `pkill` command itself.

## Basic checks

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
