"""Stand-ins for the model server, shared by the tests, so that no test needs a network.

The recorded response in fixtures/chat_response.json is a real reply from the pinned server to the
smoke-test edge.
"""

import json
import time
from collections.abc import Callable
from pathlib import Path

from cgee.serving import REPOSITORY_ROOT

SMOKE_EDGE = REPOSITORY_ROOT / "corpus" / "smoke" / "tests-pass.json"
RECORDED_RESPONSE = Path(__file__).parent / "fixtures" / "chat_response.json"

# Prompt tokens the background-request stand-in reports for every request.
FILLER_PROMPT_TOKENS = 500

# The type of a replay runner's `ask`: send one request, return the response and its latency.
Ask = Callable[[dict, str], tuple[dict, float]]


def load_recorded_response() -> dict:
    """Return the recorded chat-completion response used in place of a live server."""
    return json.loads(RECORDED_RESPONSE.read_text(encoding="utf-8"))


def recorded_ask(body: dict, endpoint: str) -> tuple[dict, float]:
    """Stand in for the server: return the recorded response and a fixed latency."""
    return load_recorded_response(), 12.5


def ask_failing_after(answered: int) -> tuple[Ask, list[dict]]:
    """Return a stand-in that answers `answered` requests, then fails as an unreachable server would.

    The list it comes with collects every request the stand-in received, including the failed one.
    """
    requests = []

    def ask(body: dict, endpoint: str) -> tuple[dict, float]:
        """Answer from the recording until the limit, then raise ConnectionError."""
        requests.append(body)
        if len(requests) > answered:
            raise ConnectionError("server unreachable")
        return recorded_ask(body, endpoint)

    return ask, requests


def reasoning_response(tokens: list[str], yes_logprob: float, no_logprob: float) -> dict:
    """Return a constructed reasoning answer made of the given tokens, in the server's response shape.

    Unlike the recorded response, this one is built by hand: no reasoning answer has been recorded
    yet. Each token's alternatives are the token itself, except for a yes or no token, whose
    alternatives are " yes" and " no" with the given logprobs.
    """
    entries = []
    for token in tokens:
        if token.strip().lower() in ("yes", "no"):
            alternatives = [
                {"token": " yes", "logprob": yes_logprob},
                {"token": " no", "logprob": no_logprob},
            ]
        else:
            alternatives = [{"token": token, "logprob": 0.0}]
        entries.append({"token": token, "logprob": alternatives[0]["logprob"], "top_logprobs": alternatives})
    return {
        "choices": [
            {
                "message": {"role": "assistant", "content": "".join(tokens)},
                "logprobs": {"content": entries},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 150, "completion_tokens": len(tokens)},
    }


def streaming_fillers(
    run_seconds: float, fail: bool = False, output_delay: float = 0.005
) -> tuple[Callable, list[tuple[str, float]]]:
    """Return a stand-in for sending background requests, and a list of what happened when.

    Each background request gives its first output after `output_delay` seconds and then runs for
    `run_seconds` more. The list collects ("first output", time) and ("finished", time) for every
    background request, on the monotonic clock. Each request returns one chunk, its token counts:
    FILLER_PROMPT_TOKENS prompt tokens and its max_tokens generated. With `fail`, every background
    request fails before any output, as an unreachable server would.
    """
    events = []

    def send_filler(
        body: dict, endpoint: str, on_first_output: Callable[[], None]
    ) -> list[tuple[float, dict]]:
        """Pause, report the first output, run on, then finish with the token counts; or fail at once."""
        if fail:
            raise ConnectionError("server unreachable")
        time.sleep(output_delay)
        events.append(("first output", time.monotonic()))
        on_first_output()
        time.sleep(run_seconds)
        finished_at = time.monotonic()
        events.append(("finished", finished_at))
        usage = {"prompt_tokens": FILLER_PROMPT_TOKENS, "completion_tokens": body["max_tokens"]}
        return [(finished_at, {"choices": [], "usage": usage})]

    return send_filler, events


def timed_ask() -> tuple[Ask, list[float]]:
    """Return a stand-in for the replay's request, answering from the recording, and its send times."""
    sent = []

    def ask(body: dict, endpoint: str) -> tuple[dict, float]:
        """Record when the request was sent, then answer it."""
        sent.append(time.monotonic())
        return recorded_ask(body, endpoint)

    return ask, sent


def stream_chunks(response: dict, token_interval: float = 0.01) -> list[tuple[float, dict]]:
    """Return a response as the chunks a server streams it in, each with its arrival time.

    The chunks are a role chunk, then one chunk per token, with the finish reason on the last, then
    a chunk with the token counts and no choices, as vLLM sends them. Tokens arrive `token_interval`
    seconds apart, from time 0.
    """
    choice = response["choices"][0]
    entries = choice["logprobs"]["content"]
    chunks = [(0.0, {"choices": [{"delta": {"role": "assistant", "content": ""}, "logprobs": None}]})]
    for index, entry in enumerate(entries):
        finish_reason = None
        if index == len(entries) - 1:
            finish_reason = choice["finish_reason"]
        token_chunk = {
            "choices": [
                {
                    "delta": {"content": entry["token"]},
                    "logprobs": {"content": [entry]},
                    "finish_reason": finish_reason,
                }
            ]
        }
        chunks.append(((index + 1) * token_interval, token_chunk))
    chunks.append(((len(entries) + 1) * token_interval, {"choices": [], "usage": response["usage"]}))
    return chunks


def timed_streamed_ask(answer_seconds: float) -> tuple[Callable, list[float]]:
    """Return a stand-in for a streamed replay that takes `answer_seconds`, and its send times.

    It answers from the recording, with its tokens spread evenly over the answer's time.
    """
    sent = []

    def ask_streamed(body: dict, endpoint: str) -> tuple[dict, float, list[float]]:
        """Record when the request was sent, take the answer's time, then answer it."""
        started = time.monotonic()
        sent.append(started)
        time.sleep(answer_seconds)
        latency_ms = (time.monotonic() - started) * 1000
        response = load_recorded_response()
        token_count = len(response["choices"][0]["logprobs"]["content"])
        token_times_ms = []
        for index in range(token_count):
            token_times_ms.append(latency_ms * (index + 1) / token_count)
        return response, latency_ms, token_times_ms

    return ask_streamed, sent
