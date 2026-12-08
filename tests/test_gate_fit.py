"""Tests for the instability-gated policy's fitting: vote probabilities, threshold, k, margin and cost."""

import pytest

from cgee.gate_fit import (
    cost_bound,
    expected_calls,
    fit_instability,
    fit_margin,
    fit_resample_count,
    fit_threshold,
    majority_probability,
    wrong_settle_probability,
)
from cgee.schemas import GateConfig


def test_majority_probability_matches_a_hand_count() -> None:
    """Three votes at a majority share of 0.8: 0.8^3 + 3 * 0.8^2 * 0.2 = 0.896."""
    assert majority_probability(3, 0.8) == pytest.approx(0.896)


def test_wrong_settle_probability_counts_only_leads_of_the_margin() -> None:
    """Three votes at minority share 0.2: a lead of 1 has chance 0.104, a lead of 3 has 0.008."""
    assert wrong_settle_probability(3, 0.2, 1) == pytest.approx(0.104)
    assert wrong_settle_probability(3, 0.2, 3) == pytest.approx(0.008)


def test_threshold_is_the_largest_control_flip_rate() -> None:
    """The threshold is the highest negative control's flip rate, and 0 with none."""
    assert fit_threshold([0.0, 0.04, 0.02]) == 0.04
    assert fit_threshold([]) == 0.0


def test_resample_count_is_the_smallest_that_reaches_the_target() -> None:
    """At a minority share of 0.1, 3 votes reach 0.972; at 0.25, 5 votes reach 0.896 and 7 reach 0.929."""
    assert fit_resample_count([0.1]) == 3
    assert fit_resample_count([0.1, 0.25]) == 7
    assert fit_resample_count([0.45]) == 9


def test_margin_is_the_smallest_lead_that_keeps_wrong_settles_rare() -> None:
    """With 3 votes and a minority share of 0.2, a lead of 1 settles wrongly 10.4% of the time.

    A lead of 2 already needs all three votes, 0.8%, so 2 is the smallest margin that is safe enough.
    """
    assert fit_margin(3, [0.2]) == 2
    assert fit_margin(3, [0.05]) == 1


def test_cost_compares_expected_calls_with_the_bound() -> None:
    """With k = 5 on 3 of 12 edges, 2.25 calls per transition against 40% of 6, 2.4."""
    assert expected_calls(5, 3, 12) == pytest.approx(2.25)
    assert cost_bound(5) == pytest.approx(2.4)


def version_2(changes: dict) -> dict:
    """Return a version 2 gate configuration's fields, with changes applied."""
    fields = {
        "schema_version": 2,
        "config_id": "test",
        "fitted_on": "2026-12-07",
        "fitted_for": {
            "model": "m",
            "model_revision": "r",
            "serving_manifest": "configs/x.yaml",
            "batch_size": 16,
        },
        "instability": {
            "threshold": 0.04,
            "resample_count": 5,
            "settlement_margin": 3,
            "edge_flip_rates": {"a": 0.3, "b": 0.0},
            "gated_edges": ["a"],
        },
        "fragility": {"near_tie_gap": 0.25, "branch_limit": 4, "branch_load": "sequential"},
    }
    fields.update(changes)
    return fields


def test_version_2_configuration_validates() -> None:
    """A configuration with both policies' settings is valid."""
    GateConfig.model_validate(version_2({}))


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"fragility": None}, "either fragility settings or the reason P4 was dropped"),
        ({"fragility_dropped": "no separation"}, "either fragility settings or the reason P4 was dropped"),
        ({"band_lower": 0.5}, "belong to version 1 only"),
        ({"instability": None}, "has the instability-gated settings"),
        ({"confidence": {"log_odds_threshold": 6.0}}, "confidence belongs to version 3 only"),
        ({"schema_version": 3}, "has the confidence-gated setting"),
    ],
)
def test_version_2_rules(changes: dict, message: str) -> None:
    """Version 2 needs P2's settings and one of P4's settings or drop reason; P5's cutoff is version 3's."""
    with pytest.raises(ValueError, match=message):
        GateConfig.model_validate(version_2(changes))


def test_version_3_configuration_validates() -> None:
    """Version 3 adds P5's cutoff to version 2's settings."""
    GateConfig.model_validate(version_2({"schema_version": 3, "confidence": {"log_odds_threshold": 6.0}}))


def test_gated_edges_must_be_those_above_the_threshold() -> None:
    """Listing an edge below the threshold as gated is refused."""
    fields = version_2({})
    fields["instability"]["gated_edges"] = ["a", "b"]
    with pytest.raises(ValueError, match="above the threshold"):
        GateConfig.model_validate(fields)


def summary(flip_rate: float, minority: int, replays: int = 50) -> dict:
    """Return a busy-arm summary with the given flip rate and minority answers."""
    return {"flip_rate": flip_rate, "minority": minority, "replays": replays}


def test_fit_gates_only_corpus_edges_above_every_negative_control() -> None:
    """Controls up to 0.04: the corpus edge at 0.3 is gated, the one at 0.02 is not, and the fit is valid."""
    summaries = {
        "corpus-shaky": summary(0.3, 9),
        "corpus-steady": summary(0.02, 1),
        "control-a": summary(0.04, 1),
        "control-b": summary(0.0, 0),
        "pilot-positive": summary(0.4, 12),
    }
    roles = {
        "corpus-shaky": {"role": "corpus"},
        "corpus-steady": {"role": "corpus"},
        "control-a": {"role": "negative control"},
        "control-b": {"role": "negative control"},
        "pilot-positive": {"role": "positive control"},
    }
    settings, lines = fit_instability(summaries, roles)
    assert settings.threshold == 0.04
    assert settings.gated_edges == ["corpus-shaky"]
    assert set(settings.edge_flip_rates) == {"corpus-shaky", "corpus-steady"}
    # A minority share of 9 in 50 is 0.18: three votes take the majority 0.914 of the time.
    assert settings.resample_count == fit_resample_count([0.18]) == 3
    assert any("Cost check" in line for line in lines)


def test_with_nothing_gated_the_fit_is_the_smallest_vote() -> None:
    """No corpus edge above the controls: k is 3, the margin 1, and no edge is gated."""
    summaries = {"corpus-a": summary(0.0, 0), "control-a": summary(0.0, 0)}
    roles = {"corpus-a": {"role": "corpus"}, "control-a": {"role": "negative control"}}
    settings, _lines = fit_instability(summaries, roles)
    assert settings.gated_edges == []
    assert (settings.resample_count, settings.settlement_margin) == (3, 1)
