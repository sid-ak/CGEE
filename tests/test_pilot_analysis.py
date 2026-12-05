"""Tests for the pilot analysis: the measures, the interval, and the decision rules on constructed cells."""

import math
from pathlib import Path

import pytest
from stand_ins import reasoning_response

from cgee.pilot import build_pilot_record, load_pilot_settings
from cgee.pilot_analysis import (
    clopper_pearson,
    decide,
    first_divergence,
    flip_rate,
    is_meaningful_flip,
    minority_count,
    pool_cells,
    read_cells,
    report,
    screening_classes,
    summarize_cells,
)
from cgee.schemas import AnswerFormat, Load, PilotRecord


def make_cell(edge_id: str, load: Load, answers: list[tuple[str, float]]) -> list[PilotRecord]:
    """Return one-word pilot records for one cell, one per (answer word, probability of yes) pair."""
    edge = {"edge_id": edge_id, "condition": "The tests passed.", "snapshot": "1 passed"}
    background = 0
    if load == Load.MIXED:
        background = 15
    records = []
    for replay_index, (word, probability) in enumerate(answers):
        response = reasoning_response([word], math.log(probability), math.log(1 - probability))
        records.append(
            build_pilot_record(
                edge,
                response,
                replay_index,
                f"pilot-{edge_id}-{load.value}",
                load_pilot_settings(),
                10.0,
                load,
                AnswerFormat.ONE_WORD,
                background,
            )
        )
    return records


def steady(word: str, probability: float) -> list[tuple[str, float]]:
    """Return 30 identical answers."""
    return [(word, probability)] * 30


def split(minority: int, probability: float) -> list[tuple[str, float]]:
    """Return 30 answers near a coin toss: `minority` of them no, the rest yes."""
    return [("no", probability - 0.02)] * minority + [("yes", probability)] * (30 - minority)


def cells_for(edges: dict[str, tuple[float, int]]) -> dict:
    """Return both one-word cells of each edge: steady when sequential, `minority` no answers under load."""
    cells = {}
    for edge_id, (probability, minority) in edges.items():
        word = "yes" if probability >= 0.5 else "no"
        cells[(edge_id, Load.SEQUENTIAL, AnswerFormat.ONE_WORD)] = make_cell(
            edge_id, Load.SEQUENTIAL, steady(word, probability)
        )
        cells[(edge_id, Load.MIXED, AnswerFormat.ONE_WORD)] = make_cell(
            edge_id, Load.MIXED, split(minority, probability)
        )
    return cells


def write_cell(folder: Path, name: str, records: list[PilotRecord]) -> None:
    """Write one cell's records to a JSON Lines file in the folder."""
    folder.mkdir(parents=True, exist_ok=True)
    lines = []
    for record in records:
        lines.append(record.model_dump_json() + "\n")
    (folder / name).write_text("".join(lines), encoding="utf-8")


def test_flip_rate_follows_the_proposals_formula() -> None:
    """Identical routes give 0; two yes and one no give 1 - 2/6; an even split of 30 gives 1 - 420/870."""
    assert flip_rate(["yes"] * 30) == 0
    assert flip_rate(["yes", "yes", "no"]) == pytest.approx(2 / 3)
    assert flip_rate(["yes"] * 15 + ["no"] * 15) == pytest.approx(1 - 420 / 870)


def test_no_verdict_counts_as_its_own_route() -> None:
    """A replay with no verdict differs from both yes and no."""
    assert minority_count(["yes", "yes", "none"]) == 1
    assert flip_rate(["yes", "no", "none"]) == 1


def test_clopper_pearson_matches_known_intervals() -> None:
    """0 of 30 gives (0, 1 - 0.025^(1/30)); 3 of 30 gives about (0.0211, 0.2653)."""
    low, high = clopper_pearson(0, 30)
    assert low == 0
    assert high == pytest.approx(1 - 0.025 ** (1 / 30), abs=1e-6)
    low, high = clopper_pearson(3, 30)
    assert low == pytest.approx(0.0211, abs=1e-4)
    assert high == pytest.approx(0.2653, abs=1e-4)


def test_first_divergence_finds_the_first_differing_token() -> None:
    """Identical answers have no divergence; otherwise it is the first index where any answer differs."""
    assert first_divergence([["a", "b"], ["a", "b"]]) is None
    assert first_divergence([["a", "b", "c"], ["a", "b", "d"], ["a", "b", "c"]]) == 2
    assert first_divergence([["a", "b"], ["a", "b", "c"]]) == 2


def test_no_close_call_flips_is_outcome_c() -> None:
    """When only a moderate edge flips, the outcome is C: close calls are what the rule asks about."""
    summaries = summarize_cells(cells_for({"close": (0.5, 0), "moderate": (0.75, 4)}))
    letter, _reasons = decide(summaries, {"close": "close", "moderate": "moderate"})
    assert letter == "C"


def test_close_call_flips_two_below_the_threshold_is_outcome_c() -> None:
    """Two minority answers out of 30 is below the threshold of three, so it is not a meaningful flip."""
    summaries = summarize_cells(cells_for({"close": (0.5, 2), "clear": (0.99, 0)}))
    letter, _reasons = decide(summaries, {"close": "close", "clear": "clear"})
    assert letter == "C"


def test_flips_only_where_the_first_call_was_uncertain_is_outcome_a() -> None:
    """A close call flips under load and the confident edges do not: the first call predicts the flips."""
    summaries = summarize_cells(cells_for({"close": (0.5, 3), "clear": (0.99, 0), "moderate": (0.8, 0)}))
    letter, _reasons = decide(summaries, {"close": "close", "clear": "clear", "moderate": "moderate"})
    assert letter == "A"


def test_a_flip_outside_the_predicted_range_is_outcome_b() -> None:
    """A close call flips, but so does an edge whose first call gave 0.8: the first call does not predict."""
    summaries = summarize_cells(cells_for({"close": (0.5, 5), "moderate": (0.8, 3)}))
    letter, reasons = decide(summaries, {"close": "close", "moderate": "moderate"})
    assert letter == "B"
    assert "moderate/one_word/mixed flips with a first-call probability of 0.8000" in reasons


def test_report_lists_every_cell_and_the_outcome() -> None:
    """The report has one row per cell, ending with the fewest requests in flight, then the outcome."""
    summaries = summarize_cells(cells_for({"close": (0.5, 3)}))
    text = report(summaries, {"close": "close"})
    rows = {}
    for line in text.splitlines():
        if line.startswith("| close/"):
            rows[line.split(" | ")[0]] = line
    assert rows["| close/one_word/mixed"].startswith("| close/one_word/mixed | close | no 3, yes 27 |")
    assert rows["| close/one_word/mixed"].endswith("| 15 |")
    assert rows["| close/one_word/sequential"].startswith("| close/one_word/sequential | close | yes 30 |")
    assert rows["| close/one_word/sequential"].endswith("| 0 |")
    assert "## Outcome: A" in text


def test_a_cell_run_twice_is_refused(tmp_path: Path) -> None:
    """Two records files for one cell stop the analysis rather than letting one be chosen."""
    cell = make_cell("close", Load.SEQUENTIAL, steady("yes", 0.5))
    write_cell(tmp_path, "first.jsonl", cell)
    write_cell(tmp_path, "second.jsonl", cell)
    with pytest.raises(ValueError, match="more than one records file"):
        read_cells(tmp_path)


def test_no_records_is_refused(tmp_path: Path) -> None:
    """An empty pilot folder is an error, not outcome C."""
    with pytest.raises(ValueError, match="no pilot records"):
        read_cells(tmp_path)


def test_screening_sets_each_edges_class(tmp_path: Path) -> None:
    """The one-word screening probability of each edge decides its class."""
    write_cell(tmp_path, "close.jsonl", make_cell("close", Load.SEQUENTIAL, [("yes", 0.55)]))
    write_cell(tmp_path, "clear.jsonl", make_cell("clear", Load.SEQUENTIAL, [("no", 0.02)]))
    assert screening_classes(tmp_path) == {"close": "close", "clear": "clear"}


def test_varied_cells_take_their_first_call_from_the_baseline() -> None:
    """A follow-up cell's first-call probability is replay 0 of the first pilot's sequential cell."""
    baseline = cells_for({"close": (0.55, 0)})
    varied = {("close", Load.VARIED, AnswerFormat.ONE_WORD): make_cell("close", Load.VARIED, split(4, 0.5))}
    summaries = summarize_cells(varied, baseline)
    assert summaries[("close", Load.VARIED, AnswerFormat.ONE_WORD)][
        "first_call_probability"
    ] == pytest.approx(0.55)


def test_opposite_steady_cells_pool_into_a_meaningful_flip() -> None:
    """All-yes sequential, all-no varied: neither cell flips, but the pooled cell does, 30 in 60."""
    sequential = {
        ("close", Load.SEQUENTIAL, AnswerFormat.ONE_WORD): make_cell(
            "close", Load.SEQUENTIAL, steady("yes", 0.55)
        )
    }
    varied = {
        ("close", Load.VARIED, AnswerFormat.ONE_WORD): make_cell("close", Load.VARIED, steady("no", 0.45))
    }
    cell_summaries = summarize_cells(varied, sequential)
    assert not is_meaningful_flip(cell_summaries[("close", Load.VARIED, AnswerFormat.ONE_WORD)])

    pooled = summarize_cells(pool_cells([sequential, varied]), sequential)
    pooled_summary = pooled[("close", None, AnswerFormat.ONE_WORD)]
    assert pooled_summary["replays"] == 60
    assert pooled_summary["minority"] == 30
    letter, _reasons = decide(pooled, {"close": "close"})
    assert letter == "A"


def test_meaningful_share_scales_with_the_number_of_replays() -> None:
    """3 in 30 and 9 in 90 are meaningful flips; 2 in 30 and 8 in 90 are not."""
    assert is_meaningful_flip({"minority": 3, "replays": 30})
    assert not is_meaningful_flip({"minority": 2, "replays": 30})
    assert is_meaningful_flip({"minority": 9, "replays": 90})
    assert not is_meaningful_flip({"minority": 8, "replays": 90})
