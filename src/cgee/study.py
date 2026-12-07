"""Run the study's replays: single-shot decisions on the busy server or the pinned server.

Run from the repository root, with the server for the chosen arm running:

    uv run python -m cgee.study busy
    uv run python -m cgee.study pinned

The busy arm asks every edge under the constant load on the temporary pilot server, in the
reasoning format, in two stages: 50 replays, then 150 more for an edge whose first 50 hold a
minority answer, and always for the positive control. The pinned arm asks every edge on the pinned
server, one request at a time: 3 times in the reasoning format and once with the verdict first.
These are the counts of evaluation protocol v1; options change them.

Every replay is one version 2 decision record under the single-shot policy, keeping the 5 most
likely tokens at every answer token. Every run is logged in the run log. With no edges given, the
command asks every edge of the frozen corpus, after checking that the corpus still matches its
manifest. A stage that already has a records file is skipped, so a failed command can be run again.
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from cgee.corpus import MANIFEST_PATH as CORPUS_MANIFEST_PATH
from cgee.corpus import POSITIVE_CONTROL_PATH, current_manifest
from cgee.pilot import (
    PILOT_MANIFEST_PATH,
    RecordKind,
    answer_fields,
    ask_server,
    ask_server_streamed,
    load_pilot_settings,
    run_cells,
    run_metadata,
    send_streaming_request,
)
from cgee.replay import load_edge, snapshot_hash
from cgee.run_log import RUN_LOG_PATH
from cgee.schemas import (
    AnswerFormat,
    BackgroundSpan,
    CallRole,
    DecisionRecord,
    GateBranch,
    Load,
    ModelCall,
    Policy,
)
from cgee.serving import MANIFEST_PATH, ServerSettings, load_server_settings

# Where calibration records go, relative to the repository root.
CALIBRATION_DATA_DIR = Path("data/raw/calibration")

# The most likely tokens kept at every answer token.
ALTERNATIVES = 5

# The busy arm's two stages, from evaluation protocol v1.
BUSY_REPLAYS = 50
BUSY_TOP_UP = 150

# The pinned arm's replays in each answer format, from evaluation protocol v1.
PINNED_REPLAYS = {AnswerFormat.REASONING: 3, AnswerFormat.VERDICT_FIRST: 1}


def build_study_record(
    edge: dict,
    response: dict,
    replay_index: int,
    run_id: str,
    settings: ServerSettings,
    latency_ms: float,
    load: Load,
    answer_format: AnswerFormat,
    background_requests: int,
    token_times_ms: list[float] | None = None,
    background_timeline: list[BackgroundSpan] | None = None,
    recorded_at: datetime | None = None,
    alternatives: int = 0,
) -> DecisionRecord:
    """Turn one server response into a validated single-shot decision record, version 2.

    It takes the same arguments as the pilot's record builder, so the same cell runner can write it.
    The record names the pinned manifest for a sequential replay and the pilot server's otherwise.
    """
    if recorded_at is None:
        recorded_at = datetime.now(timezone.utc)
    fields = answer_fields(
        response,
        answer_format,
        latency_ms,
        background_requests,
        token_times_ms,
        background_timeline,
        alternatives,
    )
    call = ModelCall(role=CallRole.FIRST, **fields)
    # The probability of the deciding token: the token the verdict took.
    probability = None
    if call.yes_probability is not None:
        probability = call.yes_probability
        if call.verdict is False:
            probability = 1 - call.yes_probability
    manifest_path = PILOT_MANIFEST_PATH
    if load == Load.SEQUENTIAL:
        manifest_path = MANIFEST_PATH
    record = {
        "schema_version": 2,
        "run_id": run_id,
        "policy": Policy.SINGLE_SHOT,
        "edge_id": edge["edge_id"],
        "replay_index": replay_index,
        "recorded_at": recorded_at,
        "condition": edge["condition"],
        "snapshot_hash": snapshot_hash(edge["snapshot"]),
        "first_decision": call.verdict,
        "first_probability": probability,
        "gate_branch": GateBranch.SINGLE_SHOT,
        "decision": call.verdict,
        "inference_calls": 1,
        "prompt_tokens": call.prompt_tokens,
        "completion_tokens": call.completion_tokens,
        "latency_ms": latency_ms,
        "load": load,
        "answer_format": answer_format,
        "calls": [call],
        "run": run_metadata(settings, manifest_path),
    }
    return DecisionRecord.model_validate(record)


BUSY_KIND = RecordKind(
    "study-busy", "cgee.study", PILOT_MANIFEST_PATH, load_pilot_settings, build_study_record, DecisionRecord
)
PINNED_KIND = RecordKind(
    "study-pinned", "cgee.study", MANIFEST_PATH, load_server_settings, build_study_record, DecisionRecord
)


def frozen_edge_paths() -> list[Path]:
    """Return every edge file of the frozen corpus, refusing a corpus that no longer matches its manifest."""
    committed = json.loads(CORPUS_MANIFEST_PATH.read_text(encoding="utf-8"))
    if current_manifest() != committed:
        raise SystemExit(f"the edge files no longer match {CORPUS_MANIFEST_PATH}; the corpus is frozen")
    paths = []
    for row in committed["edges"]:
        paths.append(Path(row["file"]))
    return paths


def run_busy(
    edge_paths: list[Path],
    output_dir: Path,
    run_log: Path,
    replays: int = BUSY_REPLAYS,
    top_up: int = BUSY_TOP_UP,
    ask_streamed=ask_server_streamed,
    send_filler=send_streaming_request,
) -> list[Path]:
    """Ask every edge under the constant load in two stages; the positive control always gets both."""
    positive_control = load_edge(POSITIVE_CONTROL_PATH)["edge_id"]
    return run_cells(
        edge_paths,
        replays,
        output_dir,
        run_log,
        send_filler=send_filler,
        loads=[Load.CONSTANT],
        ask_streamed=ask_streamed,
        formats=[AnswerFormat.REASONING],
        alternatives=ALTERNATIVES,
        top_up=top_up,
        kind=BUSY_KIND,
        always_top_up=(positive_control,),
    )


def run_pinned(
    edge_paths: list[Path],
    output_dir: Path,
    run_log: Path,
    replays: dict[AnswerFormat, int] | None = None,
    ask=ask_server,
) -> list[Path]:
    """Ask every edge on the pinned server, in each answer format the given number of times."""
    if replays is None:
        replays = PINNED_REPLAYS
    written = []
    for answer_format, count in replays.items():
        written += run_cells(
            edge_paths,
            count,
            output_dir,
            run_log,
            ask=ask,
            loads=[Load.SEQUENTIAL],
            formats=[answer_format],
            alternatives=ALTERNATIVES,
            kind=PINNED_KIND,
        )
    return written


def main() -> None:
    """Parse the command line and run the chosen arm."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "arm",
        choices=["busy", "pinned"],
        help="the busy server under the constant load, or the pinned server",
    )
    parser.add_argument(
        "edges", type=Path, nargs="*", help="edge files (default: every edge of the frozen corpus)"
    )
    parser.add_argument(
        "--replays", type=int, default=BUSY_REPLAYS, help="busy arm: first-stage replays (default 50)"
    )
    parser.add_argument(
        "--top-up", type=int, default=BUSY_TOP_UP, help="busy arm: second-stage replays (default 150)"
    )
    parser.add_argument(
        "--pinned-reasoning",
        type=int,
        default=PINNED_REPLAYS[AnswerFormat.REASONING],
        help="pinned arm: reasoning replays (default 3)",
    )
    parser.add_argument(
        "--pinned-verdict-first",
        type=int,
        default=PINNED_REPLAYS[AnswerFormat.VERDICT_FIRST],
        help="pinned arm: verdict-first replays (default 1)",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=CALIBRATION_DATA_DIR, help="folder for the records"
    )
    parser.add_argument("--run-log", type=Path, default=RUN_LOG_PATH, help="run log to append to")
    arguments = parser.parse_args()

    edge_paths = arguments.edges
    if not edge_paths:
        edge_paths = frozen_edge_paths()
    arguments.output_dir.mkdir(parents=True, exist_ok=True)
    if arguments.arm == "busy":
        written = run_busy(
            edge_paths, arguments.output_dir, arguments.run_log, arguments.replays, arguments.top_up
        )
    else:
        replays = {
            AnswerFormat.REASONING: arguments.pinned_reasoning,
            AnswerFormat.VERDICT_FIRST: arguments.pinned_verdict_first,
        }
        written = run_pinned(edge_paths, arguments.output_dir, arguments.run_log, replays)
    print(f"wrote {len(written)} records files; logged every run in {arguments.run_log}")


if __name__ == "__main__":
    main()
