"""Tests for the server client and the replay runner, using a recorded server response and no network.

The recorded response in fixtures/chat_response.json is a real reply from the pinned server to the
smoke-test edge.
"""

import json
import math
from pathlib import Path

import pytest

from cgee.replay import (
    build_record,
    decision_from_token,
    edge_prompt,
    load_edge,
    run_replays,
    snapshot_hash,
    summarize,
)
from cgee.schemas import DecisionRecord
from cgee.serving import build_chat_request, load_server_settings, read_launch_flag

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SMOKE_EDGE = REPOSITORY_ROOT / "corpus" / "smoke" / "tests-pass.json"
RECORDED_RESPONSE = Path(__file__).parent / "fixtures" / "chat_response.json"


def load_recorded_response() -> dict:
    """Return the recorded chat-completion response used in place of a live server."""
    return json.loads(RECORDED_RESPONSE.read_text(encoding="utf-8"))


def recorded_ask(body: dict, endpoint: str) -> tuple[dict, float]:
    """Stand in for the server: return the recorded response and a fixed latency."""
    return load_recorded_response(), 12.5


def test_server_settings_come_from_the_manifest_and_launch_script() -> None:
    """The client reads the model, revision and flags from the files that pin them."""
    settings = load_server_settings()
    assert settings.served_model_name == "qwen3.5-9b"
    assert settings.batch_size == 1
    assert settings.seed == 0
    assert settings.model_repository == "Qwen/Qwen3.5-9B"
    assert settings.request_settings["temperature"] == 0


def test_launch_flag_is_read_from_the_command_not_the_comments() -> None:
    """A flag named in a comment is ignored; only the server command line counts."""
    script = "# --seed 5   the comment block\nvllm serve model \\\n  --seed 0 \\\n  --port 8000\n"
    assert read_launch_flag(script, "--seed") == "0"


def test_missing_launch_flag_fails() -> None:
    """Asking for a flag the command does not set is an error, not a silent default."""
    with pytest.raises(ValueError, match="--max-num-seqs"):
        read_launch_flag("vllm serve model \\\n  --seed 0\n", "--max-num-seqs")


def test_chat_request_carries_the_pinned_settings() -> None:
    """The request asks for one token with logprobs, at the manifest's temperature and template options."""
    body = build_chat_request("question", load_server_settings(), top_logprobs=5)
    assert body["model"] == "qwen3.5-9b"
    assert body["max_tokens"] == 1
    assert body["top_logprobs"] == 5
    assert body["temperature"] == 0
    assert body["logprobs"] is True
    assert body["chat_template_kwargs"] == {"enable_thinking": False}


def test_answer_tokens_map_to_decisions() -> None:
    """Yes and no, in any case and with surrounding spaces, become True and False."""
    assert decision_from_token("yes") is True
    assert decision_from_token(" Yes") is True
    assert decision_from_token("no") is False


def test_other_answer_tokens_fail() -> None:
    """An answer that is neither yes nor no is an error rather than a guessed decision."""
    with pytest.raises(ValueError, match="neither yes nor no"):
        decision_from_token("maybe")


def test_snapshot_hash_is_sha256_of_the_text() -> None:
    """The snapshot hash is the SHA-256 of the UTF-8 text, checked against the known value for "abc"."""
    assert snapshot_hash("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_edge_prompt_contains_the_condition_and_the_frozen_state() -> None:
    """The question sent to the model includes the edge's condition and its whole snapshot."""
    edge = load_edge(SMOKE_EDGE)
    prompt = edge_prompt(edge)
    assert edge["condition"] in prompt
    assert edge["snapshot"] in prompt


def test_record_from_a_recorded_response_is_a_valid_single_shot_record() -> None:
    """One response becomes a validated single-shot record with the answer's probability and token counts."""
    edge = load_edge(SMOKE_EDGE)
    record = build_record(edge, load_recorded_response(), 0, "test-run", load_server_settings(), 12.5)
    assert record.policy.value == "single_shot"
    assert record.gate_branch.value == "single_shot"
    assert record.decision is True
    assert record.first_probability == pytest.approx(math.exp(-0.14964339137077332))
    assert record.prompt_tokens == 127
    assert record.snapshot_hash == snapshot_hash(edge["snapshot"])
    assert record.run.batch_size == 1


def test_run_writes_one_valid_record_per_replay(tmp_path: Path) -> None:
    """A run of three replays writes three schema-valid lines, numbered 0 to 2, to a new file."""
    records_path = run_replays(SMOKE_EDGE, 3, tmp_path, tmp_path / "run_log.jsonl", ask=recorded_ask)
    lines = records_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3
    replay_indexes = []
    for line in lines:
        record = DecisionRecord.model_validate_json(line)
        replay_indexes.append(record.replay_index)
    assert replay_indexes == [0, 1, 2]
    assert "3 replays, 1 distinct" in summarize(records_path)


def test_failed_run_writes_no_records_file(tmp_path: Path) -> None:
    """A run whose server fails partway through raises and leaves no records file behind."""
    calls = []

    def ask_then_fail(body: dict, endpoint: str) -> tuple[dict, float]:
        """Answer the first request from the recording, then fail as an unreachable server would."""
        calls.append(body)
        if len(calls) > 1:
            raise ConnectionError("server unreachable")
        return recorded_ask(body, endpoint)

    records_dir = tmp_path / "records"
    with pytest.raises(ConnectionError):
        run_replays(SMOKE_EDGE, 3, records_dir, tmp_path / "run_log.jsonl", ask=ask_then_fail)
    assert len(calls) == 2
    assert not records_dir.exists()
