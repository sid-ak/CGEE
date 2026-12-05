"""Replay one edge condition against the model server and write one decision record per replay.

Run from the repository root, with the server reachable at the manifest's endpoint (on the serving
machine, or from another machine through an SSH tunnel to it):

    uv run python -m cgee.replay corpus/smoke/tests-pass.json --replays 30 --output-dir data/smoke

Every replay sends the identical request against the identical frozen state, so any difference
between the records comes from the serving stack, not from the input. The records follow the
decision-record schema, use the single-shot policy, and go to a new append-only JSON Lines file.
"""

import argparse
import hashlib
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

from cgee.schemas import DecisionRecord, GateBranch, Policy
from cgee.serving import (
    MANIFEST_PATH,
    ServerSettings,
    build_chat_request,
    first_token,
    load_server_settings,
    send_chat_request,
)

# The question each edge evaluation asks. The answer must be a single word so that its first token
# carries the whole decision and the token's probability is the decision's confidence.
EDGE_PROMPT_TEMPLATE = (
    "You are routing a coding pipeline.\n"
    "Condition: {condition}\n"
    "Pipeline state:\n"
    "{snapshot}\n"
    "Does the condition hold for this state? Answer with exactly one word: yes or no."
)

# How many alternative tokens to keep with each answer, for inspecting how close the call was.
TOP_LOGPROBS = 5


def load_edge(path: Path) -> dict:
    """Read an edge file: its identifier, its condition and the frozen state it is judged against."""
    edge = json.loads(path.read_text(encoding="utf-8"))
    for field in ("edge_id", "condition", "snapshot"):
        if field not in edge:
            raise ValueError(f"{path} has no {field!r} field")
    return edge


def snapshot_hash(snapshot: str) -> str:
    """Return the SHA-256 of the frozen state, as 64 lowercase hexadecimal characters."""
    return hashlib.sha256(snapshot.encode("utf-8")).hexdigest()


def edge_prompt(edge: dict) -> str:
    """Return the full question for one edge, with its condition and frozen state filled in."""
    return EDGE_PROMPT_TEMPLATE.format(condition=edge["condition"], snapshot=edge["snapshot"])


def decision_from_token(token: str) -> bool:
    """Turn the model's answer token into a routing decision: True when the condition holds."""
    answer = token.strip().lower()
    if answer == "yes":
        return True
    if answer == "no":
        return False
    raise ValueError(f"the model answered {token!r}, which is neither yes nor no")


def build_record(
    edge: dict,
    response: dict,
    replay_index: int,
    run_id: str,
    settings: ServerSettings,
    latency_ms: float,
) -> DecisionRecord:
    """Turn one server response into a validated single-shot decision record."""
    token, logprob, _alternatives = first_token(response)
    decision = decision_from_token(token)
    usage = response["usage"]
    record = {
        "run_id": run_id,
        "policy": Policy.SINGLE_SHOT,
        "edge_id": edge["edge_id"],
        "replay_index": replay_index,
        "recorded_at": datetime.now(timezone.utc),
        "condition": edge["condition"],
        "snapshot_hash": snapshot_hash(edge["snapshot"]),
        "first_decision": decision,
        # The probability of the answer token is exp(logprob).
        "first_probability": math.exp(logprob),
        "gate_branch": GateBranch.SINGLE_SHOT,
        "decision": decision,
        "inference_calls": 1,
        "prompt_tokens": usage["prompt_tokens"],
        "completion_tokens": usage["completion_tokens"],
        "latency_ms": latency_ms,
        "run": {
            "model": settings.model_repository,
            "model_revision": settings.model_revision,
            "serving_manifest": MANIFEST_PATH,
            "batch_size": settings.batch_size,
            "seed": settings.seed,
            "temperature": settings.request_settings["temperature"],
        },
    }
    return DecisionRecord.model_validate(record)


def ask_server(body: dict, endpoint: str) -> tuple[dict, float]:
    """Send one request and return the response with the wall-clock time it took, in milliseconds."""
    started = time.perf_counter()
    response = send_chat_request(body, endpoint)
    elapsed_ms = (time.perf_counter() - started) * 1000
    return response, elapsed_ms


def run_replays(edge_path: Path, replays: int, output_dir: Path, ask=ask_server) -> Path:
    """Replay one edge, write every record to a new JSON Lines file, and return that file's path.

    `ask` sends one request and returns the response and its latency. Tests pass a stand-in that
    returns a recorded response, so the replay logic can be checked without a server.
    """
    settings = load_server_settings()
    edge = load_edge(edge_path)
    body = build_chat_request(edge_prompt(edge), settings, TOP_LOGPROBS)
    started_at = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"replay-{edge['edge_id']}-{started_at}"

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{run_id}.jsonl"
    # Mode "x" creates the file and fails if it already exists, so a run never overwrites another.
    with open(output_path, "x", encoding="utf-8") as output:
        for replay_index in range(replays):
            response, latency_ms = ask(body, settings.endpoint)
            record = build_record(edge, response, replay_index, run_id, settings, latency_ms)
            output.write(record.model_dump_json() + "\n")
    return output_path


def distinct_results(results: list) -> list:
    """Return each different result once, in the order first seen.

    Results are compared with ==, not hashed, so a result may hold lists, such as the alternative
    tokens of an answer.
    """
    distinct = []
    for result in results:
        if result not in distinct:
            distinct.append(result)
    return distinct


def summarize(records_path: Path) -> str:
    """Describe how many replays there were and how many distinct (decision, probability) pairs."""
    outcomes = []
    for line in records_path.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        outcomes.append((record["decision"], record["first_probability"]))
    distinct = distinct_results(outcomes)
    lines = [f"{len(outcomes)} replays, {len(distinct)} distinct (decision, probability) results:"]
    for decision, probability in distinct:
        count = outcomes.count((decision, probability))
        lines.append(f"  decision={decision} probability={probability!r}: {count} replays")
    return "\n".join(lines)


def main() -> None:
    """Parse the command line, run the replays, and print where the records went and a summary."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("edge", type=Path, help="edge file with edge_id, condition and snapshot")
    parser.add_argument("--replays", type=int, default=30, help="how many times to ask (default 30)")
    parser.add_argument("--output-dir", type=Path, default=Path("data/smoke"), help="folder for the records")
    arguments = parser.parse_args()

    records_path = run_replays(arguments.edge, arguments.replays, arguments.output_dir)
    print(f"wrote {records_path}")
    print(summarize(records_path))


if __name__ == "__main__":
    main()
