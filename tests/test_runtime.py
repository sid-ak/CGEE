"""Component tests of the runtime gate on recorded model answers: every path of P1, P2, P4 and P5.

The answers and branches in `tests/fixtures/recorded_calls.json` were copied from real records, each
naming its source, so the gates are checked against what the model produced.
"""

import json
from pathlib import Path

import pytest

from cgee.executor import run_pipeline
from cgee.policy_pilot import policy_route, report
from cgee.replay import load_edge
from cgee.runtime import decide
from cgee.schemas import (
    ConfidenceSettings,
    DecisionRecord,
    FragilitySettings,
    GateBranch,
    GateConfig,
    InstabilitySettings,
    Load,
    Policy,
    ServingSetup,
)
from cgee.serving import load_server_settings

FIXTURES = json.loads(Path("tests/fixtures/recorded_calls.json").read_text(encoding="utf-8"))
BUILD_WARNINGS = load_edge(Path("corpus/pilot/moderate-build-warnings.json"))
SMOKE = load_edge(Path("corpus/smoke/tests-pass.json"))
REDO_COVERAGE = load_edge(Path("corpus/controls/control-redo-coverage.json"))


def recorded(*names: str):
    """Return an ask_call that answers with the named recorded answers, in order, one per call."""
    queue = []
    for name in names:
        queue.append(FIXTURES["answers"][name]["fields"])

    def ask_call(body: dict) -> dict:
        """Return the next recorded answer."""
        return dict(queue.pop(0))

    return ask_call


def recorded_branches(body: dict) -> dict:
    """Return the recorded continuation of the branch whose prefix the request continues."""
    prefix = body["messages"][-1]["content"]
    for branch in FIXTURES["branches"]:
        if branch["prefix"] == prefix:
            return dict(branch["continuation"])
    raise AssertionError(f"no recorded branch continues {prefix[-40:]!r}")


def config(gated: list[str], gap: float = 0.0, limit: int = 1, margin: int = 1, k: int = 3) -> GateConfig:
    """Return a version 3 gate configuration with the given gated edges and P4 setting."""
    rates = {"pilot-moderate-build-warnings": 0.0, "control-redo-coverage": 0.0}
    for edge_id in gated:
        rates[edge_id] = 0.29
    return GateConfig(
        schema_version=3,
        config_id="test",
        fitted_on="2026-12-07",
        fitted_for=ServingSetup(
            model="m", model_revision="r", serving_manifest="configs/x.yaml", batch_size=16
        ),
        instability=InstabilitySettings(
            threshold=0.0,
            resample_count=k,
            settlement_margin=margin,
            edge_flip_rates=rates,
            gated_edges=gated,
        ),
        fragility=FragilitySettings(near_tie_gap=gap, branch_limit=limit, branch_load=Load.SEQUENTIAL),
        confidence=ConfidenceSettings(log_odds_threshold=6.0),
    )


def run(edge: dict, policy: Policy, ask_call, gate: GateConfig | None, load=Load.CONSTANT, **options):
    """Decide one transition with the pinned server's settings."""
    return decide(edge, policy, gate, load_server_settings(), load, ask_call, **options)


def test_single_shot_takes_the_first_answer() -> None:
    """P1 makes one call and routes on its verdict."""
    record = run(BUILD_WARNINGS, Policy.SINGLE_SHOT, recorded("build_warnings_no"), None)
    assert (record.gate_branch, record.decision, record.inference_calls) == (GateBranch.SINGLE_SHOT, False, 1)


def test_p2_accepts_an_ungated_edge_after_one_call() -> None:
    """A stable edge costs exactly one call under P2."""
    record = run(REDO_COVERAGE, Policy.INSTABILITY_GATED, recorded("redo_coverage_confident_no"), config([]))
    assert (record.gate_branch, record.decision, record.inference_calls) == (GateBranch.ACCEPTED, False, 1)
    assert record.run.gate_config_id == "test"


def test_p2_settles_a_gated_edge_on_the_vote() -> None:
    """A gated edge gets k more answers; two yes and one no settle on yes, the first answer not voting."""
    ask = recorded(
        "build_warnings_no", "build_warnings_unsure_yes", "build_warnings_unsure_yes", "build_warnings_no"
    )
    record = run(BUILD_WARNINGS, Policy.INSTABILITY_GATED, ask, config(["pilot-moderate-build-warnings"]))
    assert (record.gate_branch, record.decision, record.inference_calls) == (GateBranch.SETTLED, True, 4)
    assert (record.votes.holds, record.votes.fails) == (2, 1)
    assert record.first_decision is False


def test_p2_escalates_a_split_vote_to_a_person_or_the_typed_rule() -> None:
    """With k = 2, one yes and one no do not settle: a person decides, or the typed rule when there is one."""
    names = ("build_warnings_unsure_yes", "build_warnings_unsure_yes", "build_warnings_no")
    gate = config(["pilot-moderate-build-warnings"], k=2)
    to_person = run(BUILD_WARNINGS, Policy.INSTABILITY_GATED, recorded(*names), gate)
    assert (to_person.gate_branch, to_person.decision) == (GateBranch.ESCALATED_HUMAN, None)
    assert "did not lead by 1" in to_person.escalation_reason
    to_rule = run(
        BUILD_WARNINGS, Policy.INSTABILITY_GATED, recorded(*names), gate, typed_rule=lambda edge: False
    )
    assert (to_rule.gate_branch, to_rule.decision) == (GateBranch.ESCALATED_PREDICATE, False)


def test_p2_refuses_an_edge_without_a_calibration_flip_rate() -> None:
    """An edge the configuration does not know is refused, not passed as stable."""
    with pytest.raises(ValueError, match="no calibration flip rate for smoke-tests-pass"):
        run(SMOKE, Policy.INSTABILITY_GATED, recorded("smoke_pinned_first"), config([]), load=Load.SEQUENTIAL)


def test_p5_accepts_a_confident_answer_and_resamples_an_unsure_one() -> None:
    """Verdict log-odds above 6 are accepted after one call; build-warnings' unsure yes goes to a vote."""
    confident = run(
        REDO_COVERAGE, Policy.CONFIDENCE_GATED, recorded("redo_coverage_confident_no"), config([])
    )
    assert (confident.gate_branch, confident.inference_calls) == (GateBranch.ACCEPTED, 1)
    ask = recorded(
        "build_warnings_unsure_yes", "build_warnings_no", "build_warnings_no", "build_warnings_unsure_yes"
    )
    unsure = run(BUILD_WARNINGS, Policy.CONFIDENCE_GATED, ask, config([]))
    assert (unsure.gate_branch, unsure.decision, unsure.inference_calls) == (GateBranch.SETTLED, False, 4)


def test_p4_escalates_when_a_branch_reaches_the_other_verdict() -> None:
    """Build-warnings' first exact tie, token 8, branched from " and" to " but", reaches no: escalate."""
    record = run(
        BUILD_WARNINGS,
        Policy.FRAGILITY_GATED,
        recorded("build_warnings_pinned_first"),
        config([]),
        load=Load.SEQUENTIAL,
        branch_call=recorded_branches,
    )
    assert (record.gate_branch, record.decision, record.inference_calls) == (
        GateBranch.ESCALATED_HUMAN,
        None,
        2,
    )
    assert "token 8, ' and' or ' but'" in record.escalation_reason
    assert record.calls[1].role.value == "branch"


def test_p4_accepts_when_every_branch_keeps_the_verdict() -> None:
    """Smoke-tests-pass has two exact ties, and both branches still say no: one call plus two branches."""
    record = run(
        SMOKE,
        Policy.FRAGILITY_GATED,
        recorded("smoke_pinned_first"),
        config([], limit=0),
        load=Load.SEQUENTIAL,
        branch_call=recorded_branches,
    )
    assert (record.gate_branch, record.decision, record.inference_calls) == (GateBranch.BRANCHED, False, 3)


def test_p4_accepts_an_answer_with_no_near_tie_after_one_call() -> None:
    """An answer with no exact tie has nothing to branch, so it costs one call."""
    record = run(
        REDO_COVERAGE,
        Policy.FRAGILITY_GATED,
        recorded("redo_coverage_confident_no"),
        config([]),
        branch_call=recorded_branches,
    )
    assert (record.gate_branch, record.inference_calls) == (GateBranch.ACCEPTED, 1)


def test_a_gated_policy_refuses_a_configuration_without_its_settings() -> None:
    """P5 needs a version 3 configuration, and P4 one that did not drop it."""
    version_2 = config([]).model_copy(update={"schema_version": 2, "confidence": None})
    with pytest.raises(ValueError, match="needs version 3"):
        run(REDO_COVERAGE, Policy.CONFIDENCE_GATED, recorded("redo_coverage_confident_no"), version_2)
    dropped = config([]).model_copy(update={"fragility": None, "fragility_dropped": "no separation"})
    with pytest.raises(ValueError, match="dropped P4"):
        run(REDO_COVERAGE, Policy.FRAGILITY_GATED, recorded("redo_coverage_confident_no"), dropped)


def test_records_refuse_votes_on_p4_and_branches_on_p2() -> None:
    """A fragility-gated record with votes, or an instability-gated one with a branch call, is invalid."""
    p4 = run(
        SMOKE,
        Policy.FRAGILITY_GATED,
        recorded("smoke_pinned_first"),
        config([], limit=0),
        load=Load.SEQUENTIAL,
        branch_call=recorded_branches,
    )
    with_votes = p4.model_dump(mode="json")
    with_votes["votes"] = {"holds": 0, "fails": 2}
    with pytest.raises(ValueError, match="branches rather than votes"):
        DecisionRecord.model_validate(with_votes)
    as_p2 = p4.model_dump(mode="json")
    as_p2["policy"] = "instability_gated"
    as_p2["gate_branch"] = "accepted"
    with pytest.raises(ValueError, match="only a fragility-gated decision has branch calls"):
        DecisionRecord.model_validate(as_p2)


def test_executor_routes_each_condition_and_stops_at_review_on_escalation() -> None:
    """The dry-run pipeline takes the yes or no edge each decision gives, and stops for a person."""
    graph = Path("configs/pipelines/dry_run.dot").read_text(encoding="utf-8")
    coverage = load_edge(Path("corpus/edges/corpus-game-logic-coverage.json"))
    drift = load_edge(Path("corpus/edges/corpus-drift-detected.json"))
    bindings = {"check_coverage": coverage, "check_drift": drift}
    answers = {
        "corpus-game-logic-coverage": "build_warnings_no",
        "corpus-drift-detected": "build_warnings_unsure_yes",
    }

    def decide_edge(edge: dict, step: int) -> DecisionRecord:
        """Answer each condition with a recorded answer under P1, as one pass through the pipeline."""
        ask = recorded(answers[edge["edge_id"]])
        return run(edge, Policy.SINGLE_SHOT, ask, None, pipeline_run_id="pass-test", pipeline_step=step)

    path, records = run_pipeline(graph, bindings, decide_edge)
    assert path == [
        "start",
        "run_tests",
        "check_coverage",
        "add_tests",
        "compare_docs",
        "check_drift",
        "update_docs",
        "exit",
    ]
    assert [record.decision for record in records] == [False, True]
    assert [(record.pipeline_run_id, record.pipeline_step) for record in records] == [
        ("pass-test", 0),
        ("pass-test", 1),
    ]

    def escalate(edge: dict, step: int) -> DecisionRecord:
        """Send every condition to a person, as a split vote with k = 2 would."""
        names = ("build_warnings_unsure_yes", "build_warnings_unsure_yes", "build_warnings_no")
        gate = config(["pilot-moderate-build-warnings"], k=2)
        return run(BUILD_WARNINGS, Policy.INSTABILITY_GATED, recorded(*names), gate)

    path, records = run_pipeline(graph, bindings, escalate)
    assert path[-1] == "review" and len(records) == 1


def test_pilot_report_counts_routes_reviews_and_cost(tmp_path: Path) -> None:
    """Two P1 decisions, yes and no, flip; a split P2 vote is a review; calls per decision are counted."""
    yes = run(BUILD_WARNINGS, Policy.SINGLE_SHOT, recorded("build_warnings_unsure_yes"), None)
    no = run(BUILD_WARNINGS, Policy.SINGLE_SHOT, recorded("build_warnings_no"), None, replay_index=1)
    names = ("build_warnings_unsure_yes", "build_warnings_unsure_yes", "build_warnings_no")
    review = run(
        BUILD_WARNINGS,
        Policy.INSTABILITY_GATED,
        recorded(*names),
        config(["pilot-moderate-build-warnings"], k=2),
    )
    assert policy_route(review) == "review"
    lines = [yes.model_dump_json(), no.model_dump_json(), review.model_dump_json()]
    (tmp_path / "cell.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    text = report(tmp_path)
    assert "| pilot-moderate-build-warnings | single_shot | 2 | 1 / 1 / 0 / 0 | 1 | 1.000 | 1.00 |" in text
    assert "| pilot-moderate-build-warnings | instability_gated | 1 | 0 / 0 / 0 / 1 | 0 |  | 3.00 |" in text


def test_pipeline_fields_are_optional_and_go_together() -> None:
    """A record made on its own has no pipeline fields; a record with only one of the two is refused."""
    record = run(BUILD_WARNINGS, Policy.SINGLE_SHOT, recorded("build_warnings_no"), None)
    assert (record.pipeline_run_id, record.pipeline_step) == (None, None)
    only_id = record.model_dump(mode="json")
    only_id["pipeline_run_id"] = "pass-test"
    with pytest.raises(ValueError, match="given together or not at all"):
        DecisionRecord.model_validate(only_id)
    without_fields = record.model_dump(mode="json")
    del without_fields["pipeline_run_id"]
    del without_fields["pipeline_step"]
    assert DecisionRecord.model_validate(without_fields).pipeline_step is None
