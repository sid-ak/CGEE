"""Tests for the calibration analysis: routes, merged stages, the busy summary and the pinned arm."""

import json
import math
from pathlib import Path

import pytest
from stand_ins import reasoning_response

from cgee.calibration import busy_summary, intervals_overlap, read_cells, results, route
from cgee.pilot import VERDICT_MARKER
from cgee.schemas import AnswerFormat, Load
from cgee.serving import load_server_settings
from cgee.study import build_study_record


def record(
    edge_id: str, index: int, verdict: str | None, answer_format: AnswerFormat = AnswerFormat.REASONING
):
    """Return a pinned study record of one edge whose answer ends with the given verdict, or none."""
    tokens = ["Fine", "."]
    if verdict is not None:
        if answer_format == AnswerFormat.REASONING:
            tokens += [f" {VERDICT_MARKER}", f" {verdict}"]
        else:
            tokens = [verdict, "."]
    edge = {"edge_id": edge_id, "condition": "c", "snapshot": "s"}
    response = reasoning_response(tokens, math.log(0.6), math.log(0.4))
    return build_study_record(
        edge,
        response,
        index,
        f"run-{edge_id}",
        load_server_settings(),
        5.0,
        Load.SEQUENTIAL,
        answer_format,
        0,
    )


def write(folder: Path, name: str, records: list) -> None:
    """Write records to one records file."""
    folder.mkdir(parents=True, exist_ok=True)
    lines = []
    for item in records:
        lines.append(item.model_dump_json())
    (folder / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_route_names_no_verdict_as_its_own_route() -> None:
    """Yes, no and an answer with no verdict are three routes."""
    assert route(record("e", 0, "yes")) == "yes"
    assert route(record("e", 0, "no")) == "no"
    assert route(record("e", 0, None)) == "none"


def test_stages_merge_in_replay_order_and_a_repeat_is_refused(tmp_path: Path) -> None:
    """Two stage files form one cell in replay order; a replay index seen twice stops the analysis."""
    write(tmp_path, "b.jsonl", [record("e", 2, "no"), record("e", 3, "yes")])
    write(tmp_path, "a.jsonl", [record("e", 0, "yes"), record("e", 1, "yes")])
    cells = read_cells(tmp_path)
    indices = []
    for item in cells[("e", Load.SEQUENTIAL, AnswerFormat.REASONING)]:
        indices.append(item.replay_index)
    assert indices == [0, 1, 2, 3]
    write(tmp_path, "c.jsonl", [record("e", 3, "yes")])
    with pytest.raises(ValueError, match="replay 3 twice"):
        read_cells(tmp_path)


def test_busy_summary_counts_the_minority_and_the_flip_rate() -> None:
    """Three yes and one no: one minority answer, and a flip rate of 1 - (3*2) / (4*3) = 0.5."""
    summary = busy_summary(
        [record("e", 0, "yes"), record("e", 1, "yes"), record("e", 2, "no"), record("e", 3, "yes")]
    )
    assert summary["minority"] == 1
    assert summary["majority"] == "yes"
    assert summary["flip_rate"] == pytest.approx(0.5)


def test_intervals_overlap_at_a_shared_point() -> None:
    """Touching intervals overlap; separate ones do not."""
    assert intervals_overlap((0.1, 0.2), (0.2, 0.3))
    assert not intervals_overlap((0.1, 0.2), (0.21, 0.3))


def test_pinned_section_reports_identical_answers_and_format_disagreement(tmp_path: Path) -> None:
    """Three identical reasoning yes answers and a verdict-first no: one distinct answer, formats disagree."""
    records_dir = tmp_path / "records"
    write(
        records_dir,
        "r.jsonl",
        [record("corpus-a", 0, "yes"), record("corpus-a", 1, "yes"), record("corpus-a", 2, "yes")],
    )
    write(records_dir, "v.jsonl", [record("corpus-a", 0, "No", AnswerFormat.VERDICT_FIRST)])
    edge_path = tmp_path / "corpus-a.json"
    edge_path.write_text(
        json.dumps({"edge_id": "corpus-a", "condition": "c", "snapshot": "s"}), encoding="utf-8"
    )
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"edges": [{"edge_id": "corpus-a", "role": "corpus", "file": str(edge_path)}]}),
        encoding="utf-8",
    )
    run_log = tmp_path / "run_log.jsonl"
    run_log.write_text("", encoding="utf-8")
    text = results(records_dir, manifest, run_log)
    assert "| corpus-a | corpus | 3 | 1 | yes | no | no |" in text
