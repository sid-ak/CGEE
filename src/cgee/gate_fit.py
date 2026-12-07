"""Fit the gated policies' settings from calibration, by the gate fitting rules, and write the configuration.

Run from the repository root, once calibration and the fragility prototype are done:

    uv run python -m cgee.gate_fit --p4-gap GAP --p4-limit LIMIT --p4-load sequential
    uv run python -m cgee.gate_fit --p4-dropped "REASON"

Adding `--p5-log-odds 6` records P5's cutoff, fixed by ADR 0008, and writes configuration version 3.

The rules are in docs/experiments/07-instability-predictors.md, under Gate Fitting Rules. P2's
settings are fitted from the busy-server calibration records. Each vote is taken to follow the
route of a replay drawn at random from the edge's calibration replays, so the number of votes that
take the edge's majority route follows a binomial distribution with the edge's majority share.
P4's settings come from the fragility prototype's report and are passed in, or the reason it was
dropped. The configuration is written to `configs/gate_config.json` and the fit to
`analysis/gate_fit/results.md`.
"""

import argparse
import json
from datetime import date
from math import comb
from pathlib import Path

from cgee.calibration import busy_summary, edge_roles, read_cells
from cgee.corpus import MANIFEST_PATH as CORPUS_MANIFEST_PATH
from cgee.pilot import PILOT_MANIFEST_PATH, load_pilot_settings
from cgee.schemas import (
    AnswerFormat,
    ConfidenceSettings,
    FragilitySettings,
    GateConfig,
    InstabilitySettings,
    Load,
    ServingSetup,
)
from cgee.study import CALIBRATION_DATA_DIR

CONFIG_PATH = Path("configs/gate_config.json")
RESULTS_PATH = Path("analysis/gate_fit/results.md")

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
    """Return the chance that the other routes, together, lead the majority route by the margin or more.

    Counting every other route as one overstates the chance that any single one of them leads, so a
    margin chosen to keep this chance small is on the safe side.
    """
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


def fit_instability(
    summaries: dict[str, dict], roles: dict[str, dict]
) -> tuple[InstabilitySettings, list[str]]:
    """Return P2's fitted settings from each edge's busy-arm summary, and the lines that report the fit."""
    control_rates = []
    corpus_rates = {}
    for edge_id, summary in summaries.items():
        if roles[edge_id]["role"] == "negative control":
            control_rates.append(summary["flip_rate"])
        elif roles[edge_id]["role"] == "corpus":
            corpus_rates[edge_id] = summary["flip_rate"]
    threshold = fit_threshold(control_rates)
    gated = []
    shares = []
    for edge_id in sorted(corpus_rates):
        if corpus_rates[edge_id] > threshold:
            gated.append(edge_id)
            shares.append(summaries[edge_id]["minority"] / summaries[edge_id]["replays"])
    votes = fit_resample_count(shares)
    margin = fit_margin(votes, shares)
    settings = InstabilitySettings(
        threshold=threshold,
        resample_count=votes,
        settlement_margin=margin,
        edge_flip_rates=corpus_rates,
        gated_edges=gated,
    )
    calls = expected_calls(votes, len(gated), len(corpus_rates))
    bound = cost_bound(votes)
    verdict = "met" if calls <= bound else "not met"
    lines = [
        f"- Threshold: {threshold:.4f}, the largest flip rate of the {len(control_rates)} negative controls.",
        f"- Gated corpus edges: {len(gated)} of {len(corpus_rates)}"
        + (f": {', '.join(gated)}." if gated else "."),
        f"- Resample count k: {votes}. Settlement margin: {margin}.",
        f"- Cost check: {calls:.2f} expected calls per transition against 40% of the uniform-resampling "
        "bound, "
        f"{bound:.2f}: {verdict}.",
    ]
    return settings, lines


def main() -> None:
    """Fit P2 from the calibration records, take P4's settings or drop reason, and write the configuration."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--records-dir", type=Path, default=CALIBRATION_DATA_DIR, help="calibration records")
    parser.add_argument("--p4-gap", type=float, help="P4's near-tie gap, from the fragility report")
    parser.add_argument("--p4-limit", type=int, help="P4's branch limit, 0 for every near-tie")
    parser.add_argument("--p4-load", choices=["sequential", "constant"], help="where P4's branches run")
    parser.add_argument("--p4-dropped", help="why P4 was dropped, instead of its settings")
    parser.add_argument("--p5-log-odds", type=float, help="P5's cutoff on verdict log-odds, from ADR 0008")
    parser.add_argument("--config-id", default="calibration-1", help="identifier decision records cite")
    parser.add_argument("--config", type=Path, default=CONFIG_PATH, help="gate configuration to write")
    parser.add_argument("--results", type=Path, default=RESULTS_PATH, help="fit report to write")
    arguments = parser.parse_args()

    cells = read_cells(arguments.records_dir)
    roles = edge_roles(CORPUS_MANIFEST_PATH)
    summaries = {}
    for (edge_id, load, answer_format), records in cells.items():
        if load == Load.CONSTANT and answer_format == AnswerFormat.REASONING and edge_id in roles:
            summaries[edge_id] = busy_summary(records)
    instability, lines = fit_instability(summaries, roles)
    fragility = None
    if arguments.p4_dropped is None:
        if arguments.p4_gap is None or arguments.p4_limit is None or arguments.p4_load is None:
            parser.error("give P4's --p4-gap, --p4-limit and --p4-load, or --p4-dropped")
        fragility = FragilitySettings(
            near_tie_gap=arguments.p4_gap,
            branch_limit=arguments.p4_limit,
            branch_load=Load(arguments.p4_load),
        )
    confidence = None
    schema_version = 2
    if arguments.p5_log_odds is not None:
        confidence = ConfidenceSettings(log_odds_threshold=arguments.p5_log_odds)
        schema_version = 3
    settings = load_pilot_settings()
    config = GateConfig(
        schema_version=schema_version,
        config_id=arguments.config_id,
        fitted_on=date.today(),
        fitted_for=ServingSetup(
            model=settings.model_repository,
            model_revision=settings.model_revision,
            serving_manifest=PILOT_MANIFEST_PATH,
            batch_size=settings.batch_size,
        ),
        instability=instability,
        fragility=fragility,
        fragility_dropped=arguments.p4_dropped,
        confidence=confidence,
    )
    arguments.config.write_text(json.dumps(config.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")
    if fragility is None:
        lines.append(f"- P4: dropped. {arguments.p4_dropped}")
    else:
        lines.append(
            f"- P4: near-tie gap {fragility.near_tie_gap}, branch limit {fragility.branch_limit}, "
            f"branches on the {fragility.branch_load.value} load."
        )
    if confidence is not None:
        lines.append(
            f"- P5: a first answer with verdict log-odds below {confidence.log_odds_threshold} is resampled, "
            "with P2's k and margin (ADR 0008)."
        )
    text = (
        "\n".join(
            [
                "# Gate Fit",
                "",
                "Generated by `uv run python -m cgee.gate_fit`, by the gate fitting rules of Experiment 7. "
                "Do not edit by hand.",
                "",
                f"Configuration `{arguments.config_id}`, written to `{arguments.config.as_posix()}`.",
                "",
            ]
            + lines
        )
        + "\n"
    )
    arguments.results.parent.mkdir(parents=True, exist_ok=True)
    arguments.results.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
