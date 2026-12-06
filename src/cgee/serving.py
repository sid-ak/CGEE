"""Talk to the model server with the pinned settings, read from the files that define them.

The serving settings are written in exactly two places, and this module reads both rather than
repeating any value:

- configs/serving_environment.yaml: the model, its revision, the endpoint and the request settings.
- scripts/serve.sh: the server flags, including the served model name, the seed and the batch size.
"""

import json
import re
import time
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path

import yaml
from pydantic import BaseModel

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = "configs/serving_environment.yaml"
LAUNCH_SCRIPT_PATH = "scripts/serve.sh"


class ServerSettings(BaseModel):
    """Everything a client needs to send a request the way the study pins it."""

    endpoint: str
    served_model_name: str
    request_settings: dict
    model_repository: str
    model_revision: str
    seed: int
    batch_size: int


def read_launch_flag(script_text: str, flag: str) -> str:
    """Return the value given to a flag on the server command line in serve.sh.

    The pattern only matches a flag at the start of an indented line, which is how the command's
    continuation lines are written. The comment block above the command repeats the flag names on
    lines that start with "#", so those never match.
    """
    for line in script_text.splitlines():
        match = re.match(r"^\s+" + re.escape(flag) + r" (\S+)", line)
        if match:
            return match.group(1)
    raise ValueError(f"{flag} is not set on the server command line in {LAUNCH_SCRIPT_PATH}")


def load_server_settings(root: Path = REPOSITORY_ROOT) -> ServerSettings:
    """Read the pinned server settings from the environment manifest and the launch script."""
    manifest = yaml.safe_load((root / MANIFEST_PATH).read_text(encoding="utf-8"))
    script_text = (root / LAUNCH_SCRIPT_PATH).read_text(encoding="utf-8")
    return ServerSettings(
        endpoint=manifest["server"]["endpoint"],
        served_model_name=read_launch_flag(script_text, "--served-model-name"),
        request_settings=manifest["server"]["request_settings"],
        model_repository=manifest["model"]["repository"],
        model_revision=manifest["model"]["revision"],
        seed=int(read_launch_flag(script_text, "--seed")),
        batch_size=int(read_launch_flag(script_text, "--max-num-seqs")),
    )


def build_chat_request(prompt: str, settings: ServerSettings, top_logprobs: int, max_tokens: int = 1) -> dict:
    """Return a request with each output token's probability and its top alternatives.

    The default of one output token is the edge question's answer, yes or no. A longer limit is for
    answers that reason before their verdict.
    """
    body = {
        "model": settings.served_model_name,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "top_logprobs": top_logprobs,
    }
    # The pinned settings from the manifest: temperature, logprobs and the chat template options.
    for key, value in settings.request_settings.items():
        body[key] = value
    return body


def send_chat_request(body: dict, endpoint: str) -> dict:
    """Send one request to the server and return the parsed JSON response."""
    data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(endpoint, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.loads(response.read())


def send_streaming_request(
    body: dict, endpoint: str, on_first_output: Callable[[], None] | None = None
) -> list[tuple[float, dict]]:
    """Send one streaming request and return every chunk with the time it arrived.

    The server sends the first chunk once it has started producing the answer, so `on_first_output`,
    when given, is called at that moment: the request is then known to be running on the server.
    The request asks for the token counts as a last chunk of its own. Arrival times are on the
    monotonic clock.
    """
    streamed = dict(body)
    streamed["stream"] = True
    streamed["stream_options"] = {"include_usage": True}
    data = json.dumps(streamed).encode("utf-8")
    request = urllib.request.Request(endpoint, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return read_stream(response, on_first_output)


def read_stream(
    lines: Iterable[bytes], on_first_output: Callable[[], None] | None = None
) -> list[tuple[float, dict]]:
    """Read a streamed answer line by line, returning each chunk with the time it arrived.

    Each chunk is a line "data: {...}", and the stream ends with "data: [DONE]". `on_first_output`,
    when given, is called once, at the first chunk. Raises RuntimeError when a chunk reports an
    error, or when the stream ends without any chunk, so that a request that failed is never taken
    for one that ran.
    """
    chunks = []
    for line in lines:
        if not line.startswith(b"data: {"):
            continue
        arrived_at = time.monotonic()
        chunk = json.loads(line[len(b"data: ") :])
        if "error" in chunk or chunk.get("object") == "error":
            raise RuntimeError(f"the server reported an error in the stream: {chunk}")
        if not chunks and on_first_output is not None:
            on_first_output()
        chunks.append((arrived_at, chunk))
    if not chunks:
        raise RuntimeError("the stream ended without any output")
    return chunks


def stream_usage(chunks: list[tuple[float, dict]]) -> dict | None:
    """Return the token counts a stream reported in its last chunk, or None when it reported none."""
    for _arrived_at, chunk in reversed(chunks):
        if chunk.get("usage"):
            return chunk["usage"]
    return None


def assemble_stream(chunks: list[tuple[float, dict]]) -> tuple[dict, list[float]]:
    """Rebuild a streamed answer as the response a request without streaming returns.

    Returns that response, with the answer text, the per-token logprobs, the finish reason and the
    token counts, and the arrival time of each answer token, in the order of the tokens.
    """
    content = []
    entries = []
    token_times = []
    finish_reason = None
    for arrived_at, chunk in chunks:
        if not chunk["choices"]:
            continue
        choice = chunk["choices"][0]
        content.append(choice["delta"].get("content") or "")
        if choice.get("logprobs") and choice["logprobs"].get("content"):
            for entry in choice["logprobs"]["content"]:
                entries.append(entry)
                token_times.append(arrived_at)
        if choice.get("finish_reason") is not None:
            finish_reason = choice["finish_reason"]
    usage = stream_usage(chunks)
    if finish_reason is None or usage is None:
        raise RuntimeError("the stream ended without a finish reason and token counts")
    response = {
        "choices": [
            {
                "message": {"role": "assistant", "content": "".join(content)},
                "logprobs": {"content": entries},
                "finish_reason": finish_reason,
            }
        ],
        "usage": usage,
    }
    return response, token_times


def first_token(response: dict) -> tuple[str, float, list[tuple[str, float]]]:
    """Return the first generated token, its logprob, and the top alternatives with their logprobs."""
    first = response["choices"][0]["logprobs"]["content"][0]
    alternatives = []
    for option in first["top_logprobs"]:
        alternatives.append((option["token"], option["logprob"]))
    return first["token"], first["logprob"], alternatives
