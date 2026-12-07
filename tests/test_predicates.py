"""Tests for P3's typed-predicate rewrites: every corpus edge covered, routes, and the escalation rule."""

import json
from pathlib import Path

from cgee.predicates import REWRITES, predicate_route, results, typed_rule


def test_every_corpus_edge_has_one_rewrite_entry() -> None:
    """Each of the 12 corpus edges has exactly one entry, with a rewrite or the reason it has none."""
    corpus = sorted(path.stem for path in Path("corpus/edges").glob("*.json"))
    assert sorted(rewrite.edge_id for rewrite in REWRITES) == corpus
    for rewrite in REWRITES:
        assert (rewrite.state is None) == (rewrite.preserves_meaning is None)


def test_routes_on_the_frozen_snapshots() -> None:
    """The coverage rule answers yes at 81.3%, the drift rule yes, and the fidelity rule no."""
    assert predicate_route("corpus-game-logic-coverage") is True
    assert predicate_route("corpus-drift-detected") is True
    assert predicate_route("corpus-semantic-fidelity") is False
    assert predicate_route("corpus-critical-issue-found") is None


def test_escalation_uses_only_meaning_preserving_rules() -> None:
    """An escalated decision takes a rule's route only where the rewrite preserves meaning."""
    edge = json.loads(Path("corpus/edges/corpus-game-logic-coverage.json").read_text(encoding="utf-8"))
    assert typed_rule(edge) is True
    edge = json.loads(Path("corpus/edges/corpus-changes-look-good.json").read_text(encoding="utf-8"))
    assert predicate_route(edge["edge_id"]) is False
    assert typed_rule(edge) is None


def test_results_report_the_coverage() -> None:
    """The results file counts the preserving rewrites."""
    assert "Expressiveness coverage: 3 of 12 corpus edges (25%)" in results()
