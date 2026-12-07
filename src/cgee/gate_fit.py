"""Fit the instability-gated policy's settings from calibration flip rates, by the gate fitting rules.

The rules are in docs/experiments/07-instability-predictors.md, under Gate Fitting Rules. Each vote
is taken to follow the route of a replay drawn at random from the edge's calibration replays, so the
number of votes that take the edge's majority route follows a binomial distribution with the edge's
majority share.
"""

from math import comb

# The resample counts tried, smallest first.
RESAMPLE_COUNTS = [3, 5, 7, 9]

# A gated edge's vote must take its calibration majority route at least this often.
MAJORITY_TARGET = 0.9

# A vote may settle on another route than the calibration majority at most this often.
WRONG_SETTLE_LIMIT = 0.05


def binomial_probability(trials: int, successes: int, probability: float) -> float:
    """Return the binomial chance of exactly `successes` in `trials` tries."""
    return comb(trials, successes) * probability**successes * (1 - probability) ** (trials - successes)


def majority_probability(votes: int, majority_share: float) -> float:
    """Return the chance that more than half of the votes take the majority route."""
    total = 0.0
    for majority_votes in range(votes + 1):
        if 2 * majority_votes > votes:
            total += binomial_probability(votes, majority_votes, majority_share)
    return total


def wrong_settle_probability(votes: int, minority_share: float, margin: int) -> float:
    """Return the chance that the other routes, together, lead the majority route by the margin or more."""
    total = 0.0
    for minority_votes in range(votes + 1):
        lead = minority_votes - (votes - minority_votes)
        if lead >= margin:
            total += binomial_probability(votes, minority_votes, minority_share)
    return total


def fit_threshold(control_flip_rates: list[float]) -> float:
    """Return the threshold: the largest flip rate among the negative controls, or 0 when there are none."""
    threshold = 0.0
    for rate in control_flip_rates:
        if rate > threshold:
            threshold = rate
    return threshold


def fit_resample_count(minority_shares: list[float]) -> int:
    """Return the smallest k that takes every gated edge's majority route often enough."""
    for votes in RESAMPLE_COUNTS:
        enough = True
        for share in minority_shares:
            if majority_probability(votes, 1 - share) < MAJORITY_TARGET:
                enough = False
        if enough:
            return votes
    return RESAMPLE_COUNTS[-1]


def fit_margin(votes: int, minority_shares: list[float]) -> int:
    """Return the smallest lead, up to k, at which no gated edge's vote settles on another route too often."""
    for margin in range(1, votes + 1):
        safe = True
        for share in minority_shares:
            if wrong_settle_probability(votes, share, margin) > WRONG_SETTLE_LIMIT:
                safe = False
        if safe:
            return margin
    return votes


def expected_calls(votes: int, gated_edges: int, corpus_edges: int) -> float:
    """Return the mean calls per transition across the corpus: one, plus k for the share of gated edges."""
    return 1 + votes * gated_edges / corpus_edges


def cost_bound(votes: int) -> float:
    """Return 40% of the uniform-resampling bound of k + 1 calls per transition."""
    return 0.4 * (votes + 1)
