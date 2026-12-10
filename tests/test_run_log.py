"""Tests for the run log: what a run writes to it, the rules its entries follow, and the committed log."""

import subprocess
from pathlib import Path

import pytest
from pydantic import ValidationError
from stand_ins import SMOKE_EDGE, ask_failing_after, recorded_ask

from cgee.replay import run_replays
from cgee.run_log import code_version
from cgee.schemas import RunFinished, RunLogEntry, RunStarted, RunStatus
from cgee.serving import REPOSITORY_ROOT

COMMITTED_RUN_LOG = REPOSITORY_ROOT / "data" / "run_log.jsonl"


def read_run_log(path: Path) -> list[RunStarted | RunFinished]:
    """Return every entry of a run log, each validated against the run log entry model."""
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        entries.append(RunLogEntry.model_validate_json(line).root)
    return entries


def test_completed_run_logs_a_started_and_a_completed_entry(tmp_path: Path) -> None:
    """A completed run writes two entries for its run ID: started, then completed with its file."""
    run_log = tmp_path / "run_log.jsonl"
    records_path = run_replays(SMOKE_EDGE, 3, tmp_path / "records", run_log, ask=recorded_ask)
    started, finished = read_run_log(run_log)
    assert isinstance(started, RunStarted)
    assert isinstance(finished, RunFinished)
    assert started.run_id == finished.run_id == records_path.stem
    assert started.replays_requested == 3
    assert started.edge_file == "corpus/smoke/tests-pass.json"
    assert len(started.code_commit) == 40
    assert finished.status == RunStatus.COMPLETED
    assert finished.replays_collected == 3
    assert finished.output_file == started.output_file == str(records_path.resolve())


def test_failed_run_logs_how_far_it_got_and_why(tmp_path: Path) -> None:
    """A run that fails on its second request logs one replay collected, the error and no file."""
    run_log = tmp_path / "run_log.jsonl"
    ask, _requests = ask_failing_after(1)
    with pytest.raises(ConnectionError):
        run_replays(SMOKE_EDGE, 3, tmp_path / "records", run_log, ask=ask)
    _started, finished = read_run_log(run_log)
    assert finished.status == RunStatus.FAILED
    assert finished.replays_collected == 1
    assert finished.output_file is None
    assert finished.error == "ConnectionError: server unreachable"


def test_started_entry_is_written_before_the_first_request(tmp_path: Path) -> None:
    """The started entry is on disk before any request, so a run killed mid-way still shows up."""
    run_log = tmp_path / "run_log.jsonl"
    seen_at_first_request = []

    def ask_and_look(body: dict, endpoint: str) -> tuple[dict, float]:
        """Record what the run log held when a request was made, then answer from the recording."""
        if not seen_at_first_request:
            seen_at_first_request.extend(read_run_log(run_log))
        return recorded_ask(body, endpoint)

    run_replays(SMOKE_EDGE, 2, tmp_path / "records", run_log, ask=ask_and_look)
    assert [entry.event for entry in seen_at_first_request] == ["started"]


def finished_entry(**changes: object) -> dict:
    """Return the fields of a valid completed entry, with the given fields changed."""
    entry = {
        "run_id": "replay-x-20261205T000000Z",
        "recorded_at": "2026-12-05T00:00:05Z",
        "status": "completed",
        "replays_collected": 30,
        "output_file": "data/smoke/replay-x-20261205T000000Z.jsonl",
        "error": None,
    }
    entry.update(changes)
    return entry


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"error": "ValueError: x"}, "a completed run has no error"),
        ({"output_file": None}, "a completed run must name its output_file"),
        ({"status": "failed", "error": None, "output_file": None}, "a failed run must give the error"),
        ({"status": "failed", "error": "ValueError: x"}, "a failed run writes no records"),
        ({"backfilled": True}, "a backfilled entry must give a note"),
    ],
)
def test_finished_entry_rules(changes: dict, message: str) -> None:
    """Each rule tying a finished entry's fields together rejects an entry that breaks it."""
    RunFinished.model_validate(finished_entry())
    with pytest.raises(ValidationError, match=message):
        RunFinished.model_validate(finished_entry(**changes))


def git(root: Path, *arguments: str) -> None:
    """Run one git command in a test repository, failing the test if it fails."""
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *arguments], cwd=root, check=True)


def test_code_version_ignores_changes_under_data(tmp_path: Path) -> None:
    """New files in data/ leave the code unmodified; a change anywhere else marks it modified."""
    git(tmp_path, "init", "--quiet")
    (tmp_path / "code.py").write_text("x = 1\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "--quiet", "-m", "start")

    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "run_log.jsonl").write_text("{}\n")
    commit, modified = code_version(tmp_path)
    assert len(commit) == 40
    assert modified is False

    (tmp_path / "code.py").write_text("x = 2\n")
    assert code_version(tmp_path)[1] is True


def test_code_version_outside_a_checkout_fails_clearly(tmp_path: Path) -> None:
    """Outside a Git checkout the code version cannot be read, and the error says so."""
    with pytest.raises(RuntimeError, match="run from a Git checkout"):
        code_version(tmp_path)


def test_run_that_cannot_read_its_code_version_sends_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When git fails, the run stops before any request and writes no run log entry."""

    def no_git() -> tuple[str, bool]:
        """Fail as code_version does outside a checkout."""
        raise RuntimeError("cannot read the code version with git")

    monkeypatch.setattr("cgee.replay.code_version", no_git)
    ask, requests = ask_failing_after(3)
    run_log = tmp_path / "run_log.jsonl"
    with pytest.raises(RuntimeError):
        run_replays(SMOKE_EDGE, 3, tmp_path / "records", run_log, ask=ask)
    assert requests == []
    assert not run_log.exists()


def test_committed_run_log_is_valid_and_matches_the_records_files() -> None:
    """Every committed entry is valid, and the completed runs are exactly the records files in data/.

    Hand-written sample data in data/sample/ is not run output, so it has no runs to match.
    """
    entries = read_run_log(COMMITTED_RUN_LOG)
    started_ids = [entry.run_id for entry in entries if isinstance(entry, RunStarted)]
    assert len(started_ids) == len(set(started_ids)), "a run ID was started twice"

    completed_files = set()
    for entry in entries:
        if isinstance(entry, RunFinished):
            assert entry.run_id in started_ids, f"{entry.run_id} finished without starting"
            if entry.status == RunStatus.COMPLETED:
                completed_files.add(entry.output_file)

    records_files = set()
    sample_dir = REPOSITORY_ROOT / "data" / "sample"
    for path in (REPOSITORY_ROOT / "data").rglob("*.jsonl"):
        if path == COMMITTED_RUN_LOG or path.is_relative_to(sample_dir):
            continue
        records_files.add(str(path.relative_to(REPOSITORY_ROOT)))
    assert records_files == completed_files
