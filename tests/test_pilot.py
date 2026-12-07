"""Tests for the pilot runner, using a recorded and a constructed server response and no network."""

import json
import math
import random
import time
from pathlib import Path

import jsonschema
import pytest
from pydantic import ValidationError
from stand_ins import (
    FILLER_PROMPT_TOKENS,
    SMOKE_EDGE,
    load_recorded_response,
    reasoning_response,
    recorded_ask,
    stream_chunks,
    streaming_fillers,
    timed_ask,
    timed_streamed_ask,
)

import cgee.pilot
from cgee.export_schemas import SCHEMA_DIRECTORY
from cgee.pilot import (
    BACKGROUND_REQUESTS,
    FILLER_OUTPUT_TOKENS,
    HIGH_STEADY_WORKERS,
    IDLE_GAP_S,
    ORIGINAL_FORMATS,
    VERDICT_MARKER,
    FillerTiming,
    build_pilot_record,
    cell_seed,
    check_streaming,
    closeness_class,
    count_in_flight,
    filler_request,
    find_verdict,
    has_minority_answer,
    idle_gaps,
    load_pilot_settings,
    pilot_prompt,
    read_records,
    run_cell,
    run_pilot,
    screen,
    yes_probability,
)
from cgee.replay import edge_prompt, load_edge
from cgee.schemas import AnswerFormat, Load, PilotRecord, RunFinished, RunStarted, RunStatus
from cgee.serving import assemble_stream, load_server_settings, read_stream

REASONING_TOKENS = ["The", " suite", " skipped", " one", " test", ".\n", "Final", " answer", ":", " no"]


def read_log(run_log: Path) -> list[dict]:
    """Return the run log's entries as dictionaries, in order."""
    entries = []
    for line in run_log.read_text(encoding="utf-8").splitlines():
        entries.append(json.loads(line))
    return entries


def test_pilot_settings_change_only_the_batch_limit() -> None:
    """The pilot server is the pinned server with a batch limit of 16 and nothing else changed."""
    pinned = load_server_settings()
    pilot = load_pilot_settings()
    assert pilot.batch_size == 16
    assert pilot.model_copy(update={"batch_size": pinned.batch_size}) == pinned


def test_one_word_prompt_is_the_replay_runners_question() -> None:
    """The one-word format asks exactly the question the replay runner asks."""
    edge = load_edge(SMOKE_EDGE)
    assert pilot_prompt(edge, AnswerFormat.ONE_WORD) == edge_prompt(edge)


def test_reasoning_prompt_asks_for_the_fixed_final_line() -> None:
    """The reasoning format includes the condition, the snapshot and the verdict marker."""
    edge = load_edge(SMOKE_EDGE)
    prompt = pilot_prompt(edge, AnswerFormat.REASONING)
    assert edge["condition"] in prompt
    assert edge["snapshot"] in prompt
    assert f"'{VERDICT_MARKER} yes'" in prompt


def test_verdict_is_the_first_word_after_the_last_marker() -> None:
    """The verdict is read after the last marker, skipping spaces and markup tokens."""
    tokens = [
        "Final",
        " answer",
        ":",
        " yes",
        " is",
        " wrong",
        ".\n",
        "**",
        "Final",
        " answer",
        ":**",
        " ",
        "no",
    ]
    assert find_verdict(tokens, AnswerFormat.REASONING) == (False, 12)


def test_verdict_joined_to_its_neighbours_is_still_read() -> None:
    """A verdict sharing a token with the colon, or with a full stop, is still found, at that token."""
    assert find_verdict(["Final", " answer", ": yes"], AnswerFormat.REASONING) == (True, 2)
    assert find_verdict(["Final", " answer", ":", " no."], AnswerFormat.REASONING) == (False, 3)


def test_answer_without_a_verdict_word_has_no_verdict() -> None:
    """An answer cut off before its final line, or ending with another word, has no verdict."""
    assert find_verdict(["The", " suite", " skipped", " one"], AnswerFormat.REASONING) == (None, None)
    assert find_verdict(["Final", " answer", ":"], AnswerFormat.REASONING) == (None, None)
    assert find_verdict(["Final", " answer", ":", " yesterday"], AnswerFormat.REASONING) == (None, None)


def test_one_word_verdict_is_the_first_word() -> None:
    """A one-word answer's verdict is its first word."""
    assert find_verdict(["yes"], AnswerFormat.ONE_WORD) == (True, 0)
    assert find_verdict(["No"], AnswerFormat.ONE_WORD) == (False, 0)


def test_yes_probability_sums_every_spelling_of_yes() -> None:
    """The probability of yes adds up "yes", " Yes" and ": yes", and ignores "yesterday" and "no"."""
    entry = {
        "top_logprobs": [
            {"token": "yes", "logprob": math.log(0.5)},
            {"token": " Yes", "logprob": math.log(0.15)},
            {"token": ": yes", "logprob": math.log(0.1)},
            {"token": "no", "logprob": math.log(0.2)},
            {"token": "yesterday", "logprob": math.log(0.05)},
        ]
    }
    assert yes_probability(entry) == pytest.approx(0.75)


def test_one_word_record_from_the_recorded_response() -> None:
    """The recorded one-word answer becomes a valid record whose P(yes) adds "yes", "Yes" and " yes"."""
    edge = load_edge(SMOKE_EDGE)
    record = build_pilot_record(
        edge,
        load_recorded_response(),
        0,
        "test",
        load_pilot_settings(),
        12.5,
        Load.SEQUENTIAL,
        AnswerFormat.ONE_WORD,
        0,
    )
    assert record.verdict is True
    assert record.verdict_position == 0
    assert record.yes_probability == pytest.approx(
        math.exp(-0.14964339137077332) + math.exp(-5.149643421173096) + math.exp(-8.649642944335938)
    )
    assert record.run.batch_size == 16
    assert record.run.serving_manifest == "configs/pilot_server.yaml"


def test_reasoning_record_finds_the_verdict_and_its_probability() -> None:
    """A reasoning answer's verdict is read from the token after the marker, with that position's P(yes)."""
    edge = load_edge(SMOKE_EDGE)
    response = reasoning_response(REASONING_TOKENS, math.log(0.3), math.log(0.7))
    record = build_pilot_record(
        edge, response, 0, "test", load_pilot_settings(), 12.5, Load.SEQUENTIAL, AnswerFormat.REASONING, 0
    )
    assert record.verdict is False
    assert record.verdict_position == len(REASONING_TOKENS) - 1
    assert record.yes_probability == pytest.approx(0.3)
    assert record.answer_text == "".join(REASONING_TOKENS)
    assert record.max_tokens == 512


def test_answer_with_another_word_has_no_verdict() -> None:
    """A verdict position holding neither yes nor no gives a record with no verdict, not an error."""
    edge = load_edge(SMOKE_EDGE)
    response = reasoning_response(["Final", " answer", ":", " maybe"], 0.0, 0.0)
    record = build_pilot_record(
        edge, response, 0, "test", load_pilot_settings(), 12.5, Load.SEQUENTIAL, AnswerFormat.REASONING, 0
    )
    assert record.verdict is None
    assert record.verdict_position is None
    assert record.yes_probability is None


def test_filler_requests_repeat_for_the_same_seed_and_vary_in_length() -> None:
    """The same seed gives the same background requests, and their output limits stay in range."""
    settings = load_pilot_settings()
    first = random.Random(7)
    second = random.Random(7)
    lengths = set()
    for _request in range(20):
        body = filler_request(first, settings)
        assert body == filler_request(second, settings)
        assert FILLER_OUTPUT_TOKENS[0] <= body["max_tokens"] <= FILLER_OUTPUT_TOKENS[1]
        lengths.add(len(body["messages"][0]["content"]))
    assert len(lengths) > 1


def test_sequential_cell_writes_valid_records_and_logs_the_run(tmp_path: Path) -> None:
    """A sequential cell of three replays writes three records with no background load, and logs the run."""
    run_log = tmp_path / "run_log.jsonl"
    records_path = run_cell(
        SMOKE_EDGE, Load.SEQUENTIAL, AnswerFormat.ONE_WORD, 3, tmp_path, run_log, ask=recorded_ask
    )
    records = read_records(records_path)
    replay_indexes = []
    for record in records:
        replay_indexes.append(record.replay_index)
        assert record.background_requests == 0
    assert replay_indexes == [0, 1, 2]

    entries = read_log(run_log)
    started = RunStarted.model_validate(entries[0])
    finished = RunFinished.model_validate(entries[1])
    assert started.tool == "cgee.pilot"
    assert started.serving_manifest == "configs/pilot_server.yaml"
    assert finished.status == RunStatus.COMPLETED


def test_mixed_replay_is_sent_only_once_every_background_request_has_output(tmp_path: Path) -> None:
    """Each replay's request is sent after all 15 first background requests start output, while they run."""
    send_filler, events = streaming_fillers(run_seconds=0.2)
    ask, sent = timed_ask()
    records_path = run_cell(
        SMOKE_EDGE,
        Load.MIXED,
        AnswerFormat.ONE_WORD,
        2,
        tmp_path,
        tmp_path / "run_log.jsonl",
        ask=ask,
        send_filler=send_filler,
    )
    first_outputs = []
    for event, moment in events:
        if event == "first output":
            first_outputs.append(moment)
    first_outputs.sort()
    # The 15 earliest first outputs belong to the first replay's first background requests.
    assert sent[0] >= first_outputs[BACKGROUND_REQUESTS - 1]
    for record in read_records(records_path):
        assert record.background_requests == BACKGROUND_REQUESTS


def test_background_request_counts_only_while_it_runs() -> None:
    """A background request is in flight from its first output until it finishes, and not before or after."""
    timing = FillerTiming(None)
    assert not timing.in_flight_at(5.0)
    timing.first_output_at = 1.0
    assert not timing.in_flight_at(0.5)
    assert timing.in_flight_at(5.0)
    timing.finished_at = 3.0
    assert timing.in_flight_at(2.0)
    assert not timing.in_flight_at(3.0)


def test_only_running_background_requests_are_counted() -> None:
    """Of a request not yet started, one running and one finished, only the running one counts."""
    not_started = FillerTiming(None)
    running = FillerTiming(None)
    running.first_output_at = 1.0
    finished = FillerTiming(None)
    finished.first_output_at = 1.0
    finished.finished_at = 1.5
    assert count_in_flight([not_started, running, finished], 2.0) == 1


def test_failed_background_request_fails_the_cell(tmp_path: Path) -> None:
    """Failed background load stops the cell before the replay's request; nothing is written; it is logged."""
    send_filler, _events = streaming_fillers(run_seconds=0.0, fail=True)
    ask, sent = timed_ask()
    run_log = tmp_path / "run_log.jsonl"
    records_dir = tmp_path / "records"
    with pytest.raises(RuntimeError, match="background request failed"):
        run_cell(
            SMOKE_EDGE,
            Load.MIXED,
            AnswerFormat.ONE_WORD,
            2,
            records_dir,
            run_log,
            ask=ask,
            send_filler=send_filler,
        )
    assert sent == []
    assert not records_dir.exists()
    assert RunFinished.model_validate(read_log(run_log)[-1]).status == RunStatus.FAILED


def test_rerunning_the_pilot_skips_completed_cells(tmp_path: Path) -> None:
    """A second run of the same command writes nothing new: every cell already has its records file."""
    send_filler, _events = streaming_fillers(run_seconds=0.05)
    # The run log lives elsewhere, as data/run_log.jsonl does, so the records folder holds only cells.
    run_log = tmp_path / "log" / "run_log.jsonl"
    records_dir = tmp_path / "records"
    first = run_pilot([SMOKE_EDGE], 2, records_dir, run_log, ask=recorded_ask, send_filler=send_filler)
    assert len(first) == 4
    second = run_pilot([SMOKE_EDGE], 2, records_dir, run_log, ask=recorded_ask, send_filler=send_filler)
    assert second == []
    assert len(list(records_dir.glob("*.jsonl"))) == 4


@pytest.mark.parametrize(
    "probability, expected",
    [
        (0.5, "close"),
        (0.6, "close"),
        (0.4, "close"),
        (0.75, "moderate"),
        (0.9, "moderate"),
        (0.2, "moderate"),
        (0.92, None),
        (0.97, "clear"),
        (0.03, "clear"),
    ],
)
def test_closeness_classes_follow_the_plan(probability: float, expected: str | None) -> None:
    """Each P(yes) falls in its planned class; a boundary value takes the class nearer 0.5."""
    assert closeness_class(probability) == expected


def test_screening_reports_each_format_and_the_class(tmp_path: Path) -> None:
    """Screening calls each format once; a one-word answer to the reasoning question counts as no verdict."""
    lines = screen([SMOKE_EDGE], tmp_path, tmp_path / "run_log.jsonl", ask=recorded_ask)
    assert lines == [
        "smoke-tests-pass: one_word 0.8670, reasoning no verdict (finish reason length), class moderate"
    ]


@pytest.fixture
def pilot_record() -> dict:
    """Provide a valid sequential one-word pilot record as JSON-ready data, from the recorded response."""
    record = build_pilot_record(
        load_edge(SMOKE_EDGE),
        load_recorded_response(),
        0,
        "test",
        load_pilot_settings(),
        12.5,
        Load.SEQUENTIAL,
        AnswerFormat.ONE_WORD,
        0,
    )
    return record.model_dump(mode="json")


def test_pilot_record_passes_the_exported_json_schema(pilot_record: dict) -> None:
    """A record the runner builds also passes the committed JSON Schema."""
    schema = json.loads((SCHEMA_DIRECTORY / "pilot_record.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(pilot_record, schema)


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"yes_probability": None}, "all filled in or all empty"),
        ({"verdict_position": 3}, "must point at one of the answer_tokens"),
        ({"background_requests": 4}, "sequential replay has no background requests"),
        ({"load": "mixed"}, "must have had background requests in flight"),
        ({"load": "high"}, "high-load replay has a background timeline"),
        ({"load": "constant"}, "constant-load replay has a background timeline"),
        ({"token_alternatives": []}, "one list for each of the answer_tokens"),
        ({"background_timeline": []}, "only a high-load or constant-load replay has a timeline"),
        (
            {"load": "high", "background_timeline": [], "token_times_ms": [1.0, 2.0]},
            "one time for each of the answer_tokens",
        ),
    ],
)
def test_pilot_record_rules(pilot_record: dict, changes: dict, message: str) -> None:
    """A record that breaks one of the rules between its fields is rejected with that rule's message."""
    pilot_record.update(changes)
    with pytest.raises(ValidationError, match=message):
        PilotRecord.model_validate(pilot_record)


def test_stream_reports_its_first_output_once() -> None:
    """A normal stream calls back once, at its first chunk, and not for the end marker."""
    calls = []
    lines = [b'data: {"choices": [{"delta": {"role": "assistant"}}]}\n', b"\n", b'data: {"choices": []}\n']
    read_stream(lines + [b"data: [DONE]\n"], recording_callback(calls))
    assert calls == ["first output"]


def test_stream_with_an_error_chunk_fails() -> None:
    """An error sent inside the stream raises rather than passing for a running request."""
    calls = []
    lines = [b'data: {"choices": []}\n', b'data: {"error": {"message": "out of memory"}}\n']
    with pytest.raises(RuntimeError, match="reported an error"):
        read_stream(lines, recording_callback(calls))


def test_stream_without_output_fails() -> None:
    """A stream that ends with no chunk raises, so the waiting replay learns the real failure."""
    with pytest.raises(RuntimeError, match="without any output"):
        read_stream([b"data: [DONE]\n"], recording_callback([]))


def recording_callback(calls: list[str]):
    """Return a callback that records each call in the list."""

    def note() -> None:
        """Record one call."""
        calls.append("first output")

    return note


@pytest.fixture
def short_gaps(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shorten the varied and high loads' gaps so their tests take a fraction of a second."""
    monkeypatch.setattr(cgee.pilot, "REPLAY_GAP_S", (0.01, 0.02))
    monkeypatch.setattr(cgee.pilot, "IDLE_GAP_S", (0.0, 0.02))


def test_varied_cell_does_not_wait_for_the_background_traffic(tmp_path: Path, short_gaps: None) -> None:
    """Varied replays go out at their own pace, so a replay sent before any background output counts none."""
    send_filler, events = streaming_fillers(run_seconds=0.05, output_delay=0.5)
    ask, sent = timed_ask()
    records_path = run_cell(
        SMOKE_EDGE,
        Load.VARIED,
        AnswerFormat.ONE_WORD,
        3,
        tmp_path,
        tmp_path / "run_log.jsonl",
        ask=ask,
        send_filler=send_filler,
    )
    first_output_times = []
    for event, moment in events:
        if event == "first output":
            first_output_times.append(moment)
    assert sent[-1] < min(first_output_times)
    for record in read_records(records_path):
        assert record.load == Load.VARIED
        assert record.background_requests == 0


def test_varied_cell_counts_the_background_requests_running_at_each_replay(
    tmp_path: Path, short_gaps: None
) -> None:
    """Once background requests are running, a varied replay records them as in flight."""
    send_filler, _events = streaming_fillers(run_seconds=1.0, output_delay=0.0)
    records_path = run_cell(
        SMOKE_EDGE,
        Load.VARIED,
        AnswerFormat.ONE_WORD,
        3,
        tmp_path,
        tmp_path / "run_log.jsonl",
        ask=recorded_ask,
        send_filler=send_filler,
    )
    last = read_records(records_path)[-1]
    assert 0 < last.background_requests <= BACKGROUND_REQUESTS


def test_failed_background_request_fails_a_varied_cell(tmp_path: Path, short_gaps: None) -> None:
    """A background failure under varied load fails the cell, writes nothing and is logged as failed."""
    send_filler, _events = streaming_fillers(run_seconds=0.0, fail=True)
    run_log = tmp_path / "run_log.jsonl"
    records_dir = tmp_path / "records"
    with pytest.raises(RuntimeError, match="background request failed"):
        run_cell(
            SMOKE_EDGE,
            Load.VARIED,
            AnswerFormat.ONE_WORD,
            30,
            records_dir,
            run_log,
            ask=recorded_ask,
            send_filler=send_filler,
        )
    assert not records_dir.exists()
    assert RunFinished.model_validate(read_log(run_log)[-1]).status == RunStatus.FAILED


def test_cell_seed_is_fixed_and_differs_between_cells() -> None:
    """A cell's seed is a fixed checksum of its edge and format, so its gaps repeat on every run."""
    assert cell_seed("pilot-close-review-approve", AnswerFormat.ONE_WORD) == 3456552531
    assert cell_seed("pilot-close-review-approve", AnswerFormat.REASONING) != cell_seed(
        "pilot-close-review-approve", AnswerFormat.ONE_WORD
    )


def test_a_later_stage_has_its_own_seed() -> None:
    """The first stage keeps the earlier runs' seed, and a stage from replay 50 gets another."""
    first = cell_seed("pilot-close-review-approve", AnswerFormat.ONE_WORD, 0)
    assert first == 3456552531
    assert cell_seed("pilot-close-review-approve", AnswerFormat.ONE_WORD, 50) != first


def test_records_keep_the_requested_number_of_alternatives(pilot_record: dict) -> None:
    """With 2 alternatives each token keeps the server's 2 most likely; with none the field is empty."""
    response = load_recorded_response()
    settings = load_pilot_settings()
    edge = load_edge(SMOKE_EDGE)
    kept = build_pilot_record(
        edge, response, 0, "test", settings, 1.0, Load.SEQUENTIAL, AnswerFormat.ONE_WORD, 0, alternatives=2
    )
    entries = response["choices"][0]["logprobs"]["content"]
    assert len(kept.token_alternatives) == len(entries)
    for entry, alternatives in zip(entries, kept.token_alternatives):
        expected = []
        for alternative in entry["top_logprobs"][:2]:
            expected.append((alternative["token"], alternative["logprob"]))
        found = []
        for alternative in alternatives:
            found.append((alternative.token, alternative.logprob))
        assert found == expected
        assert len(found) == 2
    assert pilot_record["token_alternatives"] is None


def reasoning_ask(verdicts: list[str]) -> tuple:
    """Return a stand-in that answers reasoning questions with the given verdicts in turn, and its calls."""
    calls = []

    def ask(body: dict, endpoint: str) -> tuple[dict, float]:
        """Answer with the next verdict."""
        verdict = verdicts[len(calls) % len(verdicts)]
        calls.append(time.monotonic())
        tokens = ["Fine.", f" {VERDICT_MARKER}", f" {verdict}"]
        return reasoning_response(tokens, math.log(0.6), math.log(0.4)), 5.0

    return ask, calls


def run_staged(records_dir: Path, run_log: Path, ask) -> list[Path]:
    """Run the smoke edge's sequential reasoning cell in two stages: 2 replays, then 3 more."""
    return run_pilot(
        [SMOKE_EDGE],
        2,
        records_dir,
        run_log,
        ask=ask,
        loads=[Load.SEQUENTIAL],
        formats=[AnswerFormat.REASONING],
        top_up=3,
    )


def test_a_cell_with_a_minority_answer_is_topped_up(tmp_path: Path) -> None:
    """Yes then no in the first 2 replays: 3 more follow as their own run, numbered 2 to 4."""
    ask, _calls = reasoning_ask(["yes", "no"])
    records_dir = tmp_path / "records"
    written = run_staged(records_dir, tmp_path / "log" / "run_log.jsonl", ask)
    assert len(written) == 2
    indices = []
    for record in read_records(written[1]):
        indices.append(record.replay_index)
    assert indices == [2, 3, 4]
    assert has_minority_answer(read_records(written[0]))


def test_a_cell_with_one_verdict_stops_after_its_first_stage(tmp_path: Path) -> None:
    """Yes in both first replays: no second stage."""
    ask, calls = reasoning_ask(["yes"])
    written = run_staged(tmp_path / "records", tmp_path / "log" / "run_log.jsonl", ask)
    assert len(written) == 1
    assert len(calls) == 2


def test_rerunning_a_staged_cell_runs_neither_stage_again(tmp_path: Path) -> None:
    """The same staged command, run twice, writes both stages once."""
    ask, calls = reasoning_ask(["yes", "no"])
    records_dir = tmp_path / "records"
    run_log = tmp_path / "log" / "run_log.jsonl"
    run_staged(records_dir, run_log, ask)
    second = run_staged(records_dir, run_log, ask)
    assert second == []
    assert len(calls) == 5


def test_only_the_requested_formats_run(tmp_path: Path) -> None:
    """With the reasoning format alone, no one-word cell is written."""
    ask, _calls = reasoning_ask(["yes"])
    written = run_staged(tmp_path / "records", tmp_path / "log" / "run_log.jsonl", ask)
    for path in written:
        for record in read_records(path):
            assert record.answer_format == AnswerFormat.REASONING


def test_the_replay_gap_can_be_set_per_run(tmp_path: Path) -> None:
    """A gap of 0.2 seconds under the varied load puts that long between replays, not the default 0.5 to 3."""
    send_filler, _events = streaming_fillers(run_seconds=0.02)
    ask, calls = reasoning_ask(["yes"])
    run_cell(
        SMOKE_EDGE,
        Load.VARIED,
        AnswerFormat.REASONING,
        3,
        tmp_path,
        tmp_path / "run_log.jsonl",
        ask=ask,
        send_filler=send_filler,
        replay_gap=(0.2, 0.2),
    )
    for earlier, later in zip(calls, calls[1:]):
        assert 0.2 <= later - earlier < 0.45


def test_rerunning_varied_cells_skips_completed_ones(tmp_path: Path, short_gaps: None) -> None:
    """The follow-up's command, run twice, writes each varied cell once."""
    send_filler, _events = streaming_fillers(run_seconds=0.02)
    run_log = tmp_path / "log" / "run_log.jsonl"
    records_dir = tmp_path / "records"
    first = run_pilot(
        [SMOKE_EDGE], 2, records_dir, run_log, ask=recorded_ask, send_filler=send_filler, loads=[Load.VARIED]
    )
    second = run_pilot(
        [SMOKE_EDGE], 2, records_dir, run_log, ask=recorded_ask, send_filler=send_filler, loads=[Load.VARIED]
    )
    assert len(first) == 2
    assert second == []


def test_each_load_gives_its_workers_their_pauses() -> None:
    """Mixed and constant workers never pause, varied ones all do, and high has 10 steady and 5 pausing."""
    assert idle_gaps(Load.MIXED) == [(0.0, 0.0)] * BACKGROUND_REQUESTS
    assert idle_gaps(Load.VARIED) == [IDLE_GAP_S] * BACKGROUND_REQUESTS
    high = idle_gaps(Load.HIGH)
    assert high.count((0.0, 0.0)) == HIGH_STEADY_WORKERS == 10
    assert high.count(IDLE_GAP_S) == BACKGROUND_REQUESTS - HIGH_STEADY_WORKERS == 5
    assert idle_gaps(Load.CONSTANT) == [(0.0, 0.0)] * BACKGROUND_REQUESTS
    with pytest.raises(ValueError, match="no background traffic"):
        idle_gaps(Load.SEQUENTIAL)


def test_background_request_is_on_the_server_from_send_to_finish() -> None:
    """A request overlaps a window when it was sent before the window ended and finished after it began."""
    timing = FillerTiming(None)
    assert not timing.on_server_between(1.0, 2.0)
    timing.sent_at = 2.5
    assert not timing.on_server_between(1.0, 2.0)
    timing.sent_at = 0.5
    assert timing.on_server_between(1.0, 2.0)
    timing.finished_at = 0.9
    assert not timing.on_server_between(1.0, 2.0)
    timing.finished_at = 1.5
    assert timing.on_server_between(1.0, 2.0)


def test_span_times_are_milliseconds_from_the_replays_send() -> None:
    """A request sent before the replay has a negative send time; its counts come with it."""
    timing = FillerTiming(None)
    timing.sent_at = 9.9
    timing.first_output_at = 10.25
    timing.finished_at = 11.0
    timing.prompt_tokens = 700
    timing.completion_tokens = 64
    span = timing.span(10.0)
    assert span.sent_ms == pytest.approx(-100)
    assert span.first_output_ms == pytest.approx(250)
    assert span.finished_ms == pytest.approx(1000)
    assert span.prompt_tokens == 700


def test_unfinished_request_has_no_span() -> None:
    """A span needs the finish and counts, so one taken before the request finished is refused."""
    timing = FillerTiming(None)
    timing.sent_at = 9.9
    timing.first_output_at = 10.25
    with pytest.raises(ValidationError):
        timing.span(10.0)


@pytest.mark.parametrize(
    "load, steady_workers", [(Load.HIGH, HIGH_STEADY_WORKERS), (Load.CONSTANT, BACKGROUND_REQUESTS)]
)
def test_timeline_cell_waits_for_the_traffic_and_records_a_timeline(
    tmp_path: Path, short_gaps: None, load: Load, steady_workers: int
) -> None:
    """Replays start once all 15 workers run, and each record has its tokens' times and overlaps."""
    send_filler, events = streaming_fillers(run_seconds=0.03)
    ask_streamed, sent = timed_streamed_ask(answer_seconds=0.1)
    records_path = run_cell(
        SMOKE_EDGE,
        load,
        AnswerFormat.ONE_WORD,
        3,
        tmp_path,
        tmp_path / "run_log.jsonl",
        ask=recorded_ask,
        send_filler=send_filler,
        ask_streamed=ask_streamed,
    )
    first_outputs = []
    for event, moment in events:
        if event == "first output":
            first_outputs.append(moment)
    first_outputs.sort()
    assert sent[0] >= first_outputs[BACKGROUND_REQUESTS - 1]

    for record in read_records(records_path):
        assert record.load == load
        assert len(record.token_times_ms) == len(record.answer_tokens)
        # Each steady worker always has a request on the server, so each overlaps every answer.
        assert len(record.background_timeline) >= steady_workers
        for span in record.background_timeline:
            assert span.sent_ms < record.latency_ms
            assert span.finished_ms > 0
            assert span.prompt_tokens == FILLER_PROMPT_TOKENS


def test_varied_cell_streams_nothing_and_has_no_timeline(tmp_path: Path, short_gaps: None) -> None:
    """The varied procedure is unchanged: its replays are not streamed and carry no timeline."""
    send_filler, _events = streaming_fillers(run_seconds=0.02)
    ask_streamed, streamed_sent = timed_streamed_ask(answer_seconds=0.0)
    records_path = run_cell(
        SMOKE_EDGE,
        Load.VARIED,
        AnswerFormat.ONE_WORD,
        2,
        tmp_path,
        tmp_path / "run_log.jsonl",
        ask=recorded_ask,
        send_filler=send_filler,
        ask_streamed=ask_streamed,
    )
    assert streamed_sent == []
    for record in read_records(records_path):
        assert record.token_times_ms is None
        assert record.background_timeline is None


def test_streamed_answer_rebuilds_the_unstreamed_response() -> None:
    """Reassembled chunks give back the same response, with one arrival time per token."""
    response = reasoning_response(REASONING_TOKENS, math.log(0.3), math.log(0.7))
    rebuilt, arrivals = assemble_stream(stream_chunks(response, token_interval=0.5))
    assert rebuilt == response
    assert arrivals == [0.5 * (index + 1) for index in range(len(REASONING_TOKENS))]


def test_stream_without_token_counts_fails() -> None:
    """A stream cut off before its token counts is an error, not a shorter answer."""
    response = reasoning_response(REASONING_TOKENS, math.log(0.3), math.log(0.7))
    with pytest.raises(RuntimeError, match="finish reason and token counts"):
        assemble_stream(stream_chunks(response)[:-1])


def test_streaming_check_reports_identical_and_different_answers() -> None:
    """Matching answers are reported identical; a different logprob at one token is reported."""
    response = reasoning_response(REASONING_TOKENS, math.log(0.3), math.log(0.7))

    def send(body: dict, endpoint: str) -> dict:
        """Answer without streaming."""
        return response

    def send_same(body: dict, endpoint: str) -> list:
        """Stream the same answer."""
        return stream_chunks(response)

    def send_changed(body: dict, endpoint: str) -> list:
        """Stream the answer with the verdict's logprob moved."""
        changed = reasoning_response(REASONING_TOKENS, math.log(0.31), math.log(0.69))
        return stream_chunks(changed)

    same = check_streaming([SMOKE_EDGE], send, send_same)
    assert (
        same[1]
        == f"smoke-tests-pass/reasoning: {len(REASONING_TOKENS)} tokens, identical, 10 distinct arrival times"
    )
    changed = check_streaming([SMOKE_EDGE], send, send_changed)
    assert "DIFFERENT" in changed[1]


def test_verdict_first_question_asks_for_the_verdict_before_the_reasoning() -> None:
    """The verdict-first question shares the reasoning question's start and asks for yes or no first."""
    edge = load_edge(SMOKE_EDGE)
    verdict_first = pilot_prompt(edge, AnswerFormat.VERDICT_FIRST)
    reasoning = pilot_prompt(edge, AnswerFormat.REASONING)
    shared = reasoning.split("Explain your reasoning")[0]
    assert verdict_first.startswith(shared)
    assert "Start your reply with exactly one word, yes or no" in verdict_first
    assert VERDICT_MARKER not in verdict_first


@pytest.mark.parametrize(
    "tokens, expected",
    [
        (["Yes", "\n", "The build", " passed."], (True, 0)),
        (["No", "\n", "Warnings", " remain."], (False, 0)),
        (["The", " build", " passed."], (None, None)),
    ],
)
def test_verdict_first_reads_the_first_word(tokens: list[str], expected: tuple) -> None:
    """A verdict-first answer's verdict is its first word, wherever yes or no appears later."""
    assert find_verdict(tokens, AnswerFormat.VERDICT_FIRST) == expected


def test_default_formats_are_the_first_pilots() -> None:
    """Without --formats the runner keeps to one-word and reasoning answers."""
    assert ORIGINAL_FORMATS == [AnswerFormat.ONE_WORD, AnswerFormat.REASONING]
