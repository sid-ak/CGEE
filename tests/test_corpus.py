"""Tests for the frozen corpus: the edge schema, the check against the harvest's draw, and the manifest."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from cgee.corpus import (
    MANIFEST_PATH,
    build_manifest,
    check_corpus,
    current_manifest,
    load_corpus_edges,
)
from cgee.schemas import CorpusEdge

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


def routing_point(identifier: str, yes: str) -> dict:
    """Return a harvested routing point with a yes edge and a no edge."""
    return {
        "id": identifier,
        "url": f"https://example.com/{identifier}",
        "edges": [
            {"to": "next", "label": "", "condition": yes},
            {"to": "back", "label": "", "condition": "other"},
        ],
    }


def small_harvest() -> tuple[list[dict], list[dict]]:
    """Return a classification of one judgment and one quoted predicate-like condition, and their points."""
    points = [
        routing_point("a/one/f.dot:1:judge", "outcome=success"),
        routing_point("b/two/f.dot:1:check", "outcome=success"),
    ]
    entries = [
        {
            "class": "judgment",
            "points": ["a/one/f.dot:1:judge"],
            "decisive_text": "Return success if it is good.",
            "yes": "outcome=success",
        },
        {
            "class": "predicate-like",
            "points": ["b/two/f.dot:1:check"],
            "decisive_text": "Emit PASS if tests pass.",
        },
    ]
    return entries, points


def corpus_edge(**changes: str) -> CorpusEdge:
    """Return the corpus edge for the small harvest's judgment, with any field changed."""
    fields = {
        "edge_id": "corpus-good",
        "role": "corpus",
        "source": "a/one/f.dot:1:judge",
        "source_url": "https://example.com/a/one/f.dot:1:judge",
        "decisive_text": "Return success if it is good.",
        "yes_route": "outcome=success",
        "condition": "It is good.",
        "snapshot": "some state\n",
        "author_answer": "in question",
        "author_note": "Evidence both ways.",
    }
    fields.update(changes)
    return CorpusEdge.model_validate(fields)


def control_edge(**changes: str) -> CorpusEdge:
    """Return the negative control for the small harvest's predicate-like condition, with changes."""
    fields = {
        "edge_id": "control-tests",
        "role": "negative control",
        "source": "b/two/f.dot:1:check",
        "source_url": "https://example.com/b/two/f.dot:1:check",
        "decisive_text": "Emit PASS if tests pass.",
        "yes_route": "outcome=success",
        "condition": "Tests pass.",
        "snapshot": "3 passed\n",
        "author_answer": "yes",
        "author_note": "All pass.",
    }
    fields.update(changes)
    return CorpusEdge.model_validate(fields)


def test_matching_edges_have_no_problems() -> None:
    """A corpus edge and a control that are exactly what was drawn pass the check."""
    entries, points = small_harvest()
    assert check_corpus([corpus_edge()], [control_edge()], entries, points) == []


@pytest.mark.parametrize(
    ("corpus", "controls", "problem"),
    [
        ([], [control_edge()], "was drawn but has no edge file"),
        ([corpus_edge(decisive_text="Return success.")], [control_edge()], "decisive text differs"),
        ([corpus_edge(yes_route="other")], [control_edge()], "yes route differs"),
        ([corpus_edge()], [control_edge(yes_route="outcome=missing")], "is not an edge of"),
        ([corpus_edge()], [control_edge(author_answer="no")], "written for no, drawn for yes"),
        ([corpus_edge()], [control_edge(source_url="https://elsewhere")], "source link differs"),
        ([corpus_edge(), corpus_edge(edge_id="corpus-again")], [control_edge()], "more than one edge file"),
        ([corpus_edge(source="c/three/f.dot:1:x")], [control_edge()], "was not drawn"),
    ],
)
def test_check_reports_each_mismatch(
    corpus: list[CorpusEdge], controls: list[CorpusEdge], problem: str
) -> None:
    """Missing, misquoted, misrouted, miswritten, unlinked, doubled and undrawn edges are each reported."""
    entries, points = small_harvest()
    problems = check_corpus(corpus, controls, entries, points)
    assert any(problem in line for line in problems), problems


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"author_answer": "yes"}, "leaves its condition in question"),
        ({"edge_id": "control-good"}, "starts with corpus-"),
        ({"snapshot": "x" * 3001}, "at most 3000 characters"),
    ],
)
def test_schema_rejects_an_edge_that_breaks_the_rules(changes: dict, message: str) -> None:
    """A corpus edge written for an answer, misnamed or too long fails validation."""
    with pytest.raises(ValidationError, match=message):
        corpus_edge(**changes)


def test_a_control_must_settle_its_condition() -> None:
    """A negative control written as in question fails validation."""
    with pytest.raises(ValidationError, match="settles its condition"):
        control_edge(author_answer="in question")


def test_edge_files_are_named_after_their_edge(tmp_path: Path) -> None:
    """A file whose name differs from its edge identifier is refused."""
    (tmp_path / "wrong-name.json").write_text(corpus_edge().model_dump_json(), encoding="utf-8")
    with pytest.raises(ValueError, match="named after its edge"):
        load_corpus_edges(tmp_path)


def write_edges(folder: Path, edges: list[CorpusEdge]) -> None:
    """Write each edge to its own file in a folder, named after the edge."""
    folder.mkdir(parents=True, exist_ok=True)
    for edge in edges:
        (folder / f"{edge.edge_id}.json").write_text(edge.model_dump_json(indent=2), encoding="utf-8")


def manifest_for(tmp_path: Path, corpus: list[CorpusEdge]) -> dict:
    """Write the given corpus edges, one control and a positive control, and return their manifest."""
    edges_dir = tmp_path / "edges"
    controls_dir = tmp_path / "controls"
    write_edges(edges_dir, corpus)
    write_edges(controls_dir, [control_edge()])
    positive = tmp_path / "positive.json"
    positive.write_text(
        json.dumps({"edge_id": "pilot-x", "condition": "c", "snapshot": "s"}), encoding="utf-8"
    )
    return build_manifest(corpus, [control_edge()], edges_dir, controls_dir, positive)


@pytest.mark.parametrize(
    ("changes", "snapshot_changes"),
    [({"snapshot": "other state\n"}, True), ({"condition": "It is fine."}, False)],
)
def test_manifest_changes_with_any_field_of_an_edge(
    tmp_path: Path, changes: dict, snapshot_changes: bool
) -> None:
    """A changed snapshot or a reworded question changes that edge's file hash and the set hash."""
    before = manifest_for(tmp_path / "before", [corpus_edge()])
    after = manifest_for(tmp_path / "after", [corpus_edge(**changes)])
    changed = before["edges"][0]["snapshot_sha256"] != after["edges"][0]["snapshot_sha256"]
    assert changed == snapshot_changes
    assert before["edges"][0]["file_sha256"] != after["edges"][0]["file_sha256"]
    assert before["edges"][1]["file_sha256"] == after["edges"][1]["file_sha256"]
    assert before["set_sha256"] != after["set_sha256"]


def test_committed_corpus_is_the_draw_and_matches_its_manifest(monkeypatch: pytest.MonkeyPatch) -> None:
    """The committed edge files are exactly what the harvest drew, and the manifest is their current hash."""
    monkeypatch.chdir(REPOSITORY_ROOT)
    manifest = current_manifest()
    assert json.loads(MANIFEST_PATH.read_text(encoding="utf-8")) == manifest
    roles = []
    for row in manifest["edges"]:
        roles.append(row["role"])
    assert roles.count("corpus") == 12
    assert roles.count("negative control") == 6
    assert roles.count("positive control") == 1


def test_a_boundary_edge_is_named_for_its_role_and_may_take_any_answer() -> None:
    """A boundary edge needs the boundary- prefix, and may be written for yes, no or in question."""
    for answer in ("yes", "no", "in question"):
        corpus_edge(role="boundary", edge_id="boundary-good-1", author_answer=answer)
    with pytest.raises(ValidationError, match="starts with boundary-"):
        corpus_edge(role="boundary", edge_id="corpus-good")
