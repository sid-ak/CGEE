"""Tests for the fragility gate prototype: near-ties, branch requests and records, flags and the fit."""

import math
from pathlib import Path

import pytest
from stand_ins import SMOKE_EDGE, reasoning_response

from cgee.fragility import (
    branch_body,
    check_edge,
    first_answer,
    fitted_settings,
    is_flagged,
    near_ties,
    read_branches,
    report,
)
from cgee.pilot import VERDICT_MARKER, read_records
from cgee.predictors import p4_flags
from cgee.replay import load_edge
from cgee.schemas import AnswerFormat, BranchRecord, DecisionRecord, Load
from cgee.serving import load_server_settings
from cgee.study import build_study_record

FIRST_TOKENS = ["The", " build", " has", " warnings", ".", f" {VERDICT_MARKER}", " yes"]


def first_answer_response(gaps: dict[int, float]) -> dict:
    """Return a reasoning answer whose token at each given position leads a rival by the given gap."""
    response = reasoning_response(FIRST_TOKENS, math.log(0.9), math.log(0.1))
    entries = response["choices"][0]["logprobs"]["content"]
    for position, gap in gaps.items():
        entries[position]["logprob"] = -0.5
        entries[position]["top_logprobs"] = [
            {"token": FIRST_TOKENS[position], "logprob": -0.5},
            {"token": f"<rival{position}>", "logprob": -0.5 - gap},
        ]
    return response


def first_record(gaps: dict[int, float]) -> DecisionRecord:
    """Return a pinned study record of the first answer, keeping 5 alternatives per token."""
    return build_study_record(
        load_edge(SMOKE_EDGE),
        first_answer_response(gaps),
        0,
        "study-pinned-run",
        load_server_settings(),
        10.0,
        Load.SEQUENTIAL,
        AnswerFormat.REASONING,
        0,
        alternatives=5,
    )


def test_near_ties_are_the_close_positions_before_the_verdict() -> None:
    """Gaps of 0, 0.125 and 0.25 count within 0.25; a gap of 0.375 does not; the verdict is never branched."""
    record = first_record({1: 0.0, 2: 0.375, 3: 0.125, 4: 0.25})
    ties = near_ties(record.calls[0], 0.25)
    positions = []
    for tie in ties:
        positions.append(tie["position"])
    assert positions == [1, 3, 4]
    assert ties[0]["rival"] == "<rival1>"


def test_branch_request_continues_the_answer_from_the_rival() -> None:
    """The answer up to the near-tie and the rival token are sent as an unfinished assistant message."""
    record = first_record({3: 0.0})
    tie = near_ties(record.calls[0], 0.25)[0]
    body = branch_body(load_edge(SMOKE_EDGE), record.calls[0], tie, load_server_settings())
    assert body["messages"][-1] == {"role": "assistant", "content": "The build has<rival3>"}
    assert body["continue_final_message"] is True
    assert body["add_generation_prompt"] is False


def busy_record(gaps: dict[int, float]) -> DecisionRecord:
    """Return a busy-server study record of the first answer, with near-ties at the given positions."""
    return build_study_record(
        load_edge(SMOKE_EDGE),
        first_answer_response(gaps),
        0,
        "study-busy-run",
        load_server_settings(),
        10.0,
        Load.CONSTANT,
        AnswerFormat.REASONING,
        15,
        background_timeline=[],
        alternatives=5,
    )


def branching_ask(verdicts: dict[str, str]):
    """Return a stand-in that continues each branch to the verdict listed for its rival token."""

    def ask(body: dict, endpoint: str) -> tuple[dict, float]:
        """Answer the branch with the verdict its rival token leads to."""
        prefix = body["messages"][-1]["content"]
        rival = prefix[prefix.index("<rival") :]
        tokens = [" then", ".", f" {VERDICT_MARKER}", f" {verdicts[rival]}"]
        return reasoning_response(tokens, math.log(0.5), math.log(0.5)), 4.0

    return ask


def write_first(records_dir: Path, gaps: dict[int, float]) -> None:
    """Write one pinned first answer to a records folder."""
    records_dir.mkdir(parents=True)
    (records_dir / "first.jsonl").write_text(first_record(gaps).model_dump_json() + "\n", encoding="utf-8")


def test_check_edge_branches_closest_first_and_logs_one_run(tmp_path: Path) -> None:
    """Every near-tie is branched, closest first, each record reading its verdict from the whole answer."""
    write_first(tmp_path / "records", {1: 0.25, 3: 0.0})
    ask = branching_ask({"<rival1>": "no", "<rival3>": "yes"})
    path = check_edge(
        SMOKE_EDGE, tmp_path / "records", tmp_path / "branches", tmp_path / "log.jsonl", ask=ask
    )
    records = read_records(path, BranchRecord)
    assert [record.position for record in records] == [3, 1]
    assert [record.verdict for record in records] == [True, False]
    assert records[1].answer_tokens[:2] == ["The", "<rival1>"]
    assert len((tmp_path / "log.jsonl").read_text(encoding="utf-8").splitlines()) == 2


@pytest.mark.parametrize(
    ("gap", "limit", "flagged"),
    [(0.0, 0, False), (0.25, 0, True), (0.25, 1, False), (0.25, 2, True)],
)
def test_flag_depends_on_the_gap_and_the_branch_limit(
    tmp_path: Path, gap: float, limit: int, flagged: bool
) -> None:
    """Only the branch at gap 0.25 turns the verdict, so it needs that gap and room for a second branch."""
    write_first(tmp_path / "records", {1: 0.25, 3: 0.0})
    ask = branching_ask({"<rival1>": "no", "<rival3>": "yes"})
    path = check_edge(
        SMOKE_EDGE, tmp_path / "records", tmp_path / "branches", tmp_path / "log.jsonl", ask=ask
    )
    branches = read_records(path, BranchRecord)
    assert is_flagged(True, branches, gap, limit) is flagged


def test_fitted_setting_is_the_smallest_that_separates() -> None:
    """The fragile edge needs gap 0.25; the robust edge is never flagged; 0.25 with one branch suffices."""
    flags = {"fragile-edge": {}, "robust-edge": {}}
    for gap in [0.0, 0.125, 0.25, 0.375, 0.5]:
        for limit in [1, 2, 4, 8, 0]:
            flags["fragile-edge"][(gap, limit)] = gap >= 0.25
            flags["robust-edge"][(gap, limit)] = False
    assert fitted_settings(flags, ["fragile-edge"]) == (0.25, 1)
    flags["robust-edge"][(0.25, 1)] = True
    assert fitted_settings(flags, ["fragile-edge"]) == (0.25, 2)


def test_fit_refuses_a_fragile_edge_without_flags() -> None:
    """A known-fragile edge missing from the flags is an error, not an edge the fit may ignore."""
    flags = {"robust-edge": {}}
    for gap in [0.0, 0.125, 0.25, 0.375, 0.5]:
        for limit in [1, 2, 4, 8, 0]:
            flags["robust-edge"][(gap, limit)] = False
    with pytest.raises(ValueError, match="fragile-edge"):
        fitted_settings(flags, ["fragile-edge"])


def test_report_counts_a_fragile_edge_with_nothing_to_branch_as_never_flagged(tmp_path: Path) -> None:
    """A fragile edge whose answer had no near-tie is never flagged, so no setting separates the edges.

    Smoke-tests-pass is branched and never reaches the other verdict. Left out of the fit, the
    tie-less fragile edge would let gap 0 with one branch count as flagging exactly the fragile edges.
    """
    write_first(tmp_path / "records", {1: 0.25})
    tie_less = first_record({}).model_copy(update={"edge_id": "tie-less-edge"})
    (tmp_path / "records" / "second.jsonl").write_text(tie_less.model_dump_json() + "\n", encoding="utf-8")
    ask = branching_ask({"<rival1>": "yes"})
    check_edge(SMOKE_EDGE, tmp_path / "records", tmp_path / "branches", tmp_path / "log.jsonl", ask=ask)
    text = report(tmp_path / "records", tmp_path / "branches", ["tie-less-edge"], {})
    assert "| tie-less-edge | True | 0 | 0 |" in text
    assert "No gap and branch limit flag exactly the edges known to flip." in text
    with pytest.raises(ValueError, match="tie-les-edge"):
        report(tmp_path / "records", tmp_path / "branches", ["tie-les-edge"], {})


def test_report_refuses_edges_known_to_flip_with_no_branches_at_all(tmp_path: Path) -> None:
    """An empty branches folder gives the fit nothing to check, so naming a fragile edge is refused."""
    write_first(tmp_path / "records", {})
    (tmp_path / "branches").mkdir()
    with pytest.raises(ValueError, match="holds no branches"):
        report(tmp_path / "records", tmp_path / "branches", ["smoke-tests-pass"], {})


def test_report_shows_the_lock_in_points_and_the_fit(tmp_path: Path) -> None:
    """The report finds the near-tie at a known fork and names the setting that flags the edge."""
    write_first(tmp_path / "records", {1: 0.25, 3: 0.0})
    ask = branching_ask({"<rival1>": "no", "<rival3>": "yes"})
    check_edge(SMOKE_EDGE, tmp_path / "records", tmp_path / "branches", tmp_path / "log.jsonl", ask=ask)
    assert list(read_branches(tmp_path / "branches", Load.SEQUENTIAL)) == [
        ("smoke-tests-pass", Load.SEQUENTIAL)
    ]
    assert read_branches(tmp_path / "branches", Load.CONSTANT) == {}
    text = report(
        tmp_path / "records", tmp_path / "branches", ["smoke-tests-pass"], {"smoke-tests-pass": [1, 2]}
    )
    assert "| 1 | yes | 0.250 | opposite |" in text
    assert "| 2 | no | | |" in text
    assert "Fitted setting: gap 0.25, branch limit 2" in text


def test_a_branch_records_both_probabilities_as_its_verdict(tmp_path: Path) -> None:
    """A yes branch has yes 1 and no 0, a no branch yes 0 and no 1: neither keeps a measured probability."""
    write_first(tmp_path / "records", {1: 0.25, 3: 0.0})
    ask = branching_ask({"<rival1>": "no", "<rival3>": "yes"})
    path = check_edge(
        SMOKE_EDGE, tmp_path / "records", tmp_path / "branches", tmp_path / "log.jsonl", ask=ask
    )
    records = read_records(path, BranchRecord)
    assert (records[0].yes_probability, records[0].no_probability) == (1.0, 0.0)
    assert (records[1].yes_probability, records[1].no_probability) == (0.0, 1.0)


def test_first_answer_is_taken_from_the_requested_load(tmp_path: Path) -> None:
    """With a busy and a pinned replay 0 in one folder, each load returns its own record."""
    pinned = first_record({3: 0.0})
    busy = busy_record({1: 0.0})
    folder = tmp_path / "records"
    folder.mkdir()
    (folder / "a-busy.jsonl").write_text(busy.model_dump_json() + "\n", encoding="utf-8")
    (folder / "b-pinned.jsonl").write_text(pinned.model_dump_json() + "\n", encoding="utf-8")
    assert first_answer(folder, "smoke-tests-pass", Load.SEQUENTIAL).run_id == "study-pinned-run"
    assert first_answer(folder, "smoke-tests-pass", Load.CONSTANT).run_id == "study-busy-run"


def test_p4_flag_reads_only_branches_of_busy_first_answers(tmp_path: Path) -> None:
    """Branches of the pinned answer would flag the edge, but only the busy answer's branches count."""
    pinned = first_record({1: 0.25})
    busy = busy_record({3: 0.0})
    records_dir = tmp_path / "records"
    records_dir.mkdir()
    (records_dir / "a-busy.jsonl").write_text(busy.model_dump_json() + "\n", encoding="utf-8")
    (records_dir / "b-pinned.jsonl").write_text(pinned.model_dump_json() + "\n", encoding="utf-8")
    ask = branching_ask({"<rival1>": "no", "<rival3>": "yes"})
    branches_dir = tmp_path / "branches"
    for source_load in (Load.SEQUENTIAL, Load.CONSTANT):
        check_edge(
            SMOKE_EDGE, records_dir, branches_dir, tmp_path / "log.jsonl", ask=ask, source_load=source_load
        )
    cells = {("smoke-tests-pass", Load.CONSTANT, AnswerFormat.REASONING): [busy]}
    assert p4_flags(branches_dir, cells, ["smoke-tests-pass"], 0.5, 0, Load.SEQUENTIAL) == {
        "smoke-tests-pass": False
    }


def test_an_answer_with_no_near_tie_is_not_branched_and_p4_passes_it(tmp_path: Path) -> None:
    """No near-tie: no run is logged, no file is written, and P4 does not flag the edge."""
    busy = busy_record({})
    records_dir = tmp_path / "records"
    records_dir.mkdir()
    (records_dir / "busy.jsonl").write_text(busy.model_dump_json() + "\n", encoding="utf-8")
    log = tmp_path / "log.jsonl"
    path = check_edge(
        SMOKE_EDGE, records_dir, tmp_path / "branches", log, ask=branching_ask({}), source_load=Load.CONSTANT
    )
    assert path is None
    assert not log.exists()
    cells = {("smoke-tests-pass", Load.CONSTANT, AnswerFormat.REASONING): [busy]}
    assert p4_flags(tmp_path / "branches", cells, ["smoke-tests-pass"], 0.0, 1, Load.SEQUENTIAL) == {
        "smoke-tests-pass": False
    }


def test_p4_refuses_an_answer_with_a_near_tie_but_no_branches(tmp_path: Path) -> None:
    """A near-tie within the gap with no branch recorded is an error, not a pass."""
    busy = busy_record({3: 0.0})
    cells = {("smoke-tests-pass", Load.CONSTANT, AnswerFormat.REASONING): [busy]}
    (tmp_path / "branches").mkdir()
    with pytest.raises(ValueError, match="no branches"):
        p4_flags(tmp_path / "branches", cells, ["smoke-tests-pass"], 0.0, 1, Load.SEQUENTIAL)


def test_p4_refuses_branches_made_at_a_narrower_gap(tmp_path: Path) -> None:
    """Branched up to gap 0 but read at 0.25: the near-tie at 0.25 has no branch, so the flag is refused."""
    busy = busy_record({1: 0.25, 3: 0.0})
    records_dir = tmp_path / "records"
    records_dir.mkdir()
    (records_dir / "busy.jsonl").write_text(busy.model_dump_json() + "\n", encoding="utf-8")
    ask = branching_ask({"<rival1>": "no", "<rival3>": "yes"})
    check_edge(
        SMOKE_EDGE,
        records_dir,
        tmp_path / "branches",
        tmp_path / "log.jsonl",
        max_gap=0.0,
        ask=ask,
        source_load=Load.CONSTANT,
    )
    cells = {("smoke-tests-pass", Load.CONSTANT, AnswerFormat.REASONING): [busy]}
    assert p4_flags(tmp_path / "branches", cells, ["smoke-tests-pass"], 0.0, 1, Load.SEQUENTIAL) == {
        "smoke-tests-pass": False
    }
    with pytest.raises(ValueError, match=r"positions \[1\]"):
        p4_flags(tmp_path / "branches", cells, ["smoke-tests-pass"], 0.25, 0, Load.SEQUENTIAL)
