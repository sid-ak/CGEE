"""Check that the model server returns the deciding token's probability, and that repeats agree (T05, #12).

Run on the serving VM, with the server started by scripts/serve.sh:

    python probe_logprobs.py 10

It sends the same yes/no edge question the given number of times, prints the answer token and
its probability for each run, and ends with how many distinct results it saw. One distinct
result means every repeat returned the same token with exactly the same probabilities.
"""
import json
import math
import sys
import urllib.request

SERVER_URL = "http://127.0.0.1:8000/v1/chat/completions"

# A sample edge condition in the style the study uses: the model must answer only yes or no.
# The skipped test makes the answer less than certain, so the probabilities are informative.
EDGE_PROMPT = (
    "You are routing a coding pipeline.\n"
    "Condition: the test suite output shows that all tests passed.\n"
    "Test suite output:\n"
    "  collected 42 items\n"
    "  41 passed, 1 skipped in 3.2s\n"
    "Does the condition hold? Answer with exactly one word: yes or no."
)


def build_request() -> dict:
    """Return the request body: greedy decoding, one output token, top 5 alternatives with logprobs."""
    return {
        "model": "qwen3.5-9b",
        "messages": [{"role": "user", "content": EDGE_PROMPT}],
        "max_tokens": 1,
        "temperature": 0,
        "logprobs": True,
        "top_logprobs": 5,
        # Qwen3.5 writes reasoning text first by default; turn that off so the first token is the answer.
        "chat_template_kwargs": {"enable_thinking": False},
    }


def ask_once() -> dict:
    """Send one request and return the parsed JSON response."""
    body = json.dumps(build_request()).encode("utf-8")
    request = urllib.request.Request(SERVER_URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read())


def describe(response: dict) -> tuple[str, float, list[tuple[str, float]]]:
    """Pull out the chosen token, its logprob, and the top alternatives with their logprobs."""
    first = response["choices"][0]["logprobs"]["content"][0]
    alternatives = []
    for option in first["top_logprobs"]:
        alternatives.append((option["token"], option["logprob"]))
    return first["token"], first["logprob"], alternatives


def main() -> None:
    """Ask the question N times, print each answer, then report how many distinct results there were."""
    repeats = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    seen = []
    for run_number in range(1, repeats + 1):
        token, logprob, alternatives = describe(ask_once())
        print(f"run {run_number}: token={token!r} logprob={logprob!r} probability={math.exp(logprob):.6f}")
        if run_number == 1:
            for alt_token, alt_logprob in alternatives:
                print(f"    alternative {alt_token!r}: logprob={alt_logprob!r} probability={math.exp(alt_logprob):.6f}")
        # Keep the exact token and the full alternative list, so even a last-digit change counts as different.
        seen.append((token, logprob, alternatives))

    distinct = []
    for result in seen:
        if result not in distinct:
            distinct.append(result)
    print(f"distinct results across {repeats} runs: {len(distinct)}")


if __name__ == "__main__":
    main()
