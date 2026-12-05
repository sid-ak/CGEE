"""Check that the model server returns the deciding token's probability, and that repeats agree.

Run from the repository root, with the server reachable at the manifest's endpoint (on the serving
machine, or through an SSH tunnel to it, as docs/usage.md describes):

    uv run python -m cgee.probe 10

It sends the same yes/no edge question the given number of times, prints the answer token and
its probability for each run, and ends with how many distinct results it saw. One distinct
result means every repeat returned the same token with exactly the same probabilities.

Until December 5, 2026 this was the script scripts/probe_logprobs.py. The verification entries in
configs/serving_environment.yaml use that path, because a manifest is not edited after a run.
"""

import math
import sys

from cgee.results import distinct_results
from cgee.serving import build_chat_request, first_token, load_server_settings, send_chat_request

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


def main() -> None:
    """Ask the question N times, print each answer, then report how many distinct results there were."""
    if len(sys.argv) > 1:
        repeats = int(sys.argv[1])
    else:
        repeats = 1
    settings = load_server_settings()
    body = build_chat_request(EDGE_PROMPT, settings, top_logprobs=5)
    seen = []
    for run_number in range(1, repeats + 1):
        token, logprob, alternatives = first_token(send_chat_request(body, settings.endpoint))
        print(f"run {run_number}: token={token!r} logprob={logprob!r} probability={math.exp(logprob):.6f}")
        if run_number == 1:
            for alt_token, alt_logprob in alternatives:
                alt_probability = math.exp(alt_logprob)
                print(f"    alternative {alt_token!r}: logprob={alt_logprob!r}", end=" ")
                print(f"probability={alt_probability:.6f}")
        # Keep the exact token and the full alternative list, so even a last-digit change counts as different.
        seen.append((token, logprob, alternatives))

    print(f"distinct results across {repeats} runs: {len(distinct_results(seen))}")


if __name__ == "__main__":
    main()
