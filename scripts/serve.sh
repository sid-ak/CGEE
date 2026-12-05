#!/bin/bash
# Start the vLLM model server on the serving VM with the pinned settings.
#
# Run on the VM:  bash ~/serve.sh
# The server runs in the background and logs to ~/vllm-serve.log. docs/usage.md describes how
# to check that it is ready.
#
# Any arguments are passed to vLLM after the pinned flags. vLLM uses the last value of a flag
# given twice, so `bash ~/serve.sh --max-num-seqs 16` starts a temporary server that differs from
# the pinned one in that flag only. Such a server is not the pinned environment: it has its own
# manifest in configs/. With no arguments, the script starts the pinned server.
#
# This script is the only place the server settings are written. configs/serving_environment.yaml
# records the rest of the stack and points here, so a change to these flags is a change to the
# experiment's configuration and needs a new manifest.
set -euo pipefail

MODEL_DIR="$HOME/models/Qwen3.5-9B"
LOG_FILE="$HOME/vllm-serve.log"

# The brackets stop the pattern from matching this check's own command line.
if pgrep -f '[v]llm serve' > /dev/null; then
  echo "A vLLM server is already running; stop it first with: pkill -f '[v]llm serve'"
  exit 1
fi

source "$HOME/vllm-env/bin/activate"

# --served-model-name        the name requests use in their "model" field
# --seed 0                   fixed sampling seed
# --max-num-seqs 1           one request per engine step, which pins the batch size to 1
# --max-model-len 8192       context limit per request; enough for an edge condition plus its state snapshot
# --max-logprobs 20          most alternatives a request may ask probabilities for
# --language-model-only      turns off the model's image and video inputs
# --gpu-memory-utilization   share of GPU memory vLLM reserves at startup (model plus request cache)
# --host 127.0.0.1           reachable only from inside the VM
# --port 8000                port of the OpenAI-compatible API that requests and the health check use
#
# Input comes from /dev/null and output goes to the log, so the server keeps nothing of the SSH
# session open: `ssh cgee-serve 'bash ~/serve.sh'` returns once the server process is launched,
# without waiting for it to be ready.
nohup vllm serve "$MODEL_DIR" \
  --served-model-name qwen3.5-9b \
  --seed 0 \
  --max-num-seqs 1 \
  --max-model-len 8192 \
  --max-logprobs 20 \
  --language-model-only \
  --gpu-memory-utilization 0.90 \
  --host 127.0.0.1 \
  --port 8000 \
  "$@" \
  < /dev/null > "$LOG_FILE" 2>&1 &

echo "Started vLLM (pid $!); log: $LOG_FILE"
