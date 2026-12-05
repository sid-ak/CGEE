"""Compute the reproduction pilot's measures from its raw records and apply its decision rules.

Run from the repository root once every cell of the pilot has been run:

    uv run python -m cgee.pilot_analysis

It reads every pilot records file in data/pilot/, and the screening records in data/pilot/screening/
for each edge's closeness class. It writes one table row per cell, and the outcome of the decision
rules, to analysis/pilot/results.md, and prints the same text.
"""

import math
import statistics
from collections import Counter
from pathlib import Path

from cgee.pilot import PILOT_DATA_DIR, SCREENING_DATA_DIR, closeness_class, read_records
from cgee.schemas import AnswerFormat, Load, PilotRecord

RESULTS_PATH = Path("analysis/pilot/results.md")

# A meaningful flip: at least this many minority answers in one cell.
MEANINGFUL_MINORITY = 3

# The predicts test: every cell with a meaningful flip must have a first-call probability of "yes"
# inside this range. The plan's second condition, that no cell at or above 0.9 or at or below 0.1
# flips, follows from this one, so it needs no check of its own.
PREDICTED_RANGE = (0.3, 0.7)

# Confidence level of the interval on the minority share.
CONFIDENCE = 0.95


def outcome(record: PilotRecord) -> str:
    """Return the route a replay took: yes, no, or none when it gave no verdict."""
    if record.verdict is None:
        return "none"
    if record.verdict:
        return "yes"
    return "no"


def flip_rate(outcomes: list[str]) -> float:
    """Return the share of replay pairs that took different routes: 1 - sum n(n-1) / N(N-1)."""
    total = len(outcomes)
    if total < 2:
        raise ValueError("a flip rate needs at least two replays")
    same_route_pairs = 0
    for count in Counter(outcomes).values():
        same_route_pairs += count * (count - 1)
    return 1 - same_route_pairs / (total * (total - 1))


def minority_count(outcomes: list[str]) -> int:
    """Return how many replays did not take the most common route."""
    most_common_count = Counter(outcomes).most_common(1)[0][1]
    return len(outcomes) - most_common_count


def binomial_at_least(successes: int, trials: int, probability: float) -> float:
    """Return the chance of at least `successes` successes in `trials` tries at the given probability."""
    total = 0.0
    for count in range(successes, trials + 1):
        total += math.comb(trials, count) * probability**count * (1 - probability) ** (trials - count)
    return total


def solve_increasing(function, target: float) -> float:
    """Return the p in [0, 1] where an increasing function of p reaches the target, by bisection."""
    low = 0.0
    high = 1.0
    for _step in range(100):
        middle = (low + high) / 2
        if function(middle) < target:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def clopper_pearson(successes: int, trials: int) -> tuple[float, float]:
    """Return the exact (Clopper-Pearson) interval for a binomial proportion.

    The lower bound is the p at which seeing at least `successes` has chance alpha/2. The upper
    bound is the p at which seeing at most `successes` has chance alpha/2, which is where seeing at
    least `successes + 1` has chance 1 - alpha/2. Both chances rise with p, so each bound is found
    by bisection. scipy's beta distribution gives the same bounds in one call each.
    """
    tail = (1 - CONFIDENCE) / 2

    def at_least_observed(p: float) -> float:
        """Chance of at least the observed count."""
        return binomial_at_least(successes, trials, p)

    def more_than_observed(p: float) -> float:
        """Chance of more than the observed count."""
        return binomial_at_least(successes + 1, trials, p)

    if successes == 0:
        lower = 0.0
    else:
        lower = solve_increasing(at_least_observed, tail)
    if successes == trials:
        upper = 1.0
    else:
        upper = solve_increasing(more_than_observed, 1 - tail)
    return lower, upper


def first_divergence(token_sequences: list[list[str]]) -> int | None:
    """Return the first token index where the sequences are not all the same, or None if all are identical."""
    longest = 0
    for tokens in token_sequences:
        longest = max(longest, len(tokens))
    for position in range(longest):
        seen = set()
        for tokens in token_sequences:
            if position < len(tokens):
                seen.add(tokens[position])
            else:
                # A sequence that has already ended differs from one that continues.
                seen.add(None)
        if len(seen) > 1:
            return position
    return None


def read_cells(data_dir: Path) -> dict[tuple[str, Load, AnswerFormat], list[PilotRecord]]:
    """Read every records file in the folder, one cell each, keyed by (edge, load, answer format).

    A cell with two completed runs is an error: the plan runs each cell once, and choosing between
    two runs after seeing them is the choice the plan rules out.
    """
    cells = {}
    records_paths = sorted(data_dir.glob("*.jsonl"))
    if not records_paths:
        raise ValueError(f"{data_dir} has no pilot records files")
    for records_path in records_paths:
        records = read_records(records_path)
        first = records[0]
        key = (first.edge_id, first.load, first.answer_format)
        if key in cells:
            raise ValueError(f"cell {key} has more than one records file in {data_dir}")
        cells[key] = records
    return cells


def screening_classes(screening_dir: Path) -> dict[str, str | None]:
    """Return each edge's closeness class from its one-word screening call.

    Screening calls are sequential, so repeated screenings of one edge must agree; if they do not,
    the class is not well defined and this raises.
    """
    probabilities = {}
    for records_path in sorted(screening_dir.glob("*.jsonl")):
        for record in read_records(records_path):
            if record.answer_format != AnswerFormat.ONE_WORD:
                continue
            if record.edge_id in probabilities and probabilities[record.edge_id] != record.yes_probability:
                raise ValueError(f"screenings of {record.edge_id} disagree")
            probabilities[record.edge_id] = record.yes_probability

    classes = {}
    for edge_id, probability in probabilities.items():
        if probability is None:
            classes[edge_id] = None
        else:
            classes[edge_id] = closeness_class(probability)
    return classes


def summarize_cell(records: list[PilotRecord], first_call_probability: float | None) -> dict:
    """Return the measures of one cell."""
    outcomes = []
    probabilities = []
    token_sequences = []
    in_flight = []
    for record in records:
        outcomes.append(outcome(record))
        in_flight.append(record.background_requests)
        token_sequences.append(record.answer_tokens)
        if record.yes_probability is not None:
            probabilities.append(record.yes_probability)

    minority = minority_count(outcomes)
    summary = {
        "replays": len(records),
        "outcomes": dict(Counter(outcomes)),
        "flip_rate": flip_rate(outcomes),
        "minority": minority,
        "minority_interval": clopper_pearson(minority, len(records)),
        "first_call_probability": first_call_probability,
        "first_divergence": first_divergence(token_sequences),
        "probability_min": None,
        "probability_median": None,
        "probability_max": None,
        "distinct_probabilities": len(set(probabilities)),
        "fewest_in_flight": min(in_flight),
    }
    if probabilities:
        summary["probability_min"] = min(probabilities)
        summary["probability_median"] = statistics.median(probabilities)
        summary["probability_max"] = max(probabilities)
    return summary


def summarize_cells(cells: dict) -> dict:
    """Return every cell's measures, with each cell's first-call probability from its sequential twin.

    The first-call probability of a cell is the probability of "yes" in replay 0 of the sequential
    cell with the same edge and answer format. A cell whose sequential twin is missing is an error.
    """
    summaries = {}
    for key, records in cells.items():
        edge_id, _load, answer_format = key
        sequential_key = (edge_id, Load.SEQUENTIAL, answer_format)
        if sequential_key not in cells:
            raise ValueError(f"cell {key} has no sequential cell to take its first-call probability from")
        first_call = cells[sequential_key][0].yes_probability
        summaries[key] = summarize_cell(records, first_call)
    return summaries


def is_meaningful_flip(summary: dict) -> bool:
    """Return True when a cell has at least the threshold number of minority answers."""
    return summary["minority"] >= MEANINGFUL_MINORITY


def predicts_test(summaries: dict) -> tuple[bool, list[str]]:
    """Apply the predicts test, returning whether it holds and the cells that break it, with why."""
    breaks = []
    for key, summary in summaries.items():
        if not is_meaningful_flip(summary):
            continue
        probability = summary["first_call_probability"]
        if probability is None:
            breaks.append(f"{format_key(key)} flips, but its first call gave no verdict")
            continue
        if not PREDICTED_RANGE[0] <= probability <= PREDICTED_RANGE[1]:
            breaks.append(f"{format_key(key)} flips with a first-call probability of {probability:.4f}")
    return not breaks, breaks


def decide(summaries: dict, classes: dict[str, str | None]) -> tuple[str, list[str]]:
    """Return the outcome letter, A, B or C, and the reasons for it, by the plan's rules in order."""
    close_flips = []
    for key, summary in summaries.items():
        edge_id = key[0]
        if classes.get(edge_id) == "close" and is_meaningful_flip(summary):
            close_flips.append(format_key(key))
    if not close_flips:
        return "C", ["no close-call edge has a meaningful flip in any cell"]

    reasons = [f"meaningful flips on close-call edges: {', '.join(close_flips)}"]
    holds, breaks = predicts_test(summaries)
    if holds:
        return "A", reasons + ["the first call's probability predicts every meaningful flip"]
    return "B", reasons + breaks


def format_key(key: tuple[str, Load, AnswerFormat]) -> str:
    """Return a cell's key as edge/format/load."""
    edge_id, load, answer_format = key
    return f"{edge_id}/{answer_format.value}/{load.value}"


def format_number(value: float | None) -> str:
    """Return a probability to four places, or a dash when there is none."""
    if value is None:
        return "–"
    return f"{value:.4f}"


def report(summaries: dict, classes: dict[str, str | None]) -> str:
    """Return the results as Markdown: one row per cell, then the outcome and its reasons."""
    letter, reasons = decide(summaries, classes)
    lines = [
        "# Reproduction Pilot Results",
        "",
        "Generated by `cgee.pilot_analysis` from the records in `data/pilot/`. Do not edit by hand.",
        "",
        "| Cell | Class | Outcomes | Flip rate | Minority (95% CI) | First-call P(yes) "
        "| P(yes) min / median / max | Distinct P(yes) | First divergence | Fewest in flight |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for key in sorted(summaries, key=format_key):
        summary = summaries[key]
        low, high = summary["minority_interval"]
        outcome_counts = []
        for route, count in sorted(summary["outcomes"].items()):
            outcome_counts.append(f"{route} {count}")
        spread = " / ".join(
            [
                format_number(summary["probability_min"]),
                format_number(summary["probability_median"]),
                format_number(summary["probability_max"]),
            ]
        )
        divergence = summary["first_divergence"]
        if divergence is None:
            divergence = "none"
        minority = f"{summary['minority']}/{summary['replays']} ({low:.3f}–{high:.3f})"
        closeness = classes.get(key[0]) or "unclassified"
        lines.append(
            f"| {format_key(key)} | {closeness} | {', '.join(outcome_counts)} "
            f"| {summary['flip_rate']:.4f} | {minority} "
            f"| {format_number(summary['first_call_probability'])} | {spread} "
            f"| {summary['distinct_probabilities']} | {divergence} | {summary['fewest_in_flight']} |"
        )
    lines += ["", f"## Outcome: {letter}", ""]
    for reason in reasons:
        lines.append(f"- {reason}")
    return "\n".join(lines) + "\n"


def main() -> None:
    """Analyse the pilot records, write the results file and print it."""
    summaries = summarize_cells(read_cells(PILOT_DATA_DIR))
    text = report(summaries, screening_classes(SCREENING_DATA_DIR))
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(text, encoding="utf-8")
    print(text)
    print(f"wrote {RESULTS_PATH}")


if __name__ == "__main__":
    main()
