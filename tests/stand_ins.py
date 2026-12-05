"""Stand-ins for the model server, shared by the tests, so that no test needs a network.

The recorded response in fixtures/chat_response.json is a real reply from the pinned server to the
smoke-test edge.
"""

import json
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
