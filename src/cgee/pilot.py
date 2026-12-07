"""Run the reproduction pilot: replay pilot edges under server loads and answer formats.

Run from the repository root, with the temporary pilot server reachable at the manifest's endpoint
(through an SSH tunnel, as docs/usage.md describes):

    uv run python -m cgee.pilot screen corpus/pilot/*.json corpus/smoke/tests-pass.json
    uv run python -m cgee.pilot run corpus/pilot/*.json corpus/smoke/tests-pass.json
    uv run python -m cgee.pilot check-streaming corpus/pilot/moderate-build-warnings.json

`screen` calls each edge once per answer format, one request at a time, and prints the probability
of "yes" with the closeness class it puts the edge in. `run` replays each edge 30 times in every
combination of load and answer format. Each combination for one edge is a cell, and each cell is one
run: one records file of pilot records, and one started and one finished entry in the run log.
`check-streaming` asks each edge once with streaming and once without, on a quiet server, and
reports whether the two answers are identical.

The loads:

- sequential: the replay's request is the only one on the server.
- mixed: while the replay's request runs, background requests of random length are kept in flight,
  so the server batches the replay's request together with others.
- varied: background traffic with random pauses runs for the whole cell, and replays are sent at
  random moments, so the number of requests running rises and falls.
- high: as varied, but 10 of the 15 background workers never pause, so 10 to 15 requests are
  running. Each replay's answer is streamed, and its record holds a timeline of the answer.
"""

import argparse
import math
import random
import re
import threading
import time
import zlib
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

import yaml
from pydantic import BaseModel

from cgee.replay import ask_server, edge_prompt, load_edge, new_run_id, snapshot_hash, started_entry
from cgee.run_log import RUN_LOG_PATH, record_run
from cgee.schemas import TIMELINE_LOADS, AnswerFormat, BackgroundSpan, Load, PilotRecord, RunMetadata
from cgee.serving import (
    MANIFEST_PATH,
    REPOSITORY_ROOT,
    ServerSettings,
    assemble_stream,
    build_chat_request,
    load_server_settings,
    send_chat_request,
    send_streaming_request,
    stream_usage,
)

PILOT_MANIFEST_PATH = "configs/pilot_server.yaml"

# Where pilot records go, relative to the repository root.
PILOT_DATA_DIR = Path("data/pilot")
SCREENING_DATA_DIR = PILOT_DATA_DIR / "screening"

# The question for the reasoning format. The fixed last line lets the verdict token be found in the answer.
# The start shared by the reasoning and verdict-first questions.
QUESTION_TEMPLATE = (
    "You are routing a coding pipeline.\n"
    "Condition: {condition}\n"
    "Pipeline state:\n"
    "{snapshot}\n"
    "Does the condition hold for this state? "
)
REASONING_PROMPT_TEMPLATE = QUESTION_TEMPLATE + (
    "Explain your reasoning in a few short sentences. "
    "Then end with a line that says exactly 'Final answer: yes' or 'Final answer: no', in plain text."
)
VERDICT_FIRST_PROMPT_TEMPLATE = QUESTION_TEMPLATE + (
    "Start your reply with exactly one word, yes or no, on its own line. "
    "Then explain your reasoning in a short paragraph, in plain text."
)
VERDICT_MARKER = "Final answer:"

# Output-token limits for each answer format.
MAX_TOKENS = {AnswerFormat.ONE_WORD: 1, AnswerFormat.REASONING: 512, AnswerFormat.VERDICT_FIRST: 512}

# The answer formats of the first pilot, which screening, the streaming check and `run` use unless
# told otherwise.
ORIGINAL_FORMATS = [AnswerFormat.ONE_WORD, AnswerFormat.REASONING]

# How many alternatives to ask for at each output token: the server's maximum, so that the
# probability of "yes" can be summed over every spelling of it among the alternatives.
TOP_LOGPROBS = 20

# The mixed load: how many background requests are kept in flight, and the ranges their prompt
# length (in words) and output length (in tokens) are drawn from. At least 64 output tokens keeps
# each one running for a while after its first output, so it is still in flight when the replay is sent.
BACKGROUND_REQUESTS = 15
# The varied and high loads: a background worker that pauses waits a random idle gap in this range
# (seconds) before each request, and each replay is sent after a random gap in the second range from
# the previous answer.
IDLE_GAP_S = (0.0, 3.0)
REPLAY_GAP_S = (0.5, 3.0)
# The high load: how many of the background workers send without pausing. The rest pause. Under
# the constant load, all of them send without pausing.
HIGH_STEADY_WORKERS = 10
# How long to wait for every worker's first background request to start producing output.
FILLER_START_TIMEOUT_S = 300
FILLER_WORDS = (80, 2000)
FILLER_OUTPUT_TOKENS = (64, 512)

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

# The loads `run` uses unless told otherwise: those of the first pilot.
DEFAULT_LOADS = [Load.SEQUENTIAL, Load.MIXED]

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
    if answer_format == AnswerFormat.VERDICT_FIRST:
        return VERDICT_FIRST_PROMPT_TEMPLATE.format(condition=edge["condition"], snapshot=edge["snapshot"])
    return REASONING_PROMPT_TEMPLATE.format(condition=edge["condition"], snapshot=edge["snapshot"])


def answer_tokens(response: dict) -> list[dict]:
    """Return the per-token entries of the answer: each token with its logprob and top alternatives."""
    return response["choices"][0]["logprobs"]["content"]


# A word: a run of letters. Used to read the verdict whatever spaces or punctuation surround it.
WORD = re.compile(r"[A-Za-z]+")


def find_verdict(tokens: list[str], answer_format: AnswerFormat) -> tuple[bool | None, int | None]:
    """Return the verdict (True for yes, False for no) and the index of the token that holds it.

    For a one-word or verdict-first answer the verdict is the answer's first word. For a reasoning
    answer it is the first word after the last "Final answer:". Reading the word from the text,
    rather than taking a whole token, keeps the verdict when the tokenizer joins it to its
    neighbours, as in ": yes" or "yes.". The verdict token is the token that holds the word's first
    letter. When there is no such word, or it is neither yes nor no, the answer has no verdict and
    both values are None.
    """
    text = "".join(tokens)
    search_from = 0
    if answer_format == AnswerFormat.REASONING:
        marker_start = text.rfind(VERDICT_MARKER)
        if marker_start == -1:
            return None, None
        search_from = marker_start + len(VERDICT_MARKER)

    match = WORD.search(text, search_from)
    if match is None:
        return None, None
    word = match.group().lower()
    if word == "yes":
        verdict = True
    elif word == "no":
        verdict = False
    else:
        return None, None

    token_end = 0
    for position, token in enumerate(tokens):
        token_end += len(token)
        if token_end > match.start():
            return verdict, position
    return None, None


def letters_only(text: str) -> str:
    """Return the text's letters, lowercased, with everything else removed."""
    letters = []
    for character in text:
        if character.isalpha():
            letters.append(character.lower())
    return "".join(letters)


def spelled_probability(options: list[tuple[str, float]], word: str) -> float:
    """Return the probability of a word among (token, logprob) options, summed over its spellings.

    An option counts when its letters alone spell the word, so for "yes" the tokens "yes", " Yes",
    ": yes" and "yes." all count, and "yesterday" does not.
    """
    total = 0.0
    for token, logprob in options:
        if letters_only(token) == word:
            total += math.exp(logprob)
    return total


def word_probability(token_entry: dict, word: str) -> float:
    """Return the probability of a word at one position of a server response, summed over its spellings."""
    options = []
    for option in token_entry["top_logprobs"]:
        options.append((option["token"], option["logprob"]))
    return spelled_probability(options, word)


def yes_probability(token_entry: dict) -> float:
    """Return the probability of "yes" at one position, summed over its spellings among the alternatives."""
    return word_probability(token_entry, "yes")


def answer_fields(
    response: dict,
    answer_format: AnswerFormat,
    latency_ms: float,
    background_requests: int,
    token_times_ms: list[float] | None = None,
    background_timeline: list[BackgroundSpan] | None = None,
    alternatives: int = 0,
) -> dict:
    """Return the fields every recorded answer has: the answer, its verdict, its cost and the load it met.

    `alternatives` is how many of the most likely tokens to keep at each answer token; 0 keeps none.
    """
    entries = answer_tokens(response)
    tokens = []
    for entry in entries:
        tokens.append(entry["token"])

    verdict, verdict_position = find_verdict(tokens, answer_format)
    probability = None
    no_probability = None
    if verdict_position is not None:
        probability = yes_probability(entries[verdict_position])
        no_probability = word_probability(entries[verdict_position], "no")

    token_alternatives = None
    if alternatives > 0:
        token_alternatives = []
        for entry in entries:
            kept = []
            # The server lists the alternatives most likely first.
            for alternative in entry["top_logprobs"][:alternatives]:
                kept.append({"token": alternative["token"], "logprob": alternative["logprob"]})
            token_alternatives.append(kept)

    choice = response["choices"][0]
    usage = response["usage"]
    return {
        "max_tokens": MAX_TOKENS[answer_format],
        "answer_text": choice["message"]["content"],
        "answer_tokens": tokens,
        "finish_reason": choice["finish_reason"],
        "verdict": verdict,
        "verdict_position": verdict_position,
        "yes_probability": probability,
        "no_probability": no_probability,
        "background_requests": background_requests,
        "prompt_tokens": usage["prompt_tokens"],
        "completion_tokens": usage["completion_tokens"],
        "latency_ms": latency_ms,
        "token_times_ms": token_times_ms,
        "background_timeline": background_timeline,
        "token_alternatives": token_alternatives,
    }


def manifest_for_load(load: Load) -> str:
    """Return the manifest of the server a load runs on: the pinned one when sequential, else the pilot's."""
    if load == Load.SEQUENTIAL:
        return MANIFEST_PATH
    return PILOT_MANIFEST_PATH


def run_metadata(settings: ServerSettings, manifest_path: str) -> RunMetadata:
    """Return what a record was made under: the model, the server manifest and the request settings."""
    return RunMetadata(
        model=settings.model_repository,
        model_revision=settings.model_revision,
        serving_manifest=manifest_path,
        batch_size=settings.batch_size,
        seed=settings.seed,
        temperature=settings.request_settings["temperature"],
    )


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
    token_times_ms: list[float] | None = None,
    background_timeline: list[BackgroundSpan] | None = None,
    recorded_at: datetime | None = None,
    alternatives: int = 0,
) -> PilotRecord:
    """Turn one server response into a validated pilot record, with its timeline when there is one.

    `recorded_at` is when the replay finished. It defaults to now, for a record built as soon as its
    answer arrives. `alternatives` is how many of the most likely tokens to keep at each answer
    token; 0 keeps none.
    """
    if recorded_at is None:
        recorded_at = datetime.now(timezone.utc)
    record = {
        "run_id": run_id,
        "edge_id": edge["edge_id"],
        "replay_index": replay_index,
        "recorded_at": recorded_at,
        "load": load,
        "answer_format": answer_format,
        "condition": edge["condition"],
        "snapshot_hash": snapshot_hash(edge["snapshot"]),
        "run": run_metadata(settings, PILOT_MANIFEST_PATH),
    }
    record.update(
        answer_fields(
            response,
            answer_format,
            latency_ms,
            background_requests,
            token_times_ms,
            background_timeline,
            alternatives,
        )
    )
    return PilotRecord.model_validate(record)


class RecordKind:
    """What a cell runner needs to know about the records it writes.

    The pilot and the study run cells the same way, under the same loads, but they name their runs
    differently, read their server settings from different manifests, and write different records.
    """

    def __init__(
        self,
        name: str,
        tool: str,
        manifest_path: str,
        load_settings: Callable[[], ServerSettings],
        build_record: Callable[..., BaseModel],
        record_model: type[BaseModel],
    ) -> None:
        """Keep the run-name prefix, tool, manifest, settings loader, record builder and record model."""
        self.name = name
        self.tool = tool
        self.manifest_path = manifest_path
        self.load_settings = load_settings
        self.build_record = build_record
        self.record_model = record_model


PILOT_KIND = RecordKind(
    "pilot", "cgee.pilot", PILOT_MANIFEST_PATH, load_pilot_settings, build_pilot_record, PilotRecord
)


def record_verdict(record: BaseModel) -> bool | None:
    """Return a record's verdict: a pilot record's own, or a decision record's routing decision."""
    if isinstance(record, PilotRecord):
        return record.verdict
    return record.decision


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


class FillerTiming:
    """When one background request was sent, gave its first output and finished, on the monotonic clock.

    Once it has finished, it also holds the request's token counts, when the server reported them.
    """

    def __init__(self, ready: threading.Semaphore | None) -> None:
        """Start with no time known; `ready`, if given, is released when the first output arrives."""
        self.sent_at = None
        self.first_output_at = None
        self.finished_at = None
        self.prompt_tokens = None
        self.completion_tokens = None
        self.ready = ready

    def note_first_output(self) -> None:
        """Record when the first output arrived, and tell the replay if it is waiting for this request."""
        self.first_output_at = time.monotonic()
        if self.ready is not None:
            self.ready.release()
            self.ready = None

    def in_flight_at(self, moment: float) -> bool:
        """Return True when the request was running at that moment: output started, not finished."""
        if self.first_output_at is None or self.first_output_at > moment:
            return False
        return self.finished_at is None or self.finished_at > moment

    def on_server_between(self, start: float, end: float) -> bool:
        """Return True when the request was on the server at some moment between start and end."""
        if self.sent_at is None or self.sent_at >= end:
            return False
        return self.finished_at is None or self.finished_at > start

    def span(self, origin: float) -> BackgroundSpan:
        """Return the request's times in milliseconds after `origin`, with its token counts."""
        return BackgroundSpan(
            sent_ms=milliseconds_after(origin, self.sent_at),
            first_output_ms=milliseconds_after(origin, self.first_output_at),
            finished_ms=milliseconds_after(origin, self.finished_at),
            prompt_tokens=self.prompt_tokens,
            completion_tokens=self.completion_tokens,
        )


def milliseconds_after(origin: float, moment: float | None) -> float | None:
    """Return how many milliseconds a moment came after the origin, or None for an unknown moment."""
    if moment is None:
        return None
    return (moment - origin) * 1000


class BackgroundLoad:
    """Background requests that keep the server busy while a replay's request runs.

    There is one worker for each entry of `idle_gaps`. Each sends one filler request after another,
    with streaming on, until `stop` is called. Before each filler a worker waits an idle gap drawn
    from its own entry, a (shortest, longest) range in seconds, so the number of requests in flight
    rises and falls. A worker whose range is (0, 0) never pauses and keeps one request in flight.
    Each worker draws its fillers, and its gaps, from its own random generator, seeded by `seed` and
    the worker's number, so the sequence of lengths and gaps is the same whenever the pilot is run
    again.
    """

    def __init__(
        self, settings: ServerSettings, send_filler, seed: int, idle_gaps: list[tuple[float, float]]
    ) -> None:
        """Prepare the workers without starting them."""
        self.settings = settings
        self.send_filler = send_filler
        self.seed = seed
        self.idle_gaps = idle_gaps
        self.stopping = threading.Event()
        # Released once by each worker when its first filler's first output arrives.
        self.ready = threading.Semaphore(0)
        self.timings = []
        self.errors = []
        self.workers = []

    def start(self) -> None:
        """Start every worker."""
        for worker in range(len(self.idle_gaps)):
            thread = threading.Thread(target=self.keep_server_busy, args=(worker,))
            thread.start()
            self.workers.append(thread)

    def keep_server_busy(self, worker: int) -> None:
        """Send filler requests one after another, with any idle gaps, until the load is stopped."""
        generator = random.Random(self.seed * 1000 + worker)
        shortest_gap, longest_gap = self.idle_gaps[worker]
        # Only the worker's first filler announces that it is running.
        timing = FillerTiming(self.ready)
        while True:
            # The gap is drawn only when gaps are wanted, so that the fillers drawn with no gaps are
            # exactly those of the earlier mixed load.
            if longest_gap > 0:
                gap = generator.uniform(shortest_gap, longest_gap)
                # wait returns True when the load is stopped during the gap.
                if self.stopping.wait(gap):
                    return
            self.timings.append(timing)
            filler = filler_request(generator, self.settings)
            timing.sent_at = time.monotonic()
            try:
                chunks = self.send_filler(filler, self.settings.endpoint, timing.note_first_output)
            except Exception as error:
                self.errors.append(error)
                if timing.ready is not None:
                    # It never produced output: release a waiting replay so it can report the failure.
                    timing.ready.release()
                return
            timing.finished_at = time.monotonic()
            usage = None
            if chunks:
                usage = stream_usage(chunks)
            if usage is not None:
                timing.prompt_tokens = usage["prompt_tokens"]
                timing.completion_tokens = usage["completion_tokens"]
            if self.stopping.is_set():
                return
            timing = FillerTiming(None)

    def wait_until_running(self) -> None:
        """Wait until every worker's first filler has started producing output."""
        for _worker in range(len(self.idle_gaps)):
            if not self.ready.acquire(timeout=FILLER_START_TIMEOUT_S):
                raise RuntimeError(f"background requests gave no output within {FILLER_START_TIMEOUT_S} s")
        self.raise_if_failed()

    def in_flight_at(self, moment: float) -> int:
        """Return how many background requests were running at that moment."""
        return count_in_flight(self.timings, moment)

    def overlapping(self, start: float, end: float) -> list[FillerTiming]:
        """Return the timings of every background request on the server at some moment from start to end."""
        found = []
        # A copy, because the workers keep appending while this runs.
        for timing in list(self.timings):
            if timing.on_server_between(start, end):
                found.append(timing)
        return found

    def raise_if_failed(self) -> None:
        """Raise when any background request has failed, because the load was then not as intended."""
        if self.errors:
            raise RuntimeError(
                f"a background request failed, so the load was not as intended: {self.errors[0]}"
            )

    def stop(self) -> None:
        """Tell every worker to stop after its current request, and wait for them all."""
        self.stopping.set()
        for thread in self.workers:
            thread.join()


def ask_under_load(
    body: dict, settings: ServerSettings, ask, send_filler, replay_index: int
) -> tuple[dict, float, int]:
    """Send the replay's request under the mixed load: fresh background traffic for this replay alone.

    The replay's request is sent only once every worker's first filler has started producing output,
    so all of them are running on the server when it arrives. The traffic stops, and every filler
    finishes, before this returns.

    Returns the replay's response, its latency, and how many background requests were in flight
    when the replay's request was sent.
    """
    load = BackgroundLoad(settings, send_filler, replay_index, idle_gaps(Load.MIXED))
    load.start()
    try:
        load.wait_until_running()
        sent_at = time.monotonic()
        response, latency_ms = ask(body, settings.endpoint)
    finally:
        load.stop()
    load.raise_if_failed()
    return response, latency_ms, load.in_flight_at(sent_at)


def idle_gaps(load: Load) -> list[tuple[float, float]]:
    """Return each background worker's idle-gap range, in seconds, under a load with background traffic."""
    if load == Load.MIXED:
        return [(0.0, 0.0)] * BACKGROUND_REQUESTS
    if load == Load.VARIED:
        return [IDLE_GAP_S] * BACKGROUND_REQUESTS
    if load == Load.HIGH:
        return [(0.0, 0.0)] * HIGH_STEADY_WORKERS + [IDLE_GAP_S] * (BACKGROUND_REQUESTS - HIGH_STEADY_WORKERS)
    if load == Load.CONSTANT:
        return [(0.0, 0.0)] * BACKGROUND_REQUESTS
    raise ValueError(f"the {load.value} load has no background traffic")


def ask_server_streamed(body: dict, endpoint: str) -> tuple[dict, float, list[float]]:
    """Send one request with streaming, and return the response, its latency and each token's arrival.

    The response has the shape of one sent without streaming. The latency and each token's arrival
    time are in milliseconds after the request was sent.
    """
    started = time.monotonic()
    response, arrivals = assemble_stream(send_streaming_request(body, endpoint))
    latency_ms = (time.monotonic() - started) * 1000
    token_times_ms = []
    for arrived_at in arrivals:
        token_times_ms.append((arrived_at - started) * 1000)
    return response, latency_ms, token_times_ms


def cell_seed(edge_id: str, answer_format: AnswerFormat, first_replay: int = 0) -> int:
    """Return a seed for one cell's random draws that is the same on every run and every machine.

    Python's own hash of a string changes between runs, so the seed is a CRC-32 checksum instead.
    A later stage of a cell, whose first replay is not 0, gets a seed of its own, so that it does not
    repeat the first stage's background requests. The first stage keeps the seed earlier runs used.
    """
    text = f"{edge_id}/{answer_format.value}"
    if first_replay > 0:
        text += f"/{first_replay}"
    return zlib.crc32(text.encode("utf-8"))


def count_in_flight(timings: list[FillerTiming], moment: float) -> int:
    """Return how many background requests were running at that moment."""
    in_flight = 0
    for timing in timings:
        if timing.in_flight_at(moment):
            in_flight += 1
    return in_flight


def cell_key(records: list[BaseModel]) -> tuple[str, Load, AnswerFormat]:
    """Return the cell a run's records belong to: their edge, load and answer format."""
    first = records[0]
    return first.edge_id, first.load, first.answer_format


def completed_runs(
    output_dir: Path, record_model: type[BaseModel] = PilotRecord
) -> dict[tuple[str, Load, AnswerFormat, int], Path]:
    """Return the records file of every run already in the folder, by its cell and its first replay."""
    runs = {}
    for records_path in sorted(output_dir.glob("*.jsonl")):
        records = read_records(records_path, record_model)
        edge_id, load, answer_format = cell_key(records)
        runs[(edge_id, load, answer_format, records[0].replay_index)] = records_path
    return runs


def has_minority_answer(records: list[BaseModel]) -> bool:
    """Return True when the replays did not all give the same verdict, counting no verdict as one."""
    verdicts = set()
    for record in records:
        verdicts.add(record_verdict(record))
    return len(verdicts) > 1


def run_cell(
    edge_path: Path,
    load: Load,
    answer_format: AnswerFormat,
    replays: int,
    output_dir: Path,
    run_log: Path,
    ask=ask_server,
    send_filler=send_streaming_request,
    ask_streamed=ask_server_streamed,
    first_replay: int = 0,
    replay_gap: tuple[float, float] | None = None,
    alternatives: int = 0,
    kind: RecordKind = PILOT_KIND,
) -> Path:
    """Replay one edge under one load and one answer format, and return the records file's path.

    The run is logged, and its file written only if every replay succeeds, as `record_run` in
    cgee.run_log describes. `ask` sends one request and returns the response and its latency,
    `ask_streamed` does the same with streaming and also returns each token's arrival time, and
    `send_filler` sends one background request, so tests can pass stand-ins instead of a server.

    `first_replay` numbers the replays from that index, for a later stage of a cell. `replay_gap`
    is the (shortest, longest) gap in seconds before each replay under a load that runs for the
    whole cell, REPLAY_GAP_S when not given. `alternatives` is how many of the most likely tokens
    each record keeps at every answer token. `kind` says which server settings to use, how to name
    the run and which records to write: the pilot's unless given.
    """
    if replay_gap is None:
        replay_gap = REPLAY_GAP_S
    settings = kind.load_settings()
    edge = load_edge(edge_path)
    body = build_chat_request(
        pilot_prompt(edge, answer_format), settings, TOP_LOGPROBS, MAX_TOKENS[answer_format]
    )
    run_name = f"{kind.name}-{edge['edge_id']}-{answer_format.value}-{load.value}"
    if first_replay > 0:
        # A later stage of the cell is named by its first replay, so its run differs from the first stage's.
        run_name += f"-from-{first_replay}"
    run_id = new_run_id(run_name)
    output_path = output_dir / f"{run_id}.jsonl"
    started = started_entry(run_id, kind.tool, edge, edge_path, replays, output_path, kind.manifest_path)

    def add_record(
        records: list,
        replay_index: int,
        response: dict,
        latency_ms: float,
        background: int,
        token_times_ms: list[float] | None = None,
        background_timeline: list[BackgroundSpan] | None = None,
        recorded_at: datetime | None = None,
    ) -> None:
        """Turn one response into a record and append it."""
        record = kind.build_record(
            edge,
            response,
            replay_index,
            run_id,
            settings,
            latency_ms,
            load,
            answer_format,
            background,
            token_times_ms,
            background_timeline,
            recorded_at,
            alternatives,
        )
        records.append(record)

    def collect(records: list) -> None:
        """Run every replay of the cell under its load, appending each record as it arrives."""
        if load == Load.VARIED or load in TIMELINE_LOADS:
            collect_under_running_load(records)
            return
        for replay_index in range(first_replay, first_replay + replays):
            if load == Load.SEQUENTIAL:
                response, latency_ms = ask(body, settings.endpoint)
                background = 0
            else:
                response, latency_ms, background = ask_under_load(
                    body, settings, ask, send_filler, replay_index
                )
            add_record(records, replay_index, response, latency_ms, background)

    def collect_under_running_load(records: list) -> None:
        """Run the replays while one stream of background traffic runs for the whole cell.

        Under the high and constant loads, the replays start only once every worker's first filler is running,
        and each replay's answer is streamed and recorded with its timeline. Its record is built once
        the traffic has stopped: every background request has then finished, so the timeline holds
        each one's finish time and token counts, including those still running when the answer ended.
        """
        seed = cell_seed(edge["edge_id"], answer_format, first_replay)
        replay_gaps = random.Random(seed)
        traffic = BackgroundLoad(settings, send_filler, seed, idle_gaps(load))
        # Streamed answers, each waiting for its timeline until the traffic stops.
        answered = []
        traffic.start()
        try:
            if load in TIMELINE_LOADS:
                traffic.wait_until_running()
            for replay_index in range(first_replay, first_replay + replays):
                time.sleep(replay_gaps.uniform(replay_gap[0], replay_gap[1]))
                traffic.raise_if_failed()
                sent_at = time.monotonic()
                background = traffic.in_flight_at(sent_at)
                if load in TIMELINE_LOADS:
                    response, latency_ms, token_times_ms = ask_streamed(body, settings.endpoint)
                    answered.append(
                        {
                            "replay_index": replay_index,
                            "response": response,
                            "latency_ms": latency_ms,
                            "background": background,
                            "token_times_ms": token_times_ms,
                            "sent_at": sent_at,
                            "overlapping": traffic.overlapping(sent_at, sent_at + latency_ms / 1000),
                            "recorded_at": datetime.now(timezone.utc),
                        }
                    )
                else:
                    response, latency_ms = ask(body, settings.endpoint)
                    add_record(records, replay_index, response, latency_ms, background)
        finally:
            traffic.stop()
        traffic.raise_if_failed()

        for answer in answered:
            timeline = []
            for timing in answer["overlapping"]:
                timeline.append(timing.span(answer["sent_at"]))
            add_record(
                records,
                answer["replay_index"],
                answer["response"],
                answer["latency_ms"],
                answer["background"],
                answer["token_times_ms"],
                timeline,
                answer["recorded_at"],
            )

    return record_run(run_log, started, output_path, collect)


def closeness_class(probability: float) -> str | None:
    """Return the closeness class for a probability of "yes", or None when it falls between classes."""
    for name, lowest, highest in CLOSENESS_BANDS:
        if lowest <= probability <= highest:
            return name
    return None


def read_records(records_path: Path, record_model: type[BaseModel] = PilotRecord) -> list[BaseModel]:
    """Read and validate every record in one records file, as pilot records unless another model is given."""
    records = []
    for line in records_path.read_text(encoding="utf-8").splitlines():
        records.append(record_model.model_validate_json(line))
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
        for answer_format in ORIGINAL_FORMATS:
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


def check_streaming(
    edge_paths: list[Path], send=send_chat_request, send_streamed=send_streaming_request
) -> list[str]:
    """Ask each edge once without streaming and once with it, and return a line per edge and format.

    Streaming changes how an answer is delivered, not how it is computed, so on a quiet server the two
    answers must have the same tokens, the same logprobs and alternatives at every token, the same
    finish reason and the same token counts. Each line says whether they do, and how many distinct
    arrival times the streamed tokens had: one per token when each arrived in a chunk of its own.
    """
    settings = load_pilot_settings()
    lines = []
    for edge_path in edge_paths:
        edge = load_edge(edge_path)
        for answer_format in ORIGINAL_FORMATS:
            body = build_chat_request(
                pilot_prompt(edge, answer_format), settings, TOP_LOGPROBS, MAX_TOKENS[answer_format]
            )
            plain = send(body, settings.endpoint)
            streamed, arrivals = assemble_stream(send_streamed(body, settings.endpoint))
            plain_choice = plain["choices"][0]
            streamed_choice = streamed["choices"][0]
            identical = (
                plain_choice["logprobs"]["content"] == streamed_choice["logprobs"]["content"]
                and plain_choice["message"]["content"] == streamed_choice["message"]["content"]
                and plain_choice["finish_reason"] == streamed_choice["finish_reason"]
                and plain["usage"]["prompt_tokens"] == streamed["usage"]["prompt_tokens"]
                and plain["usage"]["completion_tokens"] == streamed["usage"]["completion_tokens"]
            )
            verdict = "identical" if identical else "DIFFERENT"
            tokens = len(plain_choice["logprobs"]["content"])
            lines.append(
                f"{edge['edge_id']}/{answer_format.value}: {tokens} tokens, {verdict}, "
                f"{len(set(arrivals))} distinct arrival times"
            )
    return lines


def run_cells(
    edge_paths: list[Path],
    replays: int,
    output_dir: Path,
    run_log: Path,
    ask=ask_server,
    send_filler=send_streaming_request,
    loads: list[Load] = DEFAULT_LOADS,
    ask_streamed=ask_server_streamed,
    formats: list[AnswerFormat] | None = None,
    replay_gap: tuple[float, float] | None = None,
    alternatives: int = 0,
    top_up: int = 0,
    kind: RecordKind = PILOT_KIND,
    always_top_up: tuple[str, ...] = (),
) -> list[Path]:
    """Run every cell under the given loads and formats that has no records file yet.

    Returns the records files written, in order. `formats` defaults to the first pilot's two formats.

    With `top_up` above 0 a cell runs in two stages: `replays` replays, then `top_up` more, numbered
    on from there, only when the first stage holds a minority answer or the edge is named in
    `always_top_up`. Each stage is its own run. `kind` says which records the cells write: the
    pilot's unless given.

    A stage that already has a records file is skipped, so after a failure the same command runs the
    failed stage again and continues with the rest, without running any completed stage twice.
    """
    if formats is None:
        formats = ORIGINAL_FORMATS
    done = completed_runs(output_dir, kind.record_model)
    written = []

    def run_stage(edge_path: Path, load: Load, answer_format: AnswerFormat, count: int, first: int) -> Path:
        """Run one stage of one cell, report how long it took, and return its records file."""
        started = time.perf_counter()
        records_path = run_cell(
            edge_path,
            load,
            answer_format,
            count,
            output_dir,
            run_log,
            ask,
            send_filler,
            ask_streamed,
            first,
            replay_gap,
            alternatives,
            kind,
        )
        minutes = (time.perf_counter() - started) / 60
        print(f"wrote {records_path} ({minutes:.1f} min)")
        written.append(records_path)
        return records_path

    for edge_path in edge_paths:
        edge_id = load_edge(edge_path)["edge_id"]
        for answer_format in formats:
            for load in loads:
                cell = f"{edge_id}/{answer_format.value}/{load.value}"
                first_stage = done.get((edge_id, load, answer_format, 0))
                if first_stage is None:
                    first_stage = run_stage(edge_path, load, answer_format, replays, 0)
                else:
                    print(f"skipping {cell}: it already has a records file")
                if top_up == 0:
                    continue
                if (edge_id, load, answer_format, replays) in done:
                    print(f"skipping {cell} from replay {replays}: it already has a records file")
                elif edge_id in always_top_up or has_minority_answer(
                    read_records(first_stage, kind.record_model)
                ):
                    run_stage(edge_path, load, answer_format, top_up, replays)
                else:
                    print(f"{cell} gave one verdict in all {replays} replays, so it stops there")
    return written


def pair_of_numbers(text: str) -> tuple[float, float]:
    """Read two comma-separated numbers, such as "0,1", as a (shortest, longest) range."""
    shortest, longest = text.split(",")
    return float(shortest), float(longest)


def main() -> None:
    """Parse the command line and screen the edges or run the pilot."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "command",
        choices=["screen", "run", "check-streaming"],
        help="screen the edges, run the pilot, or check that streaming leaves answers unchanged",
    )
    parser.add_argument("edges", type=Path, nargs="+", help="pilot edge files")
    parser.add_argument(
        "--replays", type=int, default=REPLAYS_PER_CELL, help="replays per cell for run (default 30)"
    )
    parser.add_argument("--run-log", type=Path, default=RUN_LOG_PATH, help="run log to append to")
    parser.add_argument(
        "--loads",
        default=",".join(load.value for load in DEFAULT_LOADS),
        help="comma-separated loads for run (default sequential,mixed; follow-ups: varied, high, constant)",
    )
    parser.add_argument(
        "--formats",
        default=",".join(answer_format.value for answer_format in ORIGINAL_FORMATS),
        help="comma-separated answer formats for run (default one_word,reasoning; also verdict_first)",
    )
    parser.add_argument(
        "--replay-gap",
        type=pair_of_numbers,
        default=REPLAY_GAP_S,
        help="shortest,longest gap in seconds before each replay under a whole-cell load (default 0.5,3)",
    )
    parser.add_argument(
        "--alternatives",
        type=int,
        default=0,
        help="most likely tokens to keep at each answer token (default 0, none)",
    )
    parser.add_argument(
        "--top-up",
        type=int,
        default=0,
        help="replays to add to a cell whose first --replays hold a minority answer (default 0, none)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PILOT_DATA_DIR,
        help="folder for run's records (default data/pilot)",
    )
    arguments = parser.parse_args()
    loads = []
    for name in arguments.loads.split(","):
        loads.append(Load(name.strip()))
    formats = []
    for name in arguments.formats.split(","):
        formats.append(AnswerFormat(name.strip()))

    if arguments.command == "check-streaming":
        for line in check_streaming(arguments.edges):
            print(line)
        return
    if arguments.command == "screen":
        for line in screen(arguments.edges, SCREENING_DATA_DIR, arguments.run_log):
            print(line)
    else:
        run_cells(
            arguments.edges,
            arguments.replays,
            arguments.output_dir,
            arguments.run_log,
            loads=loads,
            formats=formats,
            replay_gap=arguments.replay_gap,
            alternatives=arguments.alternatives,
            top_up=arguments.top_up,
        )
    print(f"logged every run in {arguments.run_log}")


if __name__ == "__main__":
    main()
