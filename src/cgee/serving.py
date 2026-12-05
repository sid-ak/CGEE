"""Talk to the model server with the pinned settings, read from the files that define them.

The serving settings are written in exactly two places, and this module reads both rather than
repeating any value:

- configs/serving_environment.yaml: the model, its revision, the endpoint and the request settings.
- scripts/serve.sh: the server flags, including the served model name, the seed and the batch size.
"""

import json
import re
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


def send_streaming_request(body: dict, endpoint: str, on_first_output: Callable[[], None]) -> None:
    """Send one streaming request, call `on_first_output` at its first chunk, then read the rest.

    The server sends the first chunk once it has started producing the answer, so the call marks the
    moment the request is known to be running on the server. Only the timing is wanted, so the
    answer itself is read and discarded.
    """
    streamed = dict(body)
    streamed["stream"] = True
    data = json.dumps(streamed).encode("utf-8")
    request = urllib.request.Request(endpoint, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        read_stream(response, on_first_output)


def read_stream(lines: Iterable[bytes], on_first_output: Callable[[], None]) -> None:
    """Read a streamed answer line by line, calling `on_first_output` once, at the first chunk.

    Each chunk is a line "data: {...}", and the stream ends with "data: [DONE]". Raises RuntimeError
    when a chunk reports an error, or when the stream ends without any chunk, so that a request that
    failed is never taken for one that ran.
    """
    first = True
    for line in lines:
        if not line.startswith(b"data: {"):
            continue
        chunk = json.loads(line[len(b"data: ") :])
        if "error" in chunk or chunk.get("object") == "error":
            raise RuntimeError(f"the server reported an error in the stream: {chunk}")
        if first:
            on_first_output()
            first = False
    if first:
        raise RuntimeError("the stream ended without any output")


def first_token(response: dict) -> tuple[str, float, list[tuple[str, float]]]:
    """Return the first generated token, its logprob, and the top alternatives with their logprobs."""
    first = response["choices"][0]["logprobs"]["content"][0]
    alternatives = []
    for option in first["top_logprobs"]:
        alternatives.append((option["token"], option["logprob"]))
    return first["token"], first["logprob"], alternatives
