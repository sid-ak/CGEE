"""Replay one edge condition against the model server and write one decision record per replay.

Run from the repository root, with the server reachable at the manifest's endpoint (on the serving
machine, or from another machine through an SSH tunnel to it):

    uv run python -m cgee.replay corpus/smoke/tests-pass.json --replays 30 --output-dir data/smoke

Every replay sends the identical request against the identical frozen state, so any difference
between the records comes from the serving stack, not from the input. The records follow the
decision-record schema, use the single-shot policy, and go to a new append-only JSON Lines file.
Every run, completed or failed, is also recorded in the run log, data/run_log.jsonl.
"""

import argparse
import hashlib
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

from cgee.results import distinct_results
from cgee.run_log import RUN_LOG_PATH, append_entry, code_version, repository_path
from cgee.schemas import DecisionRecord, GateBranch, Policy, RunFinished, RunStarted, RunStatus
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


def run_replays(edge_path: Path, replays: int, output_dir: Path, run_log: Path, ask=ask_server) -> Path:
    """Replay one edge, write every record to a new JSON Lines file, and return that file's path.

    The records file is created only after every replay has succeeded, so every records file in the
    data folder is a complete run. The run log gets a started entry before the first request and a
    finished entry at the end. If the server cannot be reached or the model gives an answer other
    than yes or no, the finished entry records the failure, how many replays had succeeded and the
    error, and the error is raised again. A run killed outright leaves only its started entry.

    A run that cannot read its code version with git stops before the started entry and before any
    request, so it collects no data and leaves nothing to log.

    `ask` sends one request and returns the response and its latency. Tests pass a stand-in that
    returns a recorded response, so the replay logic can be checked without a server.
    """
    settings = load_server_settings()
    edge = load_edge(edge_path)
    body = build_chat_request(edge_prompt(edge), settings, TOP_LOGPROBS)
    started_at = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"replay-{edge['edge_id']}-{started_at}"
    output_path = output_dir / f"{run_id}.jsonl"
    commit, modified = code_version()
    started = RunStarted(
        run_id=run_id,
        recorded_at=datetime.now(timezone.utc),
        tool="cgee.replay",
        policy=Policy.SINGLE_SHOT,
        edge_id=edge["edge_id"],
        edge_file=repository_path(edge_path),
        snapshot_hash=snapshot_hash(edge["snapshot"]),
        replays_requested=replays,
        output_file=repository_path(output_path),
        serving_manifest=MANIFEST_PATH,
        code_commit=commit,
        code_modified=modified,
    )
    append_entry(run_log, started)

    records = []
    try:
        for replay_index in range(replays):
            response, latency_ms = ask(body, settings.endpoint)
            records.append(build_record(edge, response, replay_index, run_id, settings, latency_ms))
        output_dir.mkdir(parents=True, exist_ok=True)
        # Mode "x" creates the file and fails if it already exists, so a run never overwrites another.
        with open(output_path, "x", encoding="utf-8") as output:
            output.write("".join(record.model_dump_json() + "\n" for record in records))
    except BaseException as error:
        # BaseException, so that a run stopped with Ctrl-C is logged as failed too.
        failed = RunFinished(
            run_id=run_id,
            recorded_at=datetime.now(timezone.utc),
            status=RunStatus.FAILED,
            replays_collected=len(records),
            output_file=None,
            error=f"{type(error).__name__}: {error}",
        )
        append_entry(run_log, failed)
        raise

    completed = RunFinished(
        run_id=run_id,
        recorded_at=datetime.now(timezone.utc),
        status=RunStatus.COMPLETED,
        replays_collected=len(records),
        output_file=repository_path(output_path),
        error=None,
    )
    append_entry(run_log, completed)
    return output_path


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
    parser.add_argument("--run-log", type=Path, default=RUN_LOG_PATH, help="run log to append to")
    arguments = parser.parse_args()

    records_path = run_replays(arguments.edge, arguments.replays, arguments.output_dir, arguments.run_log)
    print(f"wrote {records_path}")
    print(f"logged the run in {arguments.run_log}")
    print(summarize(records_path))


if __name__ == "__main__":
    main()
