"""Tests for the decision-record and gate-config schemas.

The schemas must validate sample records. These tests pin that the
hand-written examples in schemas/examples/ pass both the Pydantic models and the exported JSON
Schema, that broken records fail, and that the committed JSON Schema files match the models.
"""

import json
from pathlib import Path

import jsonschema
import pytest
from pydantic import ValidationError

from cgee.export_schemas import SCHEMA_DIRECTORY, SCHEMA_FILES, render_schema
from cgee.schemas import DecisionRecord, GateConfig

EXAMPLES_DIRECTORY = SCHEMA_DIRECTORY / "examples"


def load_example_records() -> list[dict]:
    """Return every example decision record, one dictionary per line of the JSON Lines file."""
    records = []
    with open(EXAMPLES_DIRECTORY / "decision_records.jsonl", encoding="utf-8") as lines:
        for line in lines:
            records.append(json.loads(line))
    return records


def branch_name(record: dict) -> str:
    """Return a record's gate branch, used to name each parametrized test case."""
    return record["gate_branch"]


def load_example_gate_config() -> dict:
    """Return the example gate configuration as a dictionary."""
    return json.loads((EXAMPLES_DIRECTORY / "gate_config.json").read_text(encoding="utf-8"))


def load_exported_schema(file_name: str) -> dict:
    """Return one committed JSON Schema file as a dictionary."""
    return json.loads(Path(SCHEMA_DIRECTORY / file_name).read_text(encoding="utf-8"))


@pytest.fixture
def valid_record() -> dict:
    """Provide a fresh copy of the settled confidence-gated example, the record with the most fields."""
    for record in load_example_records():
        if record["gate_branch"] == "settled":
            return record
    raise AssertionError("the examples have no settled record")


def test_examples_cover_every_gate_branch() -> None:
    """The examples include one record for each gate branch, so each branch's rules are exercised."""
    branches_seen = set()
    for record in load_example_records():
        branches_seen.add(record["gate_branch"])
    assert branches_seen == {
        "single_shot",
        "accepted",
        "settled",
        "escalated_predicate",
        "escalated_human",
        "predicate",
    }


@pytest.mark.parametrize("record", load_example_records(), ids=branch_name)
def test_example_records_pass_pydantic(record: dict) -> None:
    """Every example decision record passes the Pydantic model, including its cross-field rules."""
    DecisionRecord.model_validate(record)


@pytest.mark.parametrize("record", load_example_records(), ids=branch_name)
def test_example_records_pass_json_schema(record: dict) -> None:
    """Every example decision record passes the committed JSON Schema."""
    jsonschema.validate(record, load_exported_schema("decision_record.schema.json"))


def test_example_gate_config_passes_both() -> None:
    """The example gate configuration passes the Pydantic model and the committed JSON Schema."""
    config = load_example_gate_config()
    GateConfig.model_validate(config)
    jsonschema.validate(config, load_exported_schema("gate_config.schema.json"))


@pytest.mark.parametrize("file_name", sorted(SCHEMA_FILES))
def test_committed_json_schema_matches_models(file_name: str) -> None:
    """Each committed JSON Schema file equals a fresh export, so the files never drift from the models."""
    committed = Path(SCHEMA_DIRECTORY / file_name).read_text(encoding="utf-8")
    assert committed == render_schema(SCHEMA_FILES[file_name]), (
        f"{file_name} is out of date: run `uv run python -m cgee.export_schemas`"
    )


def test_probability_above_one_fails_both(valid_record: dict) -> None:
    """A probability above 1 is rejected by the Pydantic model and by the JSON Schema."""
    valid_record["first_probability"] = 1.2
    with pytest.raises(ValidationError):
        DecisionRecord.model_validate(valid_record)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(valid_record, load_exported_schema("decision_record.schema.json"))


def test_unknown_field_fails_both(valid_record: dict) -> None:
    """A misspelled or extra field is rejected rather than silently ignored."""
    valid_record["first_probabilty"] = 0.7
    with pytest.raises(ValidationError):
        DecisionRecord.model_validate(valid_record)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(valid_record, load_exported_schema("decision_record.schema.json"))


def test_malformed_snapshot_hash_fails(valid_record: dict) -> None:
    """A snapshot hash that is not 64 lowercase hex characters is rejected."""
    valid_record["snapshot_hash"] = "not-a-hash"
    with pytest.raises(ValidationError):
        DecisionRecord.model_validate(valid_record)


def test_resampled_record_without_votes_fails(valid_record: dict) -> None:
    """A settled decision must carry its vote counts."""
    valid_record["votes"] = None
    with pytest.raises(ValidationError, match="must record votes"):
        DecisionRecord.model_validate(valid_record)


def test_settled_decision_against_majority_fails(valid_record: dict) -> None:
    """A settled decision that contradicts the majority of its vote is rejected."""
    valid_record["decision"] = False
    with pytest.raises(ValidationError, match="majority"):
        DecisionRecord.model_validate(valid_record)


def test_wrong_inference_call_count_fails(valid_record: dict) -> None:
    """The call count must equal the first call plus every resampled evaluation."""
    valid_record["inference_calls"] = 1
    with pytest.raises(ValidationError, match="implies 6 model calls"):
        DecisionRecord.model_validate(valid_record)


def test_single_shot_record_cannot_take_a_gated_branch(valid_record: dict) -> None:
    """A single-shot record cannot claim a branch only the confidence-gated policy produces."""
    valid_record["policy"] = "single_shot"
    with pytest.raises(ValidationError, match="cannot produce gate branch settled"):
        DecisionRecord.model_validate(valid_record)


def test_gated_record_without_gate_config_fails(valid_record: dict) -> None:
    """A confidence-gated record must name the gate configuration it ran under."""
    valid_record["run"]["gate_config_id"] = None
    with pytest.raises(ValidationError, match="gate_config_id"):
        DecisionRecord.model_validate(valid_record)


def test_gate_config_with_inverted_band_fails() -> None:
    """A band whose lower boundary is not below its upper boundary is rejected."""
    config = load_example_gate_config()
    config["band_lower"] = 0.95
    with pytest.raises(ValidationError, match="band_lower must be below band_upper"):
        GateConfig.model_validate(config)


def test_gate_config_with_unreachable_margin_fails() -> None:
    """A settlement margin larger than the number of resamples could never be reached, so it is rejected."""
    config = load_example_gate_config()
    config["settlement_margin"] = config["resample_count"] + 1
    with pytest.raises(ValidationError, match="cannot exceed resample_count"):
        GateConfig.model_validate(config)


def test_tied_vote_cannot_settle(valid_record: dict) -> None:
    """A tied vote has no majority, so a record cannot claim it settled the decision."""
    valid_record["votes"] = {"holds": 2, "fails": 2}
    valid_record["inference_calls"] = 5
    with pytest.raises(ValidationError, match="tied vote"):
        DecisionRecord.model_validate(valid_record)


def test_timestamp_without_time_zone_fails(valid_record: dict) -> None:
    """A timestamp with no time zone is ambiguous across machines, so it is rejected."""
    valid_record["recorded_at"] = "2026-12-03T23:00:02"
    with pytest.raises(ValidationError):
        DecisionRecord.model_validate(valid_record)
