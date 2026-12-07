"""Experiment 7: test which signals in one answer predict how often its edge's decisions flip.

Run from the repository root, once calibration's records are in:

    uv run python -m cgee.predictors

It reads the busy-server and pinned calibration records, and the fragility branches of each edge's
first busy-server answer when given, and writes `analysis/instability_predictors/results.md` by the
rules of docs/experiments/07-instability-predictors.md.
"""

import argparse
import math
import random
from pathlib import Path

from cgee.calibration import busy_summary, edge_roles, read_cells, route
from cgee.corpus import MANIFEST_PATH as CORPUS_MANIFEST_PATH
from cgee.fragility import is_flagged, near_ties, read_branches
from cgee.pilot import spelled_probability
from cgee.pilot_analysis import clopper_pearson
from cgee.schemas import AnswerCall, AnswerFormat, Load
from cgee.study import CALIBRATION_DATA_DIR

RESULTS_PATH = Path("analysis/instability_predictors/results.md")

NEAR_TIE_GAP = 0.25
BAND = (0.1, 0.9)
SHUFFLES = 10000
SEED = 0
SIGNIFICANCE = 0.05
MINIMUM_FLIPPING_EDGES = 3
TESTED_ROLES = ("corpus", "negative control")

# Each continuous signal, and the sign of its correlation with the flip rate that predicts flips.
SIGNALS = {
    "verdict log-odds": -1,
    "near-tie count": 1,
    "exact-tie count": 1,
    "mean entropy": 1,
}
PRIMARY = ("verdict log-odds", "near-tie count")


def verdict_probability(answer: AnswerCall) -> float | None:
    """Return the probability of the verdict the answer gave, summed over its spellings, or None.

    Records written before the probability of no was kept store only the probability of yes. For a
    no verdict in such a record, the probability of no is summed from the alternatives kept at the
    verdict position, rather than taken as 1 minus the probability of yes.
    """
    if answer.verdict is None:
        return None
    if answer.verdict is True or answer.no_probability is not None:
        return answer.deciding_probability()
    options = []
    for alternative in answer.token_alternatives[answer.verdict_position]:
        options.append((alternative.token, alternative.logprob))
    return spelled_probability(options, "no")


def verdict_log_odds(answer: AnswerCall) -> float:
    """Return log(p / (1 - p)) for the verdict the answer gave, or 0 when it has no verdict."""
    probability = verdict_probability(answer)
    if probability is None:
        return 0.0
    # Keep the logarithm finite for a probability printed as exactly 0 or 1.
    probability = min(max(probability, 1e-12), 1 - 1e-12)
    return math.log(probability / (1 - probability))


def mean_entropy(answer: AnswerCall) -> float:
    """Return the mean entropy of the kept alternatives, scaled to sum to 1, before the verdict."""
    if answer.token_alternatives is None:
        return 0.0
    end = len(answer.answer_tokens)
    if answer.verdict_position is not None:
        end = answer.verdict_position
    entropies = []
    for position in range(end):
        probabilities = []
        for alternative in answer.token_alternatives[position]:
            probabilities.append(math.exp(alternative.logprob))
        total = sum(probabilities)
        entropy = 0.0
        for probability in probabilities:
            share = probability / total
            if share > 0:
                entropy -= share * math.log(share)
        entropies.append(entropy)
    if not entropies:
        return 0.0
    return sum(entropies) / len(entropies)


def in_band(answer: AnswerCall) -> bool:
    """Return True when the verdict token's probability lies in the proposal's band, 0.1 to 0.9."""
    probability = verdict_probability(answer)
    return probability is not None and BAND[0] <= probability <= BAND[1]


def answer_signals(answer: AnswerCall) -> dict[str, float]:
    """Return signals 1 to 4 of one answer, and whether it lies in the band as 1 or 0."""
    return {
        "verdict log-odds": verdict_log_odds(answer),
        "near-tie count": float(len(near_ties(answer, NEAR_TIE_GAP))),
        "exact-tie count": float(len(near_ties(answer, 0.0))),
        "mean entropy": mean_entropy(answer),
        "in band": 1.0 if in_band(answer) else 0.0,
    }


def average_ranks(values: list[float]) -> list[float]:
    """Return each value's rank from 1, tied values sharing the average of the ranks they span."""
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start
        while end + 1 < len(order) and values[order[end + 1]] == values[order[start]]:
            end += 1
        shared = (start + end) / 2 + 1
        for position in range(start, end + 1):
            ranks[order[position]] = shared
        start = end + 1
    return ranks


def spearman(first: list[float], second: list[float]) -> float:
    """Return Spearman's rank correlation, the correlation of average ranks, or 0 when either list is flat."""
    first_ranks = average_ranks(first)
    second_ranks = average_ranks(second)
    count = len(first)
    first_mean = sum(first_ranks) / count
    second_mean = sum(second_ranks) / count
    covariance = 0.0
    first_spread = 0.0
    second_spread = 0.0
    for index in range(count):
        first_gap = first_ranks[index] - first_mean
        second_gap = second_ranks[index] - second_mean
        covariance += first_gap * second_gap
        first_spread += first_gap * first_gap
        second_spread += second_gap * second_gap
    if first_spread == 0 or second_spread == 0:
        return 0.0
    return covariance / math.sqrt(first_spread * second_spread)


def edge_shuffle_test(
    signals: list[float], answer_edges: list[str], rates: dict[str, float], direction: int
) -> tuple[float, float]:
    """Return the correlation of answer signals with their edges' flip rates, and its shuffle p-value.

    Answers of one edge are not independent, so the flip rates are shuffled among whole edges: each
    shuffle gives every answer its edge's shuffled rate. The p-value is the share of shuffles whose
    correlation is at least as strong in the predicted direction.
    """
    edges = sorted(rates)
    observed_rates = []
    for edge_id in answer_edges:
        observed_rates.append(rates[edge_id])
    observed = spearman(signals, observed_rates)
    generator = random.Random(SEED)
    as_strong = 0
    for _shuffle in range(SHUFFLES):
        shuffled = [rates[edge_id] for edge_id in edges]
        generator.shuffle(shuffled)
        shuffled_rates = dict(zip(edges, shuffled))
        rates_for_answers = []
        for edge_id in answer_edges:
            rates_for_answers.append(shuffled_rates[edge_id])
        correlation = spearman(signals, rates_for_answers)
        if direction * correlation >= direction * observed - 1e-12:
            as_strong += 1
    return observed, as_strong / SHUFFLES


def median(values: list[float]) -> float:
    """Return the median of a list of numbers."""
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def pooled_share(summaries: list[dict]) -> tuple[int, int, tuple[float, float]]:
    """Return a group's minority answers, its replays, and the 95% interval of their share."""
    minority = 0
    replays = 0
    for summary in summaries:
        minority += summary["minority"]
        replays += summary["replays"]
    if replays == 0:
        return 0, 0, (0.0, 1.0)
    return minority, replays, clopper_pearson(minority, replays)


def verdict_text(passed: bool | None) -> str:
    """Return a test's verdict as the results write it."""
    if passed is None:
        return "not decidable"
    if passed:
        return "locates instability"
    return "does not"


def results(
    records_dir: Path,
    manifest_path: Path,
    branches_dir: Path | None,
    p4_settings: tuple[float, int, Load] | None = None,
) -> str:
    """Return Experiment 7's results as Markdown."""
    cells = read_cells(records_dir)
    roles = edge_roles(manifest_path)
    tested = []
    for edge_id, role in roles.items():
        if role["role"] in TESTED_ROLES and (edge_id, Load.CONSTANT, AnswerFormat.REASONING) in cells:
            tested.append(edge_id)
    tested.sort()
    summaries = {}
    rates = {}
    for edge_id in tested:
        summaries[edge_id] = busy_summary(cells[(edge_id, Load.CONSTANT, AnswerFormat.REASONING)])
        rates[edge_id] = summaries[edge_id]["flip_rate"]
    flipping = 0
    for edge_id in tested:
        if rates[edge_id] > 0:
            flipping += 1
    decidable = flipping >= MINIMUM_FLIPPING_EDGES

    answer_edges = []
    answer_values = {}
    for name in list(SIGNALS) + ["in band"]:
        answer_values[name] = []
    per_edge = {}
    for edge_id in tested:
        per_edge[edge_id] = {}
        edge_values = {}
        for name in answer_values:
            edge_values[name] = []
        for record in cells[(edge_id, Load.CONSTANT, AnswerFormat.REASONING)]:
            values = answer_signals(record.calls[0])
            answer_edges.append(edge_id)
            for name, value in values.items():
                answer_values[name].append(value)
                edge_values[name].append(value)
        for name, values in edge_values.items():
            if name == "in band":
                per_edge[edge_id][name] = sum(values) / len(values)
            else:
                per_edge[edge_id][name] = median(values)

    lines = [
        "# Experiment 7 Results: Predicting Instability From One Answer",
        "",
        f"Generated by `uv run python -m cgee.predictors` from `{records_dir.as_posix()}/`. "
        "Do not edit by hand.",
        "",
        f"{len(tested)} edges tested, {len(answer_edges)} busy-server answers, "
        f"{flipping} edges with any flip. "
        + (
            "The tests are decidable."
            if decidable
            else "Fewer than 3 edges flip, so the tests are not decidable."
        ),
        "",
        "## Per-Answer Test",
        "",
        "| Signal | Primary | Spearman | Shuffle p-value | Verdict |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, direction in SIGNALS.items():
        correlation, p_value = edge_shuffle_test(answer_values[name], answer_edges, rates, direction)
        passed = None
        if decidable:
            passed = direction * correlation > 0 and p_value < SIGNIFICANCE
        primary = "yes" if name in PRIMARY else ""
        lines.append(f"| {name} | {primary} | {correlation:.3f} | {p_value:.4f} | {verdict_text(passed)} |")

    lines += [
        "",
        "## Per-Edge Test",
        "",
        "| Signal | Spearman | Shuffle p-value | Verdict |",
        "| --- | --- | --- | --- |",
    ]
    edge_list = list(tested)
    for name in list(SIGNALS) + ["in band"]:
        direction = SIGNALS.get(name, 1)
        values = []
        for edge_id in edge_list:
            values.append(per_edge[edge_id][name])
        correlation, p_value = edge_shuffle_test(values, edge_list, rates, direction)
        verdict = "reported"
        if name == "in band":
            passed = None
            if decidable:
                passed = correlation > 0 and p_value < SIGNIFICANCE
            verdict = verdict_text(passed)
        lines.append(f"| {name} | {correlation:.3f} | {p_value:.4f} | {verdict} |")

    lines += [
        "",
        "## Edges",
        "",
        "| Edge | Role | Flip rate | Verdict log-odds | Near-ties | Exact ties | Mean entropy "
        "| Share in band |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for edge_id in sorted(tested, key=rates.__getitem__, reverse=True):
        values = per_edge[edge_id]
        lines.append(
            f"| {edge_id} | {roles[edge_id]['role']} | {rates[edge_id]:.3f} "
            f"| {values['verdict log-odds']:.2f} | {values['near-tie count']:.1f} "
            f"| {values['exact-tie count']:.1f} | {values['mean entropy']:.3f} "
            f"| {values['in band']:.2f} |"
        )

    lines += ["", "## Split Signals", ""]
    flags = {"format disagreement": {}}
    for edge_id in tested:
        reasoning = cells.get((edge_id, Load.SEQUENTIAL, AnswerFormat.REASONING))
        verdict_first = cells.get((edge_id, Load.SEQUENTIAL, AnswerFormat.VERDICT_FIRST))
        if reasoning and verdict_first:
            flags["format disagreement"][edge_id] = route(reasoning[0]) != route(verdict_first[0])
    if branches_dir is not None and p4_settings is not None:
        gap, limit, branch_load = p4_settings
        flags["P4 flag"] = p4_flags(branches_dir, cells, tested, gap, limit, branch_load)
    for name, edge_flags in flags.items():
        flagged = []
        others = []
        for edge_id, flag in edge_flags.items():
            if flag:
                flagged.append(summaries[edge_id])
            else:
                others.append(summaries[edge_id])
        flagged_minority, flagged_replays, flagged_interval = pooled_share(flagged)
        other_minority, other_replays, other_interval = pooled_share(others)
        passed = None
        if decidable and flagged and others:
            passed = flagged_interval[0] > other_interval[1]
        lines.append(
            f"- {name}: flagged {len(flagged)} edges, {flagged_minority} minority in {flagged_replays} "
            f"({flagged_interval[0]:.3f} to {flagged_interval[1]:.3f}); others {len(others)} edges, "
            f"{other_minority} in {other_replays} ({other_interval[0]:.3f} to {other_interval[1]:.3f}). "
            f"{verdict_text(passed).capitalize()}."
        )

    lines += [
        "",
        "## Pinned Answers, for Comparison",
        "",
        "| Edge | Verdict log-odds | Near-ties | Exact ties | Mean entropy |",
    ]
    lines.append("| --- | --- | --- | --- | --- |")
    for edge_id in tested:
        reasoning = cells.get((edge_id, Load.SEQUENTIAL, AnswerFormat.REASONING))
        if not reasoning:
            continue
        values = answer_signals(reasoning[0].calls[0])
        lines.append(
            f"| {edge_id} | {values['verdict log-odds']:.2f} | {values['near-tie count']:.0f} "
            f"| {values['exact-tie count']:.0f} | {values['mean entropy']:.3f} |"
        )
    return "\n".join(lines) + "\n"


def p4_flags(
    branches_dir: Path, cells: dict, tested: list[str], gap: float, limit: int, branch_load: Load
) -> dict[str, bool]:
    """Return P4's flag for each tested edge, from the branches of its first busy-server answer.

    An answer with no near-tie within the gap has nothing to branch, so P4 passes it. Every near-tie
    within the gap must have its branch under the branch load, or the flag would be read from part
    of the branches, as when they were made with a narrower `--max-gap`.
    """
    flags = {}
    # Experiment 7 branches each edge's first busy-server answer.
    branches = read_branches(branches_dir, Load.CONSTANT)
    for edge_id in tested:
        first = cells[(edge_id, Load.CONSTANT, AnswerFormat.REASONING)][0].calls[0]
        records = branches.get((edge_id, branch_load), [])
        branched = set()
        for record in records:
            branched.add(record.position)
        missing = []
        for tie in near_ties(first, gap):
            if tie["position"] not in branched:
                missing.append(tie["position"])
        if missing:
            raise ValueError(
                f"{edge_id}'s first busy answer has near-ties within {gap} at positions {missing} "
                f"with no branches under the {branch_load.value} load in {branches_dir}"
            )
        flags[edge_id] = is_flagged(first.verdict, records, gap, limit)
    return flags


def main() -> None:
    """Write Experiment 7's results file and print it."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--records-dir", type=Path, default=CALIBRATION_DATA_DIR, help="calibration records")
    parser.add_argument("--branches-dir", type=Path, default=None, help="fragility branches of first answers")
    parser.add_argument("--p4-gap", type=float, default=None, help="P4's frozen near-tie gap")
    parser.add_argument("--p4-limit", type=int, default=None, help="P4's frozen branch limit, 0 for all")
    parser.add_argument("--p4-load", choices=["sequential", "constant"], help="where P4's branches ran")
    parser.add_argument("--results", type=Path, default=RESULTS_PATH, help="results file to write")
    arguments = parser.parse_args()
    p4_settings = None
    if arguments.p4_gap is not None and arguments.p4_limit is not None and arguments.p4_load is not None:
        p4_settings = (arguments.p4_gap, arguments.p4_limit, Load(arguments.p4_load))
    text = results(arguments.records_dir, CORPUS_MANIFEST_PATH, arguments.branches_dir, p4_settings)
    arguments.results.parent.mkdir(parents=True, exist_ok=True)
    arguments.results.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
