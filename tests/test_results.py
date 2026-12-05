"""Tests for the helpers that compare the results of repeated requests."""

from cgee.results import distinct_results


def test_distinct_results_keep_first_seen_order_and_accept_lists() -> None:
    """Repeats collapse to one, in first-seen order, and results holding lists still compare."""
    results = [("yes", -0.1, [("no", -2.0)]), ("no", -0.5, []), ("yes", -0.1, [("no", -2.0)])]
    assert distinct_results(results) == [("yes", -0.1, [("no", -2.0)]), ("no", -0.5, [])]
