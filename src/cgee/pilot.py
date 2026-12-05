"""Run the reproduction pilot: replay pilot edges under two server loads and two answer formats.

Run from the repository root, with the temporary pilot server reachable at the manifest's endpoint
(through an SSH tunnel, as docs/usage.md describes):

    uv run python -m cgee.pilot screen corpus/pilot/*.json corpus/smoke/tests-pass.json
    uv run python -m cgee.pilot run corpus/pilot/*.json corpus/smoke/tests-pass.json

`screen` calls each edge once per answer format, one request at a time, and prints the probability
of "yes" with the closeness class it puts the edge in. `run` replays each edge 30 times in every
combination of load and answer format. Each combination for one edge is a cell, and each cell is one
run: one records file of pilot records, and one started and one finished entry in the run log.

The two loads:

- sequential: the replay's request is the only one on the server.
- mixed: while the replay's request runs, background requests of random length are kept in flight,
  so the server batches the replay's request together with others.
"""

import argparse
import math
import random
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

from cgee.replay import ask_server, edge_prompt, load_edge, new_run_id, snapshot_hash, started_entry
from cgee.run_log import RUN_LOG_PATH, record_run
from cgee.schemas import AnswerFormat, Load, PilotRecord, RunMetadata
from cgee.serving import (
    MANIFEST_PATH,
    REPOSITORY_ROOT,
    ServerSettings,
    build_chat_request,
    load_server_settings,
)

PILOT_MANIFEST_PATH = "configs/pilot_server.yaml"

# Where pilot records go, relative to the repository root.
PILOT_DATA_DIR = Path("data/pilot")
SCREENING_DATA_DIR = PILOT_DATA_DIR / "screening"

# The question for the reasoning format. The fixed last line lets the verdict token be found in the answer.
REASONING_PROMPT_TEMPLATE = (
    "You are routing a coding pipeline.\n"
    "Condition: {condition}\n"
    "Pipeline state:\n"
    "{snapshot}\n"
    "Does the condition hold for this state? Explain your reasoning in a few short sentences. "
    "Then end with a line that says exactly 'Final answer: yes' or 'Final answer: no', in plain text."
)
VERDICT_MARKER = "Final answer:"

# Output-token limits for each answer format.
MAX_TOKENS = {AnswerFormat.ONE_WORD: 1, AnswerFormat.REASONING: 512}

# How many alternatives to ask for at each output token: the server's maximum, so that the
# probability of "yes" can be summed over every spelling of it among the alternatives.
TOP_LOGPROBS = 20

# The mixed load: how many background requests are kept in flight, and the ranges their prompt
# length (in words) and output length (in tokens) are drawn from.
BACKGROUND_REQUESTS = 15
FILLER_WORDS = (80, 2000)
FILLER_OUTPUT_TOKENS = (1, 512)

# Words that background prompts are built from. Each prompt starts with a random request number, so
# that no two share a prefix and the server cannot reuse one prompt's cached work for another.
FILLER_TEXT = (
    "build step finished with exit code zero and the cache was restored from the previous run while "
    "the linter reported two warnings about unused imports in the payment module and the deploy job "
    "waited for the integration tests to complete before promoting the image to the staging cluster"
).split()

# Closeness classes, by the probability of "yes" from screening: (class, lowest, highest).
CLOSENESS_BANDS = [
    ("close", 0.4, 0.6),
    ("moderate", 0.6, 0.9),
    ("moderate", 0.1, 0.4),
    ("clear", 0.95, 1.0),
    ("clear", 0.0, 0.05),
]

# Default replays per cell.
REPLAYS_PER_CELL = 30


def load_pilot_settings(root: Path = REPOSITORY_ROOT) -> ServerSettings:
    """Return the pinned server settings with the pilot manifest's changes applied.

    The only change the pilot makes is the batch limit, so the settings' batch size becomes the
    pilot server's limit. The pilot manifest must build on the pinned environment manifest.
    """
    manifest = yaml.safe_load((root / PILOT_MANIFEST_PATH).read_text(encoding="utf-8"))
    if manifest["base_manifest"] != MANIFEST_PATH:
        raise ValueError(f"{PILOT_MANIFEST_PATH} must build on {MANIFEST_PATH}")
    batch_limit = manifest["extra_server_flags"]["--max-num-seqs"]
    return load_server_settings(root).model_copy(update={"batch_size": batch_limit})


def pilot_prompt(edge: dict, answer_format: AnswerFormat) -> str:
    """Return the question for one edge in one answer format."""
    if answer_format == AnswerFormat.ONE_WORD:
        return edge_prompt(edge)
    return REASONING_PROMPT_TEMPLATE.format(condition=edge["condition"], snapshot=edge["snapshot"])


def answer_tokens(response: dict) -> list[dict]:
    """Return the per-token entries of the answer: each token with its logprob and top alternatives."""
    return response["choices"][0]["logprobs"]["content"]


def has_letter(text: str) -> bool:
    """Return True when the text contains at least one letter."""
    for character in text:
        if character.isalpha():
            return True
    return False


def find_verdict_position(tokens: list[str], answer_format: AnswerFormat) -> int | None:
    """Return the index of the verdict token, or None when the answer has no verdict.

    For a one-word answer the verdict is the first token. For a reasoning answer it is the first
    token after the last "Final answer:" that contains a letter, so that spaces or markup between
    the marker and the word are skipped. The token found must still be yes or no to count.
    """
    if answer_format == AnswerFormat.ONE_WORD:
        if tokens:
            return 0
        return None

    text = "".join(tokens)
    marker_start = text.rfind(VERDICT_MARKER)
    if marker_start == -1:
        return None
    marker_end = marker_start + len(VERDICT_MARKER)

    # Walk the tokens, tracking where each starts in the text, to the first one after the marker.
    token_start = 0
    for position, token in enumerate(tokens):
        if token_start >= marker_end and has_letter(token):
            return position
        token_start += len(token)
    return None


def verdict_from_token(token: str) -> bool | None:
    """Return True for yes, False for no, and None for any other word."""
    answer = token.strip().lower()
    if answer == "yes":
        return True
    if answer == "no":
        return False
    return None


def yes_probability(token_entry: dict) -> float:
    """Return the probability of "yes" at one position, summed over its spellings among the alternatives."""
    total = 0.0
    for option in token_entry["top_logprobs"]:
        if option["token"].strip().lower() == "yes":
            total += math.exp(option["logprob"])
    return total


def build_pilot_record(
    edge: dict,
    response: dict,
    replay_index: int,
    run_id: str,
    settings: ServerSettings,
    latency_ms: float,
    load: Load,
    answer_format: AnswerFormat,
    background_requests: int,
) -> PilotRecord:
    """Turn one server response into a validated pilot record."""
    entries = answer_tokens(response)
    tokens = []
    for entry in entries:
        tokens.append(entry["token"])

    verdict = None
    verdict_position = None
    probability = None
    position = find_verdict_position(tokens, answer_format)
    if position is not None:
        verdict = verdict_from_token(tokens[position])
    # A verdict position whose token is neither yes nor no is no verdict at all.
    if verdict is not None:
        verdict_position = position
        probability = yes_probability(entries[position])

    choice = response["choices"][0]
    usage = response["usage"]
    record = {
        "run_id": run_id,
        "edge_id": edge["edge_id"],
        "replay_index": replay_index,
        "recorded_at": datetime.now(timezone.utc),
        "load": load,
        "answer_format": answer_format,
        "condition": edge["condition"],
        "snapshot_hash": snapshot_hash(edge["snapshot"]),
        "max_tokens": MAX_TOKENS[answer_format],
        "answer_text": choice["message"]["content"],
        "answer_tokens": tokens,
        "finish_reason": choice["finish_reason"],
        "verdict": verdict,
        "verdict_position": verdict_position,
        "yes_probability": probability,
        "background_requests": background_requests,
        "prompt_tokens": usage["prompt_tokens"],
        "completion_tokens": usage["completion_tokens"],
        "latency_ms": latency_ms,
        "run": RunMetadata(
            model=settings.model_repository,
            model_revision=settings.model_revision,
            serving_manifest=PILOT_MANIFEST_PATH,
            batch_size=settings.batch_size,
            seed=settings.seed,
            temperature=settings.request_settings["temperature"],
        ),
    }
    return PilotRecord.model_validate(record)


def filler_request(generator: random.Random, settings: ServerSettings) -> dict:
    """Return one background request with a random prompt length and a random output length."""
    word_count = generator.randint(FILLER_WORDS[0], FILLER_WORDS[1])
    words = []
    for index in range(word_count):
        words.append(FILLER_TEXT[index % len(FILLER_TEXT)])
    request_number = generator.randint(0, 10**9)
    prompt = f"Request {request_number}. Summarize this build log.\n" + " ".join(words)
    output_tokens = generator.randint(FILLER_OUTPUT_TOKENS[0], FILLER_OUTPUT_TOKENS[1])
    return build_chat_request(prompt, settings, top_logprobs=1, max_tokens=output_tokens)


def ask_under_load(body: dict, settings: ServerSettings, ask, replay_index: int) -> tuple[dict, float, int]:
    """Send the replay's request while background requests keep the server busy.

    Each of the background workers sends one filler request after another until the replay's
    request returns. All workers have sent their first request before the replay's request is sent,
    so the server is busy from the start. Each worker draws its fillers from its own random
    generator, seeded by the replay index and the worker's number, so the sequence of filler
    lengths is the same whenever the pilot is run again.

    Returns the replay's response, its latency, and how many background requests were started. A
    background request that fails is raised after the replay's request returns, because the replay
    did not then run under the intended load.
    """
    stop = threading.Event()
    # The main thread and every worker wait here, so the replay's request goes out last.
    all_started = threading.Barrier(BACKGROUND_REQUESTS + 1)
    started_counts = [0] * BACKGROUND_REQUESTS
    errors = []

    def keep_server_busy(worker: int) -> None:
        """Send filler requests one after another until the replay's request has returned."""
        generator = random.Random(replay_index * 1000 + worker)
        first = True
        while first or not stop.is_set():
            filler = filler_request(generator, settings)
            started_counts[worker] += 1
            if first:
                all_started.wait()
                first = False
            try:
                ask(filler, settings.endpoint)
            except Exception as error:
                errors.append(error)
                return

    workers = []
    for worker in range(BACKGROUND_REQUESTS):
        thread = threading.Thread(target=keep_server_busy, args=(worker,))
        thread.start()
        workers.append(thread)
    all_started.wait()
    try:
        response, latency_ms = ask(body, settings.endpoint)
    finally:
        stop.set()
        for thread in workers:
            thread.join()
    if errors:
        raise RuntimeError(f"a background request failed, so the load was not as intended: {errors[0]}")
    return response, latency_ms, sum(started_counts)


def run_cell(
    edge_path: Path,
    load: Load,
    answer_format: AnswerFormat,
    replays: int,
    output_dir: Path,
    run_log: Path,
    ask=ask_server,
) -> Path:
    """Replay one edge under one load and one answer format, and return the records file's path.

    The run is logged, and its file written only if every replay succeeds, as `record_run` in
    cgee.run_log describes. `ask` sends one request and returns the response and its latency, so
    tests can pass a stand-in instead of a server.
    """
    settings = load_pilot_settings()
    edge = load_edge(edge_path)
    body = build_chat_request(
        pilot_prompt(edge, answer_format), settings, TOP_LOGPROBS, MAX_TOKENS[answer_format]
    )
    run_id = new_run_id(f"pilot-{edge['edge_id']}-{answer_format.value}-{load.value}")
    output_path = output_dir / f"{run_id}.jsonl"
    started = started_entry(run_id, "cgee.pilot", edge, edge_path, replays, output_path, PILOT_MANIFEST_PATH)

    def collect(records: list) -> None:
        """Run every replay of the cell, appending each record as it arrives."""
        for replay_index in range(replays):
            if load == Load.SEQUENTIAL:
                response, latency_ms = ask(body, settings.endpoint)
                background = 0
            else:
                response, latency_ms, background = ask_under_load(body, settings, ask, replay_index)
            record = build_pilot_record(
                edge, response, replay_index, run_id, settings, latency_ms, load, answer_format, background
            )
            records.append(record)

    return record_run(run_log, started, output_path, collect)


def closeness_class(probability: float) -> str | None:
    """Return the closeness class for a probability of "yes", or None when it falls between classes."""
    for name, lowest, highest in CLOSENESS_BANDS:
        if lowest <= probability <= highest:
            return name
    return None


def read_records(records_path: Path) -> list[PilotRecord]:
    """Read and validate every pilot record in one records file."""
    records = []
    for line in records_path.read_text(encoding="utf-8").splitlines():
        records.append(PilotRecord.model_validate_json(line))
    return records


def describe_probability(record: PilotRecord) -> str:
    """Return a record's probability of "yes" for printing, or a note that it gave no verdict."""
    if record.yes_probability is None:
        return f"no verdict (finish reason {record.finish_reason})"
    return f"{record.yes_probability:.4f}"


def screen(edge_paths: list[Path], output_dir: Path, run_log: Path, ask=ask_server) -> list[str]:
    """Call each edge once per answer format, one request at a time, and return a line per edge.

    Each line gives the edge, its probability of "yes" in each format, and the closeness class the
    one-word probability puts it in.
    """
    lines = []
    for edge_path in edge_paths:
        probabilities = {}
        for answer_format in AnswerFormat:
            records_path = run_cell(edge_path, Load.SEQUENTIAL, answer_format, 1, output_dir, run_log, ask)
            probabilities[answer_format] = read_records(records_path)[0]
        one_word = probabilities[AnswerFormat.ONE_WORD]
        closeness = None
        if one_word.yes_probability is not None:
            closeness = closeness_class(one_word.yes_probability)
        lines.append(
            f"{one_word.edge_id}: one_word {describe_probability(one_word)}, "
            f"reasoning {describe_probability(probabilities[AnswerFormat.REASONING])}, "
            f"class {closeness or 'unclassified'}"
        )
    return lines


def run_pilot(
    edge_paths: list[Path], replays: int, output_dir: Path, run_log: Path, ask=ask_server
) -> list[Path]:
    """Run every cell of the pilot, edge by edge, and return the records files in the order written."""
    written = []
    for edge_path in edge_paths:
        for answer_format in AnswerFormat:
            for load in Load:
                started = time.perf_counter()
                records_path = run_cell(edge_path, load, answer_format, replays, output_dir, run_log, ask)
                minutes = (time.perf_counter() - started) / 60
                print(f"wrote {records_path} ({minutes:.1f} min)")
                written.append(records_path)
    return written


def main() -> None:
    """Parse the command line and screen the edges or run the pilot."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["screen", "run"], help="screen the edges, or run the pilot")
    parser.add_argument("edges", type=Path, nargs="+", help="pilot edge files")
    parser.add_argument(
        "--replays", type=int, default=REPLAYS_PER_CELL, help="replays per cell for run (default 30)"
    )
    parser.add_argument("--run-log", type=Path, default=RUN_LOG_PATH, help="run log to append to")
    arguments = parser.parse_args()

    if arguments.command == "screen":
        for line in screen(arguments.edges, SCREENING_DATA_DIR, arguments.run_log):
            print(line)
    else:
        run_pilot(arguments.edges, arguments.replays, PILOT_DATA_DIR, arguments.run_log)
    print(f"logged every run in {arguments.run_log}")


if __name__ == "__main__":
    main()
