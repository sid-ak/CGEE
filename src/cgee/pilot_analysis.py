"""Compute the reproduction pilot's measures from its raw records and apply its decision rules.

Run from the repository root once every cell of a pilot has been run. For the first pilot:

    uv run python -m cgee.pilot_analysis

For the varied-load follow-up, whose first-call probabilities come from the first pilot's
sequential cells, and which also reports every edge and format pooled across all loads:

    uv run python -m cgee.pilot_analysis --data-dir data/pilot_varied --baseline-dir data/pilot \
        --results analysis/pilot_varied/results.md

For the high-load run, which also pools in the varied follow-up's cells:

    uv run python -m cgee.pilot_analysis --data-dir data/pilot_high --baseline-dir data/pilot \
        --pool-dir data/pilot_varied --results analysis/pilot_high/results.md

For the constant-load run, which also pools in the varied and high-load runs' cells:

    uv run python -m cgee.pilot_analysis --data-dir data/pilot_constant --baseline-dir data/pilot \
        --pool-dir data/pilot_varied --pool-dir data/pilot_high --results analysis/pilot_constant/results.md

For the reasoning run under the high and constant loads, which pools its two loads together and
takes first-call probabilities from the first pilot without pooling them in:

    uv run python -m cgee.pilot_analysis --data-dir data/pilot_reasoning --first-call-dir data/pilot \
        --title "Reasoning Under Load Results" --results analysis/pilot_reasoning/results.md

For the verdict-first run, whose first call is in its own folder:

    uv run python -m cgee.pilot_analysis --data-dir data/pilot_verdict_first \
        --first-call-dir data/pilot_verdict_first/first_call --title "Verdict-First Results" \
        --results analysis/pilot_verdict_first/results.md

It reads every records file in the data folder, and the screening records for each edge's closeness
class. It writes one table row per cell, and the outcome of the decision rules, to the results file,
and prints the same text. Records with a timeline add a table of the server's state where each
minority answer forked, and records that keep token alternatives add where each minority answer
was locked in, the margin there, and the verdict probability by route. Every results file ends
with the environment its records were produced in, read from the records, the manifests they name
and the run log.
"""

import argparse
import json
import math
import statistics
from collections import Counter
from pathlib import Path

import yaml

from cgee.pilot import (
    PILOT_DATA_DIR,
    SCREENING_DATA_DIR,
    cell_key,
    closeness_class,
    letters_only,
    read_records,
)
from cgee.run_log import RUN_LOG_PATH
from cgee.schemas import AnswerFormat, Load, PilotRecord, RunLogEntry
from cgee.serving import REPOSITORY_ROOT

RESULTS_PATH = Path("analysis/pilot/results.md")

# A meaningful flip: at least 3 minority answers in 30 replays, that is, a minority share of at
# least 10%. It is kept as two whole numbers so the comparison is exact for any number of replays.
MEANINGFUL_MINORITY = 3
MEANINGFUL_OUT_OF = 30

# The predicts test: every cell with a meaningful flip must have a first-call probability of "yes"
# inside this range. The plan's second condition, that no cell at or above 0.9 or at or below 0.1
# flips, follows from this one, so it needs no check of its own.
PREDICTED_RANGE = (0.3, 0.7)

# Confidence level of the interval on the minority share.
CONFIDENCE = 0.95

# The spacing observed between the server's log-probabilities near a tie: gaps between the two most
# likely tokens came in whole multiples of this step.
LOGPROB_STEP = 0.125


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
    """Read every records file in the folder, keyed by cell: (edge, load, answer format).

    A cell may be run in stages, each its own records file, whose replay indices continue one
    another: 0 to 49, then 50 to 199. The stages are merged into one cell, in replay order. Any
    other second file for a cell is an error: the plan runs each replay once, and choosing between
    two runs after seeing them is the choice the plan rules out.
    """
    stages = {}
    records_paths = sorted(data_dir.glob("*.jsonl"))
    if not records_paths:
        raise ValueError(f"{data_dir} has no pilot records files")
    for records_path in records_paths:
        records = read_records(records_path)
        key = cell_key(records)
        if key not in stages:
            stages[key] = []
        stages[key].append(records)

    cells = {}
    for key, runs in stages.items():
        # The stages in the order of their first replay.
        runs.sort(key=first_replay_index)
        first = first_replay_index(runs[0])
        if first != 0:
            raise ValueError(f"cell {key} starts at replay {first} in {data_dir}: its first stage is missing")
        merged = []
        for records in runs:
            if records[0].replay_index != len(merged):
                raise ValueError(f"cell {key} has more than one records file in {data_dir}")
            merged.extend(records)
        kept = set()
        for record in merged:
            kept.add(record.token_alternatives is not None)
        if len(kept) > 1:
            raise ValueError(f"cell {key} mixes records with and without token alternatives in {data_dir}")
        cells[key] = merged
    return cells


def first_replay_index(records: list[PilotRecord]) -> int:
    """Return the replay index a run's records start at."""
    return records[0].replay_index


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


def sequential_twin_key(key: tuple) -> tuple:
    """Return the key of the sequential cell with the same edge and answer format as the given cell."""
    edge_id, _load, answer_format = key
    return (edge_id, Load.SEQUENTIAL, answer_format)


def first_call_twins(cells: dict, first_call_cells: dict) -> dict:
    """Return the cells of `first_call_cells` that give the given cells their first-call probabilities."""
    twins = {}
    for key in cells:
        sequential_key = sequential_twin_key(key)
        if sequential_key in first_call_cells:
            twins[sequential_key] = first_call_cells[sequential_key]
    return twins


def summarize_cells(cells: dict, first_call_cells: dict | None = None) -> dict:
    """Return every cell's measures, with each cell's first-call probability from its sequential twin.

    The first-call probability of a cell is the probability of "yes" in replay 0 of the sequential
    cell with the same edge and answer format. The sequential cells are looked up in
    `first_call_cells`, which defaults to the cells themselves. A missing twin is an error.
    """
    if first_call_cells is None:
        first_call_cells = cells
    summaries = {}
    for key, records in cells.items():
        sequential_key = sequential_twin_key(key)
        if sequential_key not in first_call_cells:
            raise ValueError(f"cell {key} has no sequential cell to take its first-call probability from")
        first_call = first_call_cells[sequential_key][0].yes_probability
        summaries[key] = summarize_cell(records, first_call)
    return summaries


def pool_cells(cell_sets: list[dict]) -> dict:
    """Merge every cell of one edge and answer format, across loads and folders, into one pooled cell.

    A pooled cell's key has None in place of the load, because it holds every load.
    """
    pooled = {}
    for cells in cell_sets:
        for key, records in cells.items():
            edge_id, _load, answer_format = key
            pooled_key = (edge_id, None, answer_format)
            if pooled_key not in pooled:
                pooled[pooled_key] = []
            pooled[pooled_key].extend(records)
    return pooled


def is_meaningful_flip(summary: dict) -> bool:
    """Return True when a cell's minority share reaches the threshold: 3 in 30, or 10%."""
    return summary["minority"] * MEANINGFUL_OUT_OF >= MEANINGFUL_MINORITY * summary["replays"]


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


def format_key(key: tuple[str, Load | None, AnswerFormat]) -> str:
    """Return a cell's key as edge/format/load, with "pooled" for a cell that holds every load."""
    edge_id, load, answer_format = key
    if load is None:
        return f"{edge_id}/{answer_format.value}/pooled"
    return f"{edge_id}/{answer_format.value}/{load.value}"


def format_number(value: float | None) -> str:
    """Return a probability to four places, or a dash when there is none."""
    if value is None:
        return "–"
    return f"{value:.4f}"


def cell_table(summaries: dict, classes: dict[str, str | None]) -> list[str]:
    """Return the Markdown table of the cells' measures, one row per cell."""
    lines = [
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
    return lines


def outcome_section(heading: str, summaries: dict, classes: dict[str, str | None]) -> list[str]:
    """Return a heading with the outcome the decision rules give these cells, then the reasons."""
    letter, reasons = decide(summaries, classes)
    lines = [f"## {heading}: {letter}", ""]
    for reason in reasons:
        lines.append(f"- {reason}")
    return lines


def report(summaries: dict, classes: dict[str, str | None]) -> str:
    """Return the first pilot's results as Markdown: one row per cell, then the outcome."""
    lines = [
        "# Reproduction Pilot Results",
        "",
        "Generated by `cgee.pilot_analysis` from the records in `data/pilot/`. Do not edit by hand.",
        "",
    ]
    lines += cell_table(summaries, classes)
    lines += [""] + outcome_section("Outcome", summaries, classes)
    return "\n".join(lines) + "\n"


# The title of a follow-up's results, by the load its cells ran under.
FOLLOW_UP_TITLES = {
    Load.VARIED: "Varied-Load Follow-Up Results",
    Load.HIGH: "High-Load Pilot Results",
    Load.CONSTANT: "Constant-Load Pilot Results",
}


def follow_up_report(
    summaries: dict,
    pooled: dict,
    classes: dict[str, str | None],
    data_dir: Path,
    baseline_dir: Path,
    pool_dirs: list[Path],
) -> str:
    """Return a follow-up's results: its own cells and outcome, then the pooled cells and outcome."""
    loads = set()
    for _edge_id, load, _answer_format in summaries:
        loads.add(load)
    if len(loads) != 1:
        raise ValueError("a follow-up's cells all run under one load")
    title = FOLLOW_UP_TITLES[loads.pop()]

    source = (
        f"Generated by `cgee.pilot_analysis` from the records in `{data_dir}/`, with first-call "
        f"probabilities and pooled cells drawn from `{baseline_dir}/` as well."
    )
    folders = 2
    for pool_dir in pool_dirs:
        source += f" Pooled cells also take the records in `{pool_dir}/`."
        folders += 1
    in_folders = "both folders"
    if folders > 2:
        in_folders = f"all {folders} folders"
    lines = [
        f"# {title}",
        "",
        source + " Do not edit by hand.",
        "",
        "## Cells of the follow-up",
        "",
    ]
    lines += cell_table(summaries, classes)
    lines += [""] + outcome_section("Outcome within the follow-up's cells", summaries, classes)
    lines += [
        "",
        "## Every load pooled",
        "",
        f"Each row holds every replay of one edge and answer format, under every load in {in_folders}.",
        "",
    ]
    lines += cell_table(pooled, classes)
    lines += [""] + outcome_section("Pooled outcome", pooled, classes)
    return "\n".join(lines) + "\n"


def loads_together_report(
    summaries: dict,
    pooled: dict,
    classes: dict[str, str | None],
    data_dir: Path,
    first_call_dir: Path,
    title: str,
) -> str:
    """Return the results of a run under several loads: its cells and outcome, then its loads pooled.

    Only the run's own cells are pooled, one edge and answer format across the loads in its folder.
    """
    lines = [
        f"# {title}",
        "",
        f"Generated by `cgee.pilot_analysis` from the records in `{data_dir}/`, with first-call "
        f"probabilities from the sequential cells in `{first_call_dir}/`. Do not edit by hand.",
        "",
        "## Cells",
        "",
    ]
    lines += cell_table(summaries, classes)
    lines += [""] + outcome_section("Outcome within the cells", summaries, classes)
    lines += [
        "",
        "## Loads pooled",
        "",
        f"Each row holds every replay of one edge and answer format in `{data_dir}/`, under all its loads.",
        "",
    ]
    lines += cell_table(pooled, classes)
    lines += [""] + outcome_section("Pooled outcome", pooled, classes)
    return "\n".join(lines) + "\n"


def only_analysed_edges(pooled: dict, cells: dict) -> dict:
    """Return the pooled cells whose edge and answer format the analysed cells include."""
    analysed = set()
    for edge_id, _load, answer_format in cells:
        analysed.add((edge_id, answer_format))
    kept = {}
    for key, records in pooled.items():
        edge_id, _load, answer_format = key
        if (edge_id, answer_format) in analysed:
            kept[key] = records
    return kept


def shared_prefix_length(first: list[str], second: list[str]) -> int:
    """Return how many tokens two answers share from their start."""
    length = 0
    for first_token, second_token in zip(first, second):
        if first_token != second_token:
            break
        length += 1
    return length


def majority_outcome(records: list[PilotRecord]) -> str | None:
    """Return the cell's most common route, or None when two routes tie for most common."""
    counts = Counter()
    for record in records:
        counts[outcome(record)] += 1
    ranked = counts.most_common()
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        return None
    return ranked[0][0]


def server_state_at(record: PilotRecord, moment_ms: float) -> dict:
    """Return what the background requests were doing at a moment during a replay's answer.

    A request is producing output from its first output until it finishes, and reading its prompt
    from when it was sent until its first output. The moment is in milliseconds after the replay's
    request was sent, as the timeline's times are.
    """
    producing = 0
    reading = 0
    prompt_tokens_read = 0
    for span in record.background_timeline:
        if span.first_output_ms <= moment_ms < span.finished_ms:
            producing += 1
        elif span.sent_ms <= moment_ms < span.first_output_ms:
            reading += 1
            prompt_tokens_read += span.prompt_tokens
    return {"producing": producing, "reading": reading, "prompt_tokens_read": prompt_tokens_read}


def fork_of(record: PilotRecord, majority: list[PilotRecord]) -> tuple[int, PilotRecord]:
    """Return where a minority answer left the majority's path, and the majority answer it left last.

    The fork is the length of the longest token prefix the answer shares with any majority answer,
    which is also the index of its first token that differs from that answer.
    """
    best_length = -1
    best_record = majority[0]
    for other in majority:
        length = shared_prefix_length(record.answer_tokens, other.answer_tokens)
        if length > best_length:
            best_length = length
            best_record = other
    return best_length, best_record


def fork_table(records: list[PilotRecord]) -> list[str]:
    """Return one row per minority answer: its fork, and the server's state there against the majority's."""
    majority_route = majority_outcome(records)
    if majority_route is None:
        return ["The two routes tie, so the cell has no majority to fork from."]
    majority = []
    minority = []
    for record in records:
        if outcome(record) == majority_route:
            majority.append(record)
        else:
            minority.append(record)
    if not minority:
        return ["Every replay took the majority route, so there are no forks."]

    lines = [
        "| Replay | Route | Fork token | Tokens there (majority → this) | In flight when sent "
        "| Producing | Reading prompts | Prompt tokens being read "
        "| Majority producing (min / median / max) | Majority reading | Majority prompt tokens |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for record in minority:
        position, nearest = fork_of(record, majority)
        if position >= len(record.answer_tokens):
            lines.append(
                f"| {record.replay_index} | {outcome(record)} | {position} | the answer ended | | | | | | | |"
            )
            continue
        state = server_state_at(record, record.token_times_ms[position])
        majority_producing = []
        majority_reading = []
        majority_prompt_tokens = []
        for other in majority:
            if position < len(other.token_times_ms):
                other_state = server_state_at(other, other.token_times_ms[position])
                majority_producing.append(other_state["producing"])
                majority_reading.append(other_state["reading"])
                majority_prompt_tokens.append(other_state["prompt_tokens_read"])
        majority_token = "(ended)"
        if position < len(nearest.answer_tokens):
            majority_token = f"`{json.dumps(nearest.answer_tokens[position])}`"
        this_token = f"`{json.dumps(record.answer_tokens[position])}`"
        lines.append(
            f"| {record.replay_index} | {outcome(record)} | {position} | {majority_token} → {this_token} "
            f"| {record.background_requests} | {state['producing']} | {state['reading']} "
            f"| {state['prompt_tokens_read']} | {min_median_max(majority_producing, 'g')} "
            f"| {min_median_max(majority_reading, 'g')} | {min_median_max(majority_prompt_tokens, 'g')} |"
        )
    return lines


def fork_section(cells: dict) -> list[str]:
    """Return the fork analysis of every cell whose records carry token times and a timeline."""
    timed_keys = []
    for key in sorted(cells, key=format_key):
        if cells[key][0].token_times_ms is not None:
            timed_keys.append(key)
    if not timed_keys:
        return []
    lines = [
        "## Server state at each fork",
        "",
        "Descriptive only: no decision rule depends on this section. A minority answer's fork is the "
        "first token where it differs from the majority answer it shares the longest start with. At "
        "the arrival time of that token, background requests are counted as producing output (first "
        "output arrived, not finished) or reading their prompt (sent, no output yet). The majority "
        "columns count the same at the same token position in every majority answer. Every earlier "
        "step also shaped the answer, so this shows what was running where the paths parted, not "
        "that it caused the parting.",
    ]
    for key in timed_keys:
        lines += ["", f"### {format_key(key)}", ""]
        lines += fork_table(cells[key])
    return lines


def token_probability(record: PilotRecord, position: int, token: str | None) -> float | None:
    """Return the probability a record's kept alternatives give a token at a position, or None if absent."""
    if token is None:
        return None
    for alternative in record.token_alternatives[position]:
        if alternative.token == token:
            return math.exp(alternative.logprob)
    return None


def same_start(records: list[PilotRecord], tokens: list[str]) -> list[PilotRecord]:
    """Return the records whose answers begin with the given tokens."""
    found = []
    for record in records:
        if record.answer_tokens[: len(tokens)] == tokens:
            found.append(record)
    return found


def lock_in_point(record: PilotRecord, records: list[PilotRecord]) -> int | None:
    """Return the first token after which every answer starting as this one does took its route.

    None when that is never true within the answer, which happens only when another answer is
    identical to it and took another route.
    """
    route = outcome(record)
    for position in range(len(record.answer_tokens)):
        routes = set()
        for other in same_start(records, record.answer_tokens[: position + 1]):
            routes.add(outcome(other))
        if routes == {route}:
            return position
    return None


def rival_token(record: PilotRecord, position: int, records: list[PilotRecord]) -> str | None:
    """Return the token most often taken at a position by answers that start as this one but differ there.

    None when every such answer had ended by that position.
    """
    counts = Counter()
    for other in same_start(records, record.answer_tokens[:position]):
        if position >= len(other.answer_tokens):
            continue
        if other.answer_tokens[position] != record.answer_tokens[position]:
            counts[other.answer_tokens[position]] += 1
    if not counts:
        return None
    return counts.most_common(1)[0][0]


def probability_gaps(records: list[PilotRecord], position: int, chosen: str, rival: str | None) -> tuple:
    """Return each record's probability of `chosen` minus that of `rival` at the position.

    Also returns how many records did not keep `rival` among their alternatives, which get no gap.
    """
    gaps = []
    missing = 0
    for record in records:
        chosen_probability = token_probability(record, position, chosen)
        rival_probability = token_probability(record, position, rival)
        if chosen_probability is None or rival_probability is None:
            missing += 1
        else:
            gaps.append(chosen_probability - rival_probability)
    return gaps, missing


def min_median_max(values: list[float], number_format: str) -> str:
    """Return the smallest, median and largest value as "min / median / max", or a dash if there are none.

    `number_format` is a format specification, such as ".3f" for three decimal places or "g" for counts.
    """
    if not values:
        return "–"
    low = format(min(values), number_format)
    middle = format(statistics.median(values), number_format)
    high = format(max(values), number_format)
    return f"{low} / {middle} / {high}"


def lock_in_table(records: list[PilotRecord]) -> list[str]:
    """Return one row per point where minority answers were locked in, with the margin there."""
    majority_route = majority_outcome(records)
    if majority_route is None:
        return ["The two routes tie, so the cell has no minority answers."]
    groups = {}
    for record in records:
        if outcome(record) == majority_route:
            continue
        position = lock_in_point(record, records)
        if position is None:
            continue
        chosen = record.answer_tokens[position]
        rival = rival_token(record, position, records)
        before = "".join(record.answer_tokens[max(0, position - 6) : position])
        key = (position, before, rival, chosen)
        if key not in groups:
            groups[key] = {"locked": [], "rival_takers": {}}
        groups[key]["locked"].append(record)
        # The answers that started the same way and took the rival token there.
        for other in same_start(records, record.answer_tokens[:position]):
            if position < len(other.answer_tokens) and other.answer_tokens[position] == rival:
                groups[key]["rival_takers"][other.replay_index] = other
    if not groups:
        return ["Every replay took the majority route, so no answer was locked into another."]

    lines = [
        "| Token | Text before | Swap (rival → chosen) | Answers locked in | Gap, chosen − rival "
        "| Answers that took the rival | Gap, rival − chosen | Rival not kept |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for key in sorted(groups):
        position, before, rival, chosen = key
        locked = groups[key]["locked"]
        takers = list(groups[key]["rival_takers"].values())
        locked_gaps, locked_missing = probability_gaps(locked, position, chosen, rival)
        taker_gaps, taker_missing = probability_gaps(takers, position, rival, chosen)
        rival_text = "(ended)"
        if rival is not None:
            rival_text = f"`{json.dumps(rival)}`"
        lines.append(
            f"| {position} | `{json.dumps(before)}` | {rival_text} → `{json.dumps(chosen)}` | {len(locked)} "
            f"| {min_median_max(locked_gaps, '.3f')} | {len(takers)} | {min_median_max(taker_gaps, '.3f')} "
            f"| {locked_missing + taker_missing} |"
        )
    return lines


def verdict_probability_table(cells: dict) -> list[str]:
    """Return, for each cell and route, the probability of the verdict given: smallest, median, largest."""
    lines = [
        "| Cell | Route | Answers | P(verdict given) min / median / max |",
        "| --- | --- | --- | --- |",
    ]
    for key in sorted(cells, key=format_key):
        by_route = {}
        for record in cells[key]:
            route = outcome(record)
            if route not in by_route:
                by_route[route] = []
            probability = record.deciding_probability()
            if probability is None:
                continue
            by_route[route].append(probability)
        for route in sorted(by_route):
            probabilities = by_route[route]
            count = 0
            for record in cells[key]:
                if outcome(record) == route:
                    count += 1
            lines.append(
                f"| {format_key(key)} | {route} | {count} | {min_median_max(probabilities, '.4f')} |"
            )
    return lines


def verdict_gap_steps(record: PilotRecord) -> float | None:
    """Return the log-probability of yes minus that of no at the verdict token, in steps of LOGPROB_STEP.

    Each side takes its most likely spelling among the kept alternatives. None when the record has no
    verdict, or did not keep both a yes and a no among them.
    """
    if record.verdict_position is None:
        return None
    best = {}
    for alternative in record.token_alternatives[record.verdict_position]:
        word = letters_only(alternative.token).lower()
        if word in ("yes", "no") and word not in best:
            # The alternatives are most likely first, so the first spelling of each word is its best.
            best[word] = alternative.logprob
    if "yes" not in best or "no" not in best:
        return None
    return round((best["yes"] - best["no"]) / LOGPROB_STEP, 3)


def verdict_gap_table(cells: dict) -> list[str]:
    """Return, for each cell and route, how many answers had each gap between yes and no at the verdict."""
    lines = [
        "| Cell | Route | Yes − no, in steps of 0.125 | Answers |",
        "| --- | --- | --- | --- |",
    ]
    for key in sorted(cells, key=format_key):
        counts = Counter()
        not_kept = Counter()
        for record in cells[key]:
            steps = verdict_gap_steps(record)
            if steps is None:
                not_kept[outcome(record)] += 1
            else:
                counts[(outcome(record), steps)] += 1
        # Each route's gaps from smallest to largest, then its answers that kept no gap.
        for route in sorted(set(outcome(record) for record in cells[key])):
            for (counted_route, steps), count in sorted(counts.items()):
                if counted_route == route:
                    lines.append(f"| {format_key(key)} | {route} | {steps:g} | {count} |")
            if not_kept[route]:
                lines.append(f"| {format_key(key)} | {route} | not kept | {not_kept[route]} |")
    return lines


def alternatives_sections(cells: dict) -> list[str]:
    """Return the lock-in and verdict-probability sections for cells whose records keep token alternatives."""
    kept_keys = []
    for key in sorted(cells, key=format_key):
        if cells[key][0].token_alternatives is not None:
            kept_keys.append(key)
    if not kept_keys:
        return []
    lines = [
        "## Where minority answers were locked in",
        "",
        "Descriptive only: no decision rule depends on this section. A minority answer is locked in "
        "at the first token after which every answer in its cell that starts the same way took its "
        "route. The rival is the token most often taken there by answers with the same start. Each "
        "gap is the probability of the token an answer took minus that of the other token, read from "
        "the alternatives the answer kept at that position. An answer that did not keep the other "
        "token among them is counted under Rival not kept instead.",
    ]
    for key in kept_keys:
        lines += ["", f"### {format_key(key)}", ""]
        lines += lock_in_table(cells[key])
    kept = {}
    for key in kept_keys:
        kept[key] = cells[key]
    lines += [
        "",
        "## Verdict probability by route",
        "",
        "The probability the model gave the verdict it stated: P(yes) for a yes answer, 1 − P(yes) for a no.",
        "",
    ]
    lines += verdict_probability_table(kept)
    lines += [
        "",
        "## Yes against no at the verdict token",
        "",
        "The log-probability of yes minus that of no at the verdict token, each at its most likely "
        "spelling among the kept alternatives, in steps of 0.125. 0 is an exact tie. An answer that "
        "did not keep both words among its alternatives is counted as not kept.",
        "",
    ]
    lines += verdict_gap_table(kept)
    return lines


def extra_sections(cells: dict) -> list[str]:
    """Return the sections that depend on what the records hold, with a blank line between sections.

    A Markdown table ends only at a blank line, so a heading straight after a table row would be
    read as part of the table.
    """
    lines = []
    for section in [alternatives_sections(cells), fork_section(cells)]:
        if not section:
            continue
        if lines:
            lines.append("")
        lines += section
    return lines


def distinct_values(values: list) -> str:
    """Return the distinct values, in sorted order, joined by commas."""
    texts = set()
    for value in values:
        texts.add(str(value))
    return ", ".join(sorted(texts))


def read_manifest(path: str, root: Path = REPOSITORY_ROOT) -> dict:
    """Read a manifest in configs/ by its path relative to the repository root."""
    return yaml.safe_load((root / path).read_text(encoding="utf-8"))


def describe_manifest(path: str, root: Path = REPOSITORY_ROOT) -> list[tuple[str, str]]:
    """Return a manifest's environment as (item, value) rows, following it to its base manifest.

    A pilot manifest records only the server flags it changes, on top of a base manifest that holds
    the machine, GPU and software, so the base supplies those rows.
    """
    manifest = read_manifest(path, root)
    rows = []
    environment = manifest
    if "base_manifest" in manifest:
        rows.append(("Serving manifest", f"`{path}`, built on `{manifest['base_manifest']}`"))
        flags = []
        for flag, value in manifest["extra_server_flags"].items():
            flags.append(f"`{flag} {value}`")
        rows.append(("Server flags changed", ", ".join(flags)))
        environment = read_manifest(manifest["base_manifest"], root)
    else:
        rows.append(("Serving manifest", f"`{path}`"))
    machine = environment["machine"]
    gpu = environment["gpu"]
    software = environment["software"]
    rows.append(
        (
            "Machine",
            f"{machine['host']}: {machine['os']}, kernel {machine['kernel']}, {machine['vcpus']} vCPUs, "
            f"{machine['ram_gb']} GB RAM",
        )
    )
    rows.append(("GPU", f"{gpu['name']}, {gpu['memory_mib']} MiB, driver {gpu['driver']}"))
    rows.append(
        (
            "Software",
            f"Python {software['python']}, vLLM {software['vllm']}, PyTorch {software['torch']}, "
            f"Transformers {software['transformers']}, Triton {software['triton']}",
        )
    )
    return rows


def read_run_log(run_log: Path) -> dict[str, dict]:
    """Return each run's started and finished entries from the run log, by run ID."""
    runs = {}
    for line in run_log.read_text(encoding="utf-8").splitlines():
        entry = RunLogEntry.model_validate_json(line).root
        if entry.run_id not in runs:
            runs[entry.run_id] = {}
        runs[entry.run_id][entry.event] = entry
    return runs


def environment_section(records: list[PilotRecord], run_log: Path, root: Path = REPOSITORY_ROOT) -> list[str]:
    """Return the environment the records were produced in, as a Markdown table.

    The model, batch size, seed and temperature come from the records themselves; the machine, GPU,
    software and server flags from the manifests the records name; and each run's code version from
    its started entry in the run log.
    """
    models = []
    manifests = []
    batch_sizes = []
    seeds = []
    temperatures = []
    run_ids = set()
    for record in records:
        models.append(f"{record.run.model}, revision `{record.run.model_revision}`")
        manifests.append(record.run.serving_manifest)
        batch_sizes.append(record.run.batch_size)
        seeds.append(record.run.seed)
        temperatures.append(record.run.temperature)
        run_ids.add(record.run_id)

    rows = [("Model", distinct_values(models))]
    for manifest in sorted(set(manifests)):
        # Manifests built on the same base share its machine, GPU and software rows, listed once.
        for row in describe_manifest(manifest, root):
            if row not in rows:
                rows.append(row)
    rows.append(("Batch size", distinct_values(batch_sizes)))
    rows.append(
        (
            "Seed and temperature",
            f"seed {distinct_values(seeds)}, temperature {distinct_values(temperatures)}",
        )
    )

    logged = read_run_log(run_log)
    commits = Counter()
    modified = 0
    completed = 0
    missing = 0
    for run_id in sorted(run_ids):
        if run_id not in logged or "started" not in logged[run_id]:
            missing += 1
            continue
        started = logged[run_id]["started"]
        commits[started.code_commit[:7]] += 1
        if started.code_modified:
            modified += 1
        finished = logged[run_id].get("finished")
        if finished is not None and finished.status.value == "completed":
            completed += 1
    commit_counts = []
    for commit, count in sorted(commits.items()):
        commit_counts.append(f"`{commit}` ({count})")
    runs = f"{len(run_ids)} runs, {completed} logged as completed. Code commits: {', '.join(commit_counts)}."
    runs += f" Runs with uncommitted changes: {modified}."
    if missing:
        runs += f" Runs missing from the run log: {missing}."
    rows.append(("Runs", runs))

    lines = [
        "## Environment",
        "",
        f"Read from the records above, the manifests they name, and `{run_log}`.",
        "",
        "| Item | Value |",
        "| --- | --- |",
    ]
    for item, value in rows:
        lines.append(f"| {item} | {value} |")
    return lines


def all_records(cell_sets: list[dict]) -> list[PilotRecord]:
    """Return every record of every cell in the given sets."""
    records = []
    for cells in cell_sets:
        for cell_records in cells.values():
            records.extend(cell_records)
    return records


def main() -> None:
    """Analyse a pilot's records, write the results file and print it."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, default=PILOT_DATA_DIR, help="folder of records to analyse")
    parser.add_argument(
        "--baseline-dir",
        type=Path,
        default=None,
        help="folder whose sequential cells give first-call probabilities, and whose cells are pooled in",
    )
    parser.add_argument(
        "--pool-dir",
        type=Path,
        action="append",
        default=[],
        help="another folder whose cells are pooled in; may be given more than once",
    )
    parser.add_argument(
        "--screening-dir",
        type=Path,
        default=SCREENING_DATA_DIR,
        help="screening records, for closeness classes",
    )
    parser.add_argument(
        "--first-call-dir",
        type=Path,
        default=None,
        help="folder whose sequential cells give first-call probabilities, without pooling them in; "
        "the data folder's loads are then pooled together",
    )
    parser.add_argument("--title", default=None, help="title of the results, required with --first-call-dir")
    parser.add_argument("--run-log", type=Path, default=RUN_LOG_PATH, help="run log the runs were logged in")
    parser.add_argument("--results", type=Path, default=RESULTS_PATH, help="results file to write")
    arguments = parser.parse_args()

    cells = read_cells(arguments.data_dir)
    classes = screening_classes(arguments.screening_dir)
    # The cell sets holding every record the results use, which the environment section describes.
    reported = [cells]
    if arguments.first_call_dir is not None:
        if arguments.title is None:
            parser.error("--first-call-dir needs --title")
        first_call = read_cells(arguments.first_call_dir)
        reported.append(first_call_twins(cells, first_call))
        summaries = summarize_cells(cells, first_call)
        pooled = summarize_cells(pool_cells([cells]), first_call)
        text = loads_together_report(
            summaries, pooled, classes, arguments.data_dir, arguments.first_call_dir, arguments.title
        )
    elif arguments.baseline_dir is None:
        text = report(summarize_cells(cells), classes)
    else:
        baseline = read_cells(arguments.baseline_dir)
        folders = [baseline]
        for pool_dir in arguments.pool_dir:
            folders.append(read_cells(pool_dir))
        folders.append(cells)
        summaries = summarize_cells(cells, baseline)
        # The pooled cells hold every record the results use: the analysed cells, and the other
        # folders' cells of the same edges, the sequential ones among them giving first-call probabilities.
        analysed = only_analysed_edges(pool_cells(folders), cells)
        reported = [analysed]
        pooled = summarize_cells(analysed, baseline)
        text = follow_up_report(
            summaries, pooled, classes, arguments.data_dir, arguments.baseline_dir, arguments.pool_dir
        )
    extra = extra_sections(cells)
    if extra:
        text += "\n" + "\n".join(extra) + "\n"
    text += "\n" + "\n".join(environment_section(all_records(reported), arguments.run_log)) + "\n"
    arguments.results.parent.mkdir(parents=True, exist_ok=True)
    arguments.results.write_text(text, encoding="utf-8")
    print(text)
    print(f"wrote {arguments.results}")


if __name__ == "__main__":
    main()
