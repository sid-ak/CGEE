"""Tests for the pilot runner, using a recorded and a constructed server response and no network."""

import json
import math
import random
from pathlib import Path

import jsonschema
import pytest
from pydantic import ValidationError
from stand_ins import SMOKE_EDGE, busy_server, load_recorded_response, reasoning_response, recorded_ask

from cgee.export_schemas import SCHEMA_DIRECTORY
from cgee.pilot import (
    BACKGROUND_REQUESTS,
    FILLER_OUTPUT_TOKENS,
    VERDICT_MARKER,
    build_pilot_record,
    closeness_class,
    filler_request,
    find_verdict_position,
    load_pilot_settings,
    pilot_prompt,
    read_records,
    run_cell,
    screen,
    yes_probability,
)
from cgee.replay import edge_prompt, load_edge
from cgee.schemas import AnswerFormat, Load, PilotRecord, RunFinished, RunStarted, RunStatus
from cgee.serving import load_server_settings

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
    """The verdict token is found after the last marker, skipping spaces and markup tokens."""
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
    assert find_verdict_position(tokens, AnswerFormat.REASONING) == 12


def test_reasoning_without_a_marker_has_no_verdict() -> None:
    """An answer cut off before its final line has no verdict position."""
    tokens = ["The", " suite", " skipped", " one"]
    assert find_verdict_position(tokens, AnswerFormat.REASONING) is None
    assert find_verdict_position(["Final", " answer", ":"], AnswerFormat.REASONING) is None


def test_one_word_verdict_is_the_first_token() -> None:
    """A one-word answer's verdict is its only token."""
    assert find_verdict_position(["yes"], AnswerFormat.ONE_WORD) == 0


def test_yes_probability_sums_every_spelling_of_yes() -> None:
    """The probability of yes adds up "yes", " Yes" and similar, and ignores other tokens."""
    entry = {
        "top_logprobs": [
            {"token": "yes", "logprob": math.log(0.5)},
            {"token": " Yes", "logprob": math.log(0.25)},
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


def test_mixed_cell_sends_each_replay_alongside_background_requests(tmp_path: Path) -> None:
    """Under mixed load every replay's request goes out with at least 15 background requests in flight."""
    ask, requests = busy_server()
    records_path = run_cell(
        SMOKE_EDGE, Load.MIXED, AnswerFormat.ONE_WORD, 2, tmp_path, tmp_path / "run_log.jsonl", ask=ask
    )
    replay_requests = 0
    for body in requests:
        if body["top_logprobs"] != 1:
            replay_requests += 1
    assert replay_requests == 2

    total_background = 0
    for record in read_records(records_path):
        assert record.background_requests >= BACKGROUND_REQUESTS
        total_background += record.background_requests
    assert total_background == len(requests) - replay_requests


def test_failed_background_request_fails_the_cell(tmp_path: Path) -> None:
    """When the background load fails, the cell fails, writes no records and is logged as failed."""
    ask, _requests = busy_server(fail_background=True)
    run_log = tmp_path / "run_log.jsonl"
    records_dir = tmp_path / "records"
    with pytest.raises(RuntimeError, match="background request failed"):
        run_cell(SMOKE_EDGE, Load.MIXED, AnswerFormat.ONE_WORD, 2, records_dir, run_log, ask=ask)
    assert not records_dir.exists()
    assert RunFinished.model_validate(read_log(run_log)[-1]).status == RunStatus.FAILED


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
        ({"load": "mixed"}, "must have started background requests"),
    ],
)
def test_pilot_record_rules(pilot_record: dict, changes: dict, message: str) -> None:
    """A record that breaks one of the rules between its fields is rejected with that rule's message."""
    pilot_record.update(changes)
    with pytest.raises(ValidationError, match=message):
        PilotRecord.model_validate(pilot_record)
