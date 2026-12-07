"""Tests for the study runner: version 2 decision records, and the busy and pinned arms."""

import json
import math
from pathlib import Path

import pytest
from pydantic import ValidationError
from stand_ins import SMOKE_EDGE, reasoning_response, streaming_fillers, timed_streamed_ask

from cgee.pilot import VERDICT_MARKER, load_pilot_settings, read_records
from cgee.schemas import AnswerFormat, CallRole, DecisionRecord, GateBranch, Load, RunLogEntry
from cgee.serving import MANIFEST_PATH, REPOSITORY_ROOT, load_server_settings
from cgee.study import build_study_record, frozen_edge_paths, run_busy, run_pinned

POSITIVE_CONTROL = REPOSITORY_ROOT / "corpus" / "pilot" / "moderate-build-warnings.json"


def edge() -> dict:
    """Return a small edge to build records for."""
    return {"edge_id": "corpus-test", "condition": "The tests passed.", "snapshot": "3 passed"}


def reasoning_record(verdict_word: str | None, load: Load = Load.SEQUENTIAL) -> DecisionRecord:
    """Return a study record of a reasoning answer that ends with the given verdict, or with none."""
    tokens = ["Fine", "."]
    if verdict_word is not None:
        tokens += [f" {VERDICT_MARKER}", f" {verdict_word}"]
    response = reasoning_response(tokens, math.log(0.3), math.log(0.7))
    return build_study_record(
        edge(),
        response,
        4,
        "run-1",
        load_server_settings(),
        12.0,
        load,
        AnswerFormat.REASONING,
        0,
        alternatives=5,
    )


def test_record_is_a_single_shot_version_2_decision() -> None:
    """A no answer is the decision, its probability is that of no, and the one call keeps its alternatives."""
    record = reasoning_record("no")
    assert record.schema_version == 2
    assert record.gate_branch == GateBranch.SINGLE_SHOT
    assert record.decision is False
    assert record.first_probability == pytest.approx(0.7)
    assert record.inference_calls == 1
    assert record.calls[0].role == CallRole.FIRST
    assert len(record.calls[0].token_alternatives) == 4
    assert record.run.serving_manifest == MANIFEST_PATH


def test_a_no_verdicts_probability_is_that_of_no_not_of_everything_but_yes() -> None:
    """With no at 0.6, yes at 0.2 and another token at 0.2, a no verdict's probability is 0.6, not 0.8."""
    tokens = ["Fine", ".", f" {VERDICT_MARKER}", " no"]
    response = reasoning_response(tokens, math.log(0.2), math.log(0.6))
    verdict_entry = response["choices"][0]["logprobs"]["content"][3]
    verdict_entry["top_logprobs"].append({"token": " maybe", "logprob": math.log(0.2)})
    record = build_study_record(
        edge(), response, 0, "run-1", load_server_settings(), 1.0, Load.SEQUENTIAL, AnswerFormat.REASONING, 0
    )
    assert record.calls[0].no_probability == pytest.approx(0.6)
    assert record.first_probability == pytest.approx(0.6)


def test_answer_without_a_verdict_records_no_decision() -> None:
    """A reasoning answer with no final line is recorded, with no decision and no first decision."""
    record = reasoning_record(None)
    assert record.decision is None
    assert record.first_decision is None
    assert record.first_probability is None


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"completion_tokens": 99}, "sums over the calls"),
        ({"inference_calls": 2}, "inference_calls counts the calls"),
        ({"first_probability": 0.3}, "probability of the first call's verdict token"),
        ({"calls": None}, "has load, answer_format and calls"),
        ({"schema_version": 1}, "version 2 records only"),
    ],
)
def test_version_2_rules(changes: dict, message: str) -> None:
    """A version 2 record's summary must agree with its calls, and only version 2 records carry calls."""
    fields = reasoning_record("no").model_dump()
    fields.update(changes)
    with pytest.raises(ValidationError, match=message):
        DecisionRecord.model_validate(fields)


def test_no_verdict_with_a_probability_is_named_as_such() -> None:
    """A first answer with no verdict but a first probability is refused with a message saying so."""
    fields = reasoning_record(None).model_dump()
    fields["first_probability"] = 0.5
    with pytest.raises(
        ValidationError, match="no verdict has no first_decision or first_probability"
    ) as raised:
        DecisionRecord.model_validate(fields)
    assert "makes no model call" not in str(raised.value)


def test_record_round_trips_through_json() -> None:
    """A study record written as JSON reads back as the same record."""
    record = reasoning_record("yes")
    assert DecisionRecord.model_validate_json(record.model_dump_json()) == record


def both_formats_ask(calls: list[dict]):
    """Return a stand-in whose answer starts with yes and ends with the reasoning format's yes line."""

    def ask(body: dict, endpoint: str) -> tuple[dict, float]:
        """Record the request and answer yes in both formats."""
        calls.append(body)
        tokens = ["Yes", ",", " fine", ".", f" {VERDICT_MARKER}", " yes"]
        return reasoning_response(tokens, math.log(0.9), math.log(0.1)), 8.0

    return ask


def test_pinned_arm_asks_each_format_its_count_on_the_pinned_server(tmp_path: Path) -> None:
    """3 reasoning replays and 1 verdict-first replay, each a valid record naming the pinned server."""
    calls = []
    run_log = tmp_path / "run_log.jsonl"
    written = run_pinned([SMOKE_EDGE], tmp_path / "records", run_log, ask=both_formats_ask(calls))
    assert len(written) == 2
    counts = {}
    for path in written:
        for record in read_records(path, DecisionRecord):
            counts[record.answer_format] = counts.get(record.answer_format, 0) + 1
            assert record.load == Load.SEQUENTIAL
            assert record.decision is True
            assert record.run.serving_manifest == MANIFEST_PATH
            assert record.run.batch_size == load_server_settings().batch_size
    assert counts == {AnswerFormat.REASONING: 3, AnswerFormat.VERDICT_FIRST: 1}
    assert len(calls) == 4
    tools = []
    for line in run_log.read_text(encoding="utf-8").splitlines():
        entry = RunLogEntry.model_validate_json(line).root
        if entry.event == "started":
            tools.append(entry.tool)
    assert tools == ["cgee.study", "cgee.study"]


def test_busy_arm_tops_up_the_positive_control_even_with_one_verdict(
    tmp_path: Path, short_gaps: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every answer agrees: the smoke edge stops after its first stage, the positive control goes on."""
    monkeypatch.chdir(REPOSITORY_ROOT)
    send_filler, _events = streaming_fillers(run_seconds=0.02)
    ask_streamed, _sent = timed_streamed_ask(answer_seconds=0.01)
    written = run_busy(
        [SMOKE_EDGE, POSITIVE_CONTROL],
        tmp_path / "records",
        tmp_path / "run_log.jsonl",
        replays=2,
        top_up=1,
        ask_streamed=ask_streamed,
        send_filler=send_filler,
    )
    stages = []
    for path in written:
        records = read_records(path, DecisionRecord)
        stages.append((records[0].edge_id, records[0].replay_index, len(records)))
        for record in records:
            assert record.load == Load.CONSTANT
            assert record.run.batch_size == load_pilot_settings().batch_size
            assert record.calls[0].background_timeline is not None
    assert stages == [
        ("smoke-tests-pass", 0, 2),
        ("pilot-moderate-build-warnings", 0, 2),
        ("pilot-moderate-build-warnings", 2, 1),
    ]


def test_without_edges_the_runner_asks_the_frozen_corpus(monkeypatch: pytest.MonkeyPatch) -> None:
    """The default edges are the manifest's 19: corpus, negative controls and positive control."""
    monkeypatch.chdir(REPOSITORY_ROOT)
    paths = frozen_edge_paths()
    manifest = json.loads((REPOSITORY_ROOT / "corpus" / "manifest.json").read_text(encoding="utf-8"))
    assert len(paths) == len(manifest["edges"]) == 19
    assert Path("corpus/pilot/moderate-build-warnings.json") in paths
