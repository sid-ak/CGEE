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


def busy_server(fail_background: bool = False) -> tuple[Ask, list[dict]]:
    """Return a stand-in for a server under load, and the list of every request it received.

    Background requests ask for one alternative per token, while replay requests ask for more, which
    is how the stand-in tells them apart. Every request is answered with the recorded response after
    a short pause, so background requests overlap the replay's request as they would on a server.
    With `fail_background`, background requests fail as an unreachable server would.
    """
    requests = []

    def ask(body: dict, endpoint: str) -> tuple[dict, float]:
        """Record the request, wait briefly, then answer it or fail it."""
        requests.append(body)
        time.sleep(0.002)
        if fail_background and body["top_logprobs"] == 1:
            raise ConnectionError("server unreachable")
        return recorded_ask(body, endpoint)

    return ask, requests
