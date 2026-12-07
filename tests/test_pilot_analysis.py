"""Tests for the pilot analysis: the measures, the interval, and the decision rules on constructed cells."""

import json
import math
import sys
from pathlib import Path

import pytest
from stand_ins import reasoning_response

from cgee.pilot import build_pilot_record, load_pilot_settings
from cgee.pilot_analysis import (
    all_records,
    clopper_pearson,
    decide,
    environment_section,
    extra_sections,
    first_divergence,
    flip_rate,
    follow_up_report,
    fork_table,
    is_meaningful_flip,
    lock_in_table,
    main,
    minority_count,
    only_analysed_edges,
    pool_cells,
    read_cells,
    report,
    screening_classes,
    server_state_at,
    summarize_cells,
    verdict_gap_steps,
    verdict_gap_table,
    verdict_probability_table,
)
from cgee.schemas import AnswerFormat, BackgroundSpan, Load, PilotRecord, TokenAlternative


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


def test_stages_of_a_cell_are_merged_in_replay_order(tmp_path: Path) -> None:
    """A cell run as replays 0 to 1, then 2 to 4, is read as one cell of 5 replays."""
    cell = make_cell("close", Load.SEQUENTIAL, steady("yes", 0.5)[:5])
    # The later stage's file sorts first, so the merge cannot rely on file order.
    write_cell(tmp_path, "a-later.jsonl", cell[2:])
    write_cell(tmp_path, "b-first.jsonl", cell[:2])
    merged = read_cells(tmp_path)[("close", Load.SEQUENTIAL, AnswerFormat.ONE_WORD)]
    indices = []
    for record in merged:
        indices.append(record.replay_index)
    assert indices == [0, 1, 2, 3, 4]


def test_stages_that_skip_or_repeat_replays_are_refused(tmp_path: Path) -> None:
    """Replays 0 to 1 with 3 to 4 leave a gap, and 0 to 1 with 1 to 4 repeat one: both are refused."""
    cell = make_cell("close", Load.SEQUENTIAL, steady("yes", 0.5)[:5])
    write_cell(tmp_path / "gap", "first.jsonl", cell[:2])
    write_cell(tmp_path / "gap", "second.jsonl", cell[3:])
    write_cell(tmp_path / "overlap", "first.jsonl", cell[:2])
    write_cell(tmp_path / "overlap", "second.jsonl", cell[1:])
    for folder in ("gap", "overlap"):
        with pytest.raises(ValueError, match="more than one records file"):
            read_cells(tmp_path / folder)


def test_a_cell_missing_its_first_stage_is_refused(tmp_path: Path) -> None:
    """A cell whose only file starts at replay 2 is refused as missing its first stage."""
    cell = make_cell("close", Load.SEQUENTIAL, steady("yes", 0.5)[:5])
    write_cell(tmp_path, "later.jsonl", cell[2:])
    with pytest.raises(ValueError, match="its first stage is missing"):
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


# A background request that produces output from 100 ms to 900 ms after the replay is sent, and one
# that reads its 800-token prompt from 150 ms until its output starts at 400 ms.
PRODUCING = BackgroundSpan(
    sent_ms=-500, first_output_ms=100, finished_ms=900, prompt_tokens=300, completion_tokens=64
)
READING = BackgroundSpan(
    sent_ms=150, first_output_ms=400, finished_ms=950, prompt_tokens=800, completion_tokens=64
)


def high_record(replay_index: int, tokens: list[str], timeline: list[BackgroundSpan]) -> PilotRecord:
    """Return a high-load reasoning record whose tokens arrive 100 ms apart, with the given timeline."""
    edge = {"edge_id": "close", "condition": "The tests passed.", "snapshot": "1 passed"}
    token_times_ms = []
    for index in range(len(tokens)):
        token_times_ms.append(100.0 * (index + 1))
    return build_pilot_record(
        edge,
        reasoning_response(tokens, math.log(0.9), math.log(0.1)),
        replay_index,
        "pilot-close-high",
        load_pilot_settings(),
        1000.0,
        Load.HIGH,
        AnswerFormat.REASONING,
        12,
        token_times_ms,
        timeline,
    )


YES_TOKENS = ["Clean", " build", ".", " Final answer:", " yes"]
NO_TOKENS = ["Clean", " build", " but", " warnings", ".", " Final answer:", " no"]


def test_server_state_counts_producing_and_reading_requests() -> None:
    """At 50 ms the first request still reads its prompt; at 200 ms it produces while the second reads."""
    record = high_record(0, YES_TOKENS, [PRODUCING, READING])
    assert server_state_at(record, 50) == {"producing": 0, "reading": 1, "prompt_tokens_read": 300}
    assert server_state_at(record, 200) == {"producing": 1, "reading": 1, "prompt_tokens_read": 800}
    assert server_state_at(record, 400) == {"producing": 2, "reading": 0, "prompt_tokens_read": 0}
    assert server_state_at(record, 950) == {"producing": 0, "reading": 0, "prompt_tokens_read": 0}


def test_fork_is_the_first_token_off_the_majoritys_path() -> None:
    """A no answer forks where it leaves its nearest yes answer, token 2, not the first one, token 0."""
    records = [
        high_record(0, ["Tidy"] + YES_TOKENS[1:], [PRODUCING]),
        high_record(1, YES_TOKENS, [PRODUCING]),
        high_record(2, NO_TOKENS, [PRODUCING, READING]),
    ]
    lines = fork_table(records)
    assert len(lines) == 3
    assert lines[2].startswith(
        '| 2 | no | 2 | `"."` → `" but"` | 12 | 1 | 1 | 800 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |'
    )


def test_no_minority_means_no_forks() -> None:
    """A cell where every replay agrees has nothing to fork from."""
    records = [high_record(0, YES_TOKENS, [PRODUCING]), high_record(1, YES_TOKENS, [PRODUCING])]
    assert fork_table(records) == ["Every replay took the majority route, so there are no forks."]


def test_a_tie_has_no_majority() -> None:
    """With as many yes as no answers there is no majority path, so no fork is reported."""
    records = [high_record(0, YES_TOKENS, [PRODUCING]), high_record(1, NO_TOKENS, [PRODUCING])]
    assert fork_table(records) == ["The two routes tie, so the cell has no majority to fork from."]


def test_pooling_keeps_only_the_analysed_edges() -> None:
    """Pooled cells of edges the run did not ask about are left out of its pooled outcome."""
    baseline = cells_for({"close": (0.55, 0), "other": (0.9, 0)})
    high = {("close", Load.HIGH, AnswerFormat.REASONING): [high_record(0, YES_TOKENS, [PRODUCING])]}
    kept = only_analysed_edges(pool_cells([baseline, high]), high)
    assert list(kept) == [("close", None, AnswerFormat.REASONING)]


def test_follow_up_title_follows_the_load() -> None:
    """A high-load run is titled as one, names its extra pooled folder, and counts every folder."""
    baseline = cells_for({"close": (0.55, 0)})
    varied = {("close", Load.VARIED, AnswerFormat.ONE_WORD): make_cell("close", Load.VARIED, split(4, 0.5))}
    summaries = summarize_cells(varied, baseline)
    pooled = summarize_cells(pool_cells([baseline, varied]), baseline)
    text = follow_up_report(summaries, pooled, {"close": "close"}, Path("v"), Path("b"), [])
    assert text.startswith("# Varied-Load Follow-Up Results")
    assert "under every load in both folders." in text

    high = {("close", Load.HIGH, AnswerFormat.ONE_WORD): make_cell("close", Load.VARIED, split(4, 0.5))}
    high_summaries = summarize_cells(high, baseline)
    text = follow_up_report(high_summaries, pooled, {"close": "close"}, Path("h"), Path("b"), [Path("v")])
    assert text.startswith("# High-Load Pilot Results")
    assert "Pooled cells also take the records in `v/`." in text
    assert "under every load in all 3 folders." in text


def write_run_log(run_log: Path, run_id: str, commit: str, modified: bool) -> None:
    """Append a started and a completed entry for one run to a run log."""
    started = {
        "schema_version": 1,
        "run_id": run_id,
        "recorded_at": "2026-12-05T00:00:00Z",
        "backfilled": False,
        "note": None,
        "event": "started",
        "tool": "cgee.pilot",
        "policy": "single_shot",
        "edge_id": "close",
        "edge_file": "corpus/pilot/close.json",
        "snapshot_hash": "0" * 64,
        "replays_requested": 30,
        "output_file": "data/pilot/x.jsonl",
        "serving_manifest": "configs/pilot_server.yaml",
        "code_commit": commit,
        "code_modified": modified,
    }
    finished = {
        "schema_version": 1,
        "run_id": run_id,
        "recorded_at": "2026-12-05T00:01:00Z",
        "backfilled": False,
        "note": None,
        "event": "finished",
        "status": "completed",
        "replays_collected": 30,
        "output_file": "data/pilot/x.jsonl",
        "error": None,
    }
    with run_log.open("a", encoding="utf-8") as log:
        log.write(json.dumps(started) + "\n")
        log.write(json.dumps(finished) + "\n")


def test_environment_names_the_model_stack_and_each_runs_code(tmp_path: Path) -> None:
    """The section reads the model from the records, the stack from the manifests, the code from the log."""
    cells = cells_for({"close": (0.55, 0)})
    run_log = tmp_path / "run_log.jsonl"
    write_run_log(run_log, "pilot-close-sequential", "a" * 40, False)
    write_run_log(run_log, "pilot-close-mixed", "b" * 40, True)
    records = all_records([cells])
    rows = {}
    for line in environment_section(records, run_log):
        if line.startswith("| ") and not line.startswith("| Item"):
            item, value = line[2:-2].split(" | ", 1)
            rows[item] = value
    assert rows["Model"] == "Qwen/Qwen3.5-9B, revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a`"
    assert (
        rows["Serving manifest"] == "`configs/pilot_server.yaml`, built on `configs/serving_environment.yaml`"
    )
    assert rows["Server flags changed"] == "`--max-num-seqs 16`"
    assert rows["GPU"].startswith("NVIDIA A40")
    assert rows["Runs"] == (
        "2 runs, 2 logged as completed. Code commits: `aaaaaaa` (1), `bbbbbbb` (1). "
        "Runs with uncommitted changes: 1."
    )


def test_environment_lists_a_shared_base_manifest_once(tmp_path: Path) -> None:
    """Records from the pinned and the temporary server name both manifests but one machine."""
    cells = cells_for({"close": (0.55, 0)})
    run_log = tmp_path / "run_log.jsonl"
    write_run_log(run_log, "pilot-close-sequential", "a" * 40, False)
    write_run_log(run_log, "pilot-close-mixed", "a" * 40, False)
    records = all_records([cells])
    pinned_run = records[0].run.model_copy(update={"serving_manifest": "configs/serving_environment.yaml"})
    records[0] = records[0].model_copy(update={"run": pinned_run})
    items = []
    for line in environment_section(records, run_log):
        if line.startswith("| ") and not line.startswith("| Item"):
            items.append(line[2:-2].split(" | ", 1)[0])
    assert items.count("Serving manifest") == 2
    assert items.count("Machine") == 1
    assert items.count("Software") == 1


def test_environment_reports_runs_missing_from_the_log(tmp_path: Path) -> None:
    """A run with records but no log entry is reported, not silently left out."""
    cells = cells_for({"close": (0.55, 0)})
    run_log = tmp_path / "run_log.jsonl"
    write_run_log(run_log, "pilot-close-sequential", "a" * 40, False)
    records = all_records([cells])
    runs = environment_section(records, run_log)[-1]
    assert runs.endswith("Runs missing from the run log: 1. |")


def test_environment_describes_only_the_records_the_results_use(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A follow-up of one edge counts that edge's runs, not every run in the folders it pools from."""
    baseline_dir = tmp_path / "baseline"
    for (edge_id, load, _answer_format), records in cells_for(
        {"close": (0.55, 0), "other": (0.9, 0)}
    ).items():
        write_cell(baseline_dir, f"{edge_id}-{load.value}.jsonl", records)
    data_dir = tmp_path / "varied"
    write_cell(data_dir, "close-varied.jsonl", make_cell("close", Load.VARIED, split(4, 0.5)))
    screening_dir = tmp_path / "screening"
    write_cell(screening_dir, "close.jsonl", make_cell("close", Load.SEQUENTIAL, [("yes", 0.55)]))
    run_log = tmp_path / "run_log.jsonl"
    run_log.write_text("", encoding="utf-8")
    results = tmp_path / "results.md"
    arguments = [
        "pilot_analysis",
        "--data-dir",
        str(data_dir),
        "--baseline-dir",
        str(baseline_dir),
        "--screening-dir",
        str(screening_dir),
        "--run-log",
        str(run_log),
        "--results",
        str(results),
    ]
    monkeypatch.setattr(sys, "argv", arguments)
    main()
    runs = results.read_text(encoding="utf-8").splitlines()[-1]
    # close/sequential, close/mixed and close/varied; other's two cells are not in these results.
    assert runs.startswith("| Runs | 3 runs,")


def reasoning_record(
    replay_index: int, tokens: list[str], yes_probability: float, alternatives_at_1: list[tuple[str, float]]
) -> PilotRecord:
    """Return a sequential reasoning record that keeps its alternatives, with given ones at token 1."""
    edge = {"edge_id": "close", "condition": "The tests passed.", "snapshot": "1 passed"}
    response = reasoning_response(tokens, math.log(yes_probability), math.log(1 - yes_probability))
    entry = response["choices"][0]["logprobs"]["content"][1]
    entry["top_logprobs"] = []
    for token, probability in alternatives_at_1:
        entry["top_logprobs"].append({"token": token, "logprob": math.log(probability)})
    return build_pilot_record(
        edge,
        response,
        replay_index,
        "pilot-close-reasoning",
        load_pilot_settings(),
        10.0,
        Load.SEQUENTIAL,
        AnswerFormat.REASONING,
        0,
        alternatives=5,
    )


YES_ANSWER = ["Fine", " that", " is ok.", " Final answer:", " yes"]
NO_ANSWER = ["Fine", ",", " not ok.", " Final answer:", " no"]


def swap_cell() -> list[PilotRecord]:
    """Return a cell of 3 yes answers and 2 no answers that part at token 1, " that" against ","."""
    return [
        reasoning_record(0, YES_ANSWER, 0.8, [(" that", 0.7), (",", 0.2)]),
        reasoning_record(1, YES_ANSWER, 0.8, [(" that", 0.7), (",", 0.2)]),
        # This one did not keep "," among its alternatives.
        reasoning_record(2, YES_ANSWER, 0.8, [(" that", 0.9)]),
        reasoning_record(3, NO_ANSWER, 0.3, [(",", 0.5), (" that", 0.4)]),
        reasoning_record(4, NO_ANSWER, 0.1, [(",", 0.6), (" that", 0.3)]),
    ]


def test_lock_in_row_gives_the_swap_and_both_sides_margins() -> None:
    """The no answers lock in at token 1 by gaps 0.1 and 0.3; two yes answers chose " that" by 0.5."""
    lines = lock_in_table(swap_cell())
    assert lines[2] == (
        '| 1 | `"Fine"` | `" that"` → `","` | 2 | 0.100 / 0.200 / 0.300 | 3 | 0.500 / 0.500 / 0.500 | 1 |'
    )
    assert len(lines) == 3


def test_verdict_probability_is_that_of_the_verdict_given() -> None:
    """A yes answer reports P(yes); a no answer reports 1 - P(yes)."""
    cells = {("close", Load.SEQUENTIAL, AnswerFormat.REASONING): swap_cell()}
    lines = verdict_probability_table(cells)
    assert lines[2] == "| close/reasoning/sequential | no | 2 | 0.7000 / 0.8000 / 0.9000 |"
    assert lines[3] == "| close/reasoning/sequential | yes | 3 | 0.8000 / 0.8000 / 0.8000 |"


def run_loads_together(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, title: list[str]) -> Path:
    """Analyse mixed and varied cells, taking first-call probabilities from another folder.

    The first-call folder also holds another edge's sequential cell, which these results do not use.
    """
    first_call_dir = tmp_path / "first-call"
    write_cell(
        first_call_dir, "close-sequential.jsonl", make_cell("close", Load.SEQUENTIAL, steady("yes", 0.55))
    )
    write_cell(
        first_call_dir, "other-sequential.jsonl", make_cell("other", Load.SEQUENTIAL, steady("yes", 0.9))
    )
    data_dir = tmp_path / "data"
    write_cell(data_dir, "close-mixed.jsonl", make_cell("close", Load.MIXED, split(2, 0.5)))
    write_cell(data_dir, "close-varied.jsonl", make_cell("close", Load.VARIED, split(4, 0.5)))
    run_log = tmp_path / "run_log.jsonl"
    run_log.write_text("", encoding="utf-8")
    results = tmp_path / "results.md"
    arguments = ["pilot_analysis", "--data-dir", str(data_dir), "--first-call-dir", str(first_call_dir)]
    arguments += title + ["--run-log", str(run_log), "--results", str(results)]
    monkeypatch.setattr(sys, "argv", arguments)
    main()
    return results


def test_loads_together_pools_only_the_runs_own_cells(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both loads pool into 60 replays with 6 minority answers; the first-call folder is not pooled in."""
    results = run_loads_together(tmp_path, monkeypatch, ["--title", "Loads Together"])
    text = results.read_text(encoding="utf-8")
    assert text.startswith("# Loads Together\n")
    assert "| close/one_word/mixed | " in text
    assert "| close/one_word/varied | " in text
    assert "| close/one_word/pooled | unclassified | no 6, yes 54 |" in text
    assert "first-call probabilities from the sequential cells in" in text


def test_loads_together_environment_counts_the_first_call_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The environment counts the mixed, varied and first-call runs, but not the unused edge's run."""
    results = run_loads_together(tmp_path, monkeypatch, ["--title", "Loads Together"])
    runs = results.read_text(encoding="utf-8").splitlines()[-1]
    assert runs.startswith("| Runs | 3 runs,")


def test_loads_together_needs_a_title(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Without --title the command stops with a usage error."""
    with pytest.raises(SystemExit):
        run_loads_together(tmp_path, monkeypatch, [])


def test_stages_with_and_without_alternatives_are_refused(tmp_path: Path) -> None:
    """A cell whose first stage kept token alternatives and whose second did not cannot be merged."""
    with_alternatives = swap_cell()
    without = []
    for record in swap_cell():
        without.append(record.model_copy(update={"token_alternatives": None}))
    write_cell(tmp_path, "first.jsonl", with_alternatives[:2])
    write_cell(tmp_path, "second.jsonl", without[2:])
    with pytest.raises(ValueError, match="mixes records with and without token alternatives"):
        read_cells(tmp_path)


def test_extra_sections_are_separated_by_a_blank_line() -> None:
    """The fork section's heading follows the verdict table after a blank line, so the table ends there."""
    cells = {
        ("close", Load.SEQUENTIAL, AnswerFormat.REASONING): swap_cell(),
        ("close", Load.HIGH, AnswerFormat.REASONING): [high_record(0, YES_TOKENS, [PRODUCING])],
    }
    lines = extra_sections(cells)
    heading = lines.index("## Server state at each fork")
    assert lines[heading - 1] == ""
    assert lines[heading - 2].startswith("| close/reasoning/sequential |")


def with_verdict_alternatives(record: PilotRecord, alternatives: list[tuple[str, float]]) -> PilotRecord:
    """Return a copy of the record whose verdict token kept the given (token, logprob) alternatives."""
    kept = list(record.token_alternatives)
    verdict_alternatives = []
    for token, logprob in alternatives:
        verdict_alternatives.append(TokenAlternative(token=token, logprob=logprob))
    kept[record.verdict_position] = verdict_alternatives
    return record.model_copy(update={"token_alternatives": kept})


def test_verdict_gap_is_counted_in_steps_from_each_words_best_spelling() -> None:
    """Yes at -0.5 against no at -0.75 is 2 steps; a second, weaker spelling of yes is ignored."""
    record = with_verdict_alternatives(swap_cell()[0], [(" yes", -0.5), (" no", -0.75), ("yes", -3.0)])
    assert verdict_gap_steps(record) == 2
    tied = with_verdict_alternatives(swap_cell()[0], [(" no", -0.7), (" Yes", -0.7)])
    assert verdict_gap_steps(tied) == 0
    missing = with_verdict_alternatives(swap_cell()[0], [(" yes", -0.1), (" maybe", -3.0)])
    assert verdict_gap_steps(missing) is None


def test_verdict_gap_table_counts_answers_per_route_and_gap() -> None:
    """Two yes answers 2 steps apart and one without no kept give two rows for the yes route."""
    records = [
        with_verdict_alternatives(swap_cell()[0], [(" yes", -0.5), (" no", -0.75)]),
        with_verdict_alternatives(swap_cell()[1], [(" yes", -0.5), (" no", -0.75)]),
        with_verdict_alternatives(swap_cell()[2], [(" yes", -0.1)]),
    ]
    lines = verdict_gap_table({("close", Load.SEQUENTIAL, AnswerFormat.REASONING): records})
    assert lines[2:] == [
        "| close/reasoning/sequential | yes | 2 | 2 |",
        "| close/reasoning/sequential | yes | not kept | 1 |",
    ]
