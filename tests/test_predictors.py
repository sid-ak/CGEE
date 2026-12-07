"""Tests for Experiment 7's analysis: one answer's signals, rank correlation and the edge shuffle test."""

import math

import pytest
from stand_ins import reasoning_response

from cgee.pilot import VERDICT_MARKER
from cgee.predictors import (
    answer_signals,
    average_ranks,
    edge_shuffle_test,
    mean_entropy,
    spearman,
    verdict_log_odds,
    verdict_probability,
)
from cgee.schemas import AnswerFormat, Load
from cgee.serving import load_server_settings
from cgee.study import build_study_record


def answer(verdict: str | None, yes_probability: float = 0.9, tie_at: int | None = None):
    """Return the first call of a reasoning answer, with an exact tie at one position when asked."""
    tokens = ["The", " build", " passed", "."]
    if verdict is not None:
        tokens += [f" {VERDICT_MARKER}", f" {verdict}"]
    response = reasoning_response(tokens, math.log(yes_probability), math.log(1 - yes_probability))
    if tie_at is not None:
        entry = response["choices"][0]["logprobs"]["content"][tie_at]
        entry["logprob"] = math.log(0.5)
        entry["top_logprobs"] = [
            {"token": tokens[tie_at], "logprob": math.log(0.5)},
            {"token": "x", "logprob": math.log(0.5)},
        ]
    edge = {"edge_id": "e", "condition": "c", "snapshot": "s"}
    record = build_study_record(
        edge,
        response,
        0,
        "run",
        load_server_settings(),
        5.0,
        Load.SEQUENTIAL,
        AnswerFormat.REASONING,
        0,
        alternatives=5,
    )
    return record.calls[0]


def test_verdict_log_odds_follows_the_verdict_taken() -> None:
    """Yes at 0.9 gives log 9; no at a yes probability of 0.9 gives log(1/9); no verdict gives 0."""
    assert verdict_log_odds(answer("yes", 0.9)) == pytest.approx(math.log(9))
    assert verdict_log_odds(answer("no", 0.9)) == pytest.approx(math.log(1 / 9))
    assert verdict_log_odds(answer(None)) == 0.0


def test_an_old_records_no_takes_its_probability_from_the_kept_alternatives() -> None:
    """Without a stored probability of no, a no verdict's probability is the kept alternatives' no."""
    call = answer("no", 0.2)
    old_record = call.model_copy(update={"no_probability": None})
    entry = old_record.token_alternatives[old_record.verdict_position]
    expected = 0.0
    for alternative in entry:
        if alternative.token.strip() == "no":
            expected += math.exp(alternative.logprob)
    assert verdict_probability(old_record) == pytest.approx(expected)
    assert verdict_probability(old_record) == pytest.approx(0.8)


def test_an_exact_tie_counts_as_a_near_tie_and_raises_the_entropy() -> None:
    """A tie at token 1 is one exact tie and one near-tie, and gives that position an entropy of log 2."""
    plain = answer_signals(answer("yes"))
    tied = answer_signals(answer("yes", tie_at=1))
    assert plain["exact-tie count"] == 0 and tied["exact-tie count"] == 1
    assert tied["near-tie count"] == 1
    # Five tokens precede the verdict, the "Final answer:" marker among them, and only one is torn.
    assert mean_entropy(answer("yes", tie_at=1)) == pytest.approx(math.log(2) / 5)


def test_tied_values_share_their_average_rank() -> None:
    """Values 3, 1, 3, 2 rank 3.5, 1, 3.5, 2."""
    assert average_ranks([3.0, 1.0, 3.0, 2.0]) == [3.5, 1.0, 3.5, 2.0]


def test_spearman_is_one_for_the_same_order_and_zero_for_a_flat_list() -> None:
    """Any increasing relation correlates 1; a constant list has no order to correlate."""
    assert spearman([1.0, 2.0, 3.0], [10.0, 40.0, 90.0]) == pytest.approx(1.0)
    assert spearman([1.0, 1.0, 1.0], [1.0, 2.0, 3.0]) == 0.0


def test_shuffle_test_finds_a_perfect_order_over_edges_rare_by_chance() -> None:
    """Five edges in perfect order: only about 1 shuffle in 120 matches it, so the p-value is small."""
    rates = {"a": 0.0, "b": 0.1, "c": 0.2, "d": 0.3, "e": 0.4}
    edges = ["a", "a", "b", "b", "c", "c", "d", "d", "e", "e"]
    signals = [0.0, 0.1, 1.0, 1.1, 2.0, 2.1, 3.0, 3.1, 4.0, 4.1]
    correlation, p_value = edge_shuffle_test(signals, edges, rates, 1)
    assert correlation > 0.9
    assert p_value < 0.02
    _correlation, wrong_way = edge_shuffle_test(signals, edges, rates, -1)
    assert wrong_way > 0.9
