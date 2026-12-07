"""The runtime gate: one routing decision under P1, P2, P4 or P5, returned as a decision record.

It has the five parts of the proposal's runtime:

- R1, single evaluation: one reasoning answer, keeping the 5 most likely tokens at every answer token.
- R2, gate: P2 looks up the edge's calibration flip rate, P5 reads the first answer's verdict log-odds,
  and P4 branches the first answer at its near-ties.
- R3, resolver: P2 and P5 ask k more answers and take their majority. P4's branches are its resolver.
- R4, escalation: a vote that does not lead by the settlement margin, or a branch that reaches the
  other verdict, goes to the edge's typed rule when there is one, and otherwise to a person.
- R5, trace: the decision record, which keeps every call in order, and an escalation reason that
  names the near-tie and its two tokens when a branch turned the verdict.

The settings come from a gate configuration, never from constants here. The caller supplies how a
request is sent: `ask_call` sends a request body and returns the answer's fields, as
`cgee.pilot.answer_fields` gives them, so the same runtime runs on the pinned server, under the
constant load, or against recorded responses in tests. `branch_call` does the same for P4's branches,
which run where the configuration says.
"""

from datetime import datetime, timezone
from typing import Callable

from cgee.fragility import branch_body, branched_fields, near_ties, tie_order
from cgee.pilot import MAX_TOKENS, PILOT_MANIFEST_PATH, answer_fields, pilot_prompt, run_metadata
from cgee.predictors import verdict_log_odds
from cgee.replay import ask_server, snapshot_hash
from cgee.schemas import (
    AnswerFormat,
    CallRole,
    DecisionRecord,
    GateBranch,
    GateConfig,
    Load,
    ModelCall,
    Policy,
    Votes,
)
from cgee.serving import MANIFEST_PATH, ServerSettings, build_chat_request

# Most likely tokens kept at every token of a first or resampled answer, as in calibration.
ALTERNATIVES = 5

# The policies this runtime decides with. P3 makes no model call and is decided by its typed rule.
RUNTIME_POLICIES = [
    Policy.SINGLE_SHOT,
    Policy.INSTABILITY_GATED,
    Policy.FRAGILITY_GATED,
    Policy.CONFIDENCE_GATED,
]

# A function that sends one request body and returns the answer's fields.
AskCall = Callable[[dict], dict]

# A function that returns an edge's typed-rule decision, or None when it has no meaning-preserving rule.
TypedRule = Callable[[dict], bool | None]


def sequential_ask(settings: ServerSettings, alternatives: int = ALTERNATIVES, ask=ask_server) -> AskCall:
    """Return an ask_call that sends each request to the server alone, with no background requests.

    Branches keep no alternatives, so P4's branch_call passes `alternatives=0`.
    """

    def ask_call(body: dict) -> dict:
        """Send the request and return the answer's fields."""
        response, latency_ms = ask(body, settings.endpoint)
        return answer_fields(response, AnswerFormat.REASONING, latency_ms, 0, None, None, alternatives)

    return ask_call


def answer_body(edge: dict, settings: ServerSettings) -> dict:
    """Return the request for one reasoning answer to the edge's question."""
    prompt = pilot_prompt(edge, AnswerFormat.REASONING)
    return build_chat_request(prompt, settings, ALTERNATIVES, MAX_TOKENS[AnswerFormat.REASONING])


def ask_answers(edge: dict, settings: ServerSettings, ask_call: AskCall, role: CallRole, count: int) -> list:
    """Ask the edge's question `count` times and return the answers as calls with the given role."""
    calls = []
    for _ in range(count):
        fields = ask_call(answer_body(edge, settings))
        calls.append(ModelCall(role=role, **fields))
    return calls


def tally(resamples: list[ModelCall]) -> Votes:
    """Return the vote of the resampled answers: how many said yes, no, and gave no verdict."""
    holds = 0
    fails = 0
    no_verdict = 0
    for call in resamples:
        if call.verdict is True:
            holds += 1
        elif call.verdict is False:
            fails += 1
        else:
            no_verdict += 1
    return Votes(holds=holds, fails=fails, no_verdict=no_verdict)


def settled_decision(votes: Votes, margin: int) -> bool | None:
    """Return the vote's majority when it leads by at least the margin, or None when it does not settle."""
    lead = abs(votes.holds - votes.fails)
    if votes.holds == votes.fails or lead < margin:
        return None
    return votes.holds > votes.fails


def needs_votes(policy: Policy, edge_id: str, first: ModelCall, config: GateConfig) -> bool:
    """Return True when the gate sends the decision to a vote: P2 by the edge, P5 by the first answer.

    P2 needs the edge's calibration flip rate, so an edge the configuration has no rate for is
    refused rather than passed.
    """
    if policy == Policy.INSTABILITY_GATED:
        if edge_id not in config.instability.edge_flip_rates:
            raise ValueError(
                f"gate configuration {config.config_id} has no calibration flip rate for {edge_id}"
            )
        return edge_id in config.instability.gated_edges
    return verdict_log_odds(first) < config.confidence.log_odds_threshold


def branch_calls(
    edge: dict, first: ModelCall, config: GateConfig, settings: ServerSettings, branch_call: AskCall
):
    """Branch the first answer at its near-ties within P4's gap, closest first, up to the branch limit.

    Returns the branch calls and, for each, the near-tie it branched.
    """
    ties = near_ties(first, config.fragility.near_tie_gap)
    ties.sort(key=tie_order)
    if config.fragility.branch_limit > 0:
        ties = ties[: config.fragility.branch_limit]
    calls = []
    for tie in ties:
        body = branch_body(edge, first, tie, settings)
        fields = branched_fields(first, tie, branch_call(body))
        calls.append((ModelCall(role=CallRole.BRANCH, **fields), tie))
    return calls


def escalation(edge: dict, reason: str, typed_rule: TypedRule | None) -> tuple[GateBranch, bool | None, str]:
    """Return how an escalated decision ends: the typed rule's decision when there is one, else a person."""
    if typed_rule is not None:
        rule_decision = typed_rule(edge)
        if rule_decision is not None:
            return GateBranch.ESCALATED_PREDICATE, rule_decision, reason
    return GateBranch.ESCALATED_HUMAN, None, reason


def decide(
    edge: dict,
    policy: Policy,
    config: GateConfig | None,
    settings: ServerSettings,
    load: Load,
    ask_call: AskCall,
    branch_call: AskCall | None = None,
    typed_rule: TypedRule | None = None,
    run_id: str = "runtime",
    replay_index: int = 0,
) -> DecisionRecord:
    """Make one routing decision for the edge under the policy and return its decision record."""
    if policy not in RUNTIME_POLICIES:
        raise ValueError(
            f"the runtime decides {', '.join(p.value for p in RUNTIME_POLICIES)}, not {policy.value}"
        )
    if policy != Policy.SINGLE_SHOT and config is None:
        raise ValueError(f"{policy.value} needs a gate configuration")
    if policy == Policy.FRAGILITY_GATED and config.fragility is None:
        raise ValueError(f"gate configuration {config.config_id} dropped P4: {config.fragility_dropped}")
    if policy == Policy.CONFIDENCE_GATED and config.confidence is None:
        raise ValueError(f"gate configuration {config.config_id} has no P5 cutoff; it needs version 3")
    first = ask_answers(edge, settings, ask_call, CallRole.FIRST, 1)[0]
    calls = [first]
    votes = None
    reason = None
    branch = GateBranch.SINGLE_SHOT
    decision = first.verdict

    if policy in (Policy.INSTABILITY_GATED, Policy.CONFIDENCE_GATED):
        branch = GateBranch.ACCEPTED
        if needs_votes(policy, edge["edge_id"], first, config):
            k = config.instability.resample_count
            margin = config.instability.settlement_margin
            resamples = ask_answers(edge, settings, ask_call, CallRole.RESAMPLE, k)
            calls += resamples
            votes = tally(resamples)
            decision = settled_decision(votes, margin)
            branch = GateBranch.SETTLED
            if decision is None:
                reason = f"the vote of {k} (yes {votes.holds}, no {votes.fails}) did not lead by {margin}"
                branch, decision, reason = escalation(edge, reason, typed_rule)

    if policy == Policy.FRAGILITY_GATED:
        if branch_call is None:
            raise ValueError("a fragility-gated decision needs branch_call, for its branches")
        branch = GateBranch.ACCEPTED
        branched = branch_calls(edge, first, config, settings, branch_call)
        turned = []
        for call, tie in branched:
            calls.append(call)
            if call.verdict is not None and first.verdict is not None and call.verdict != first.verdict:
                turned.append(f"token {tie['position']}, {tie['chosen']!r} or {tie['rival']!r}")
        if branched:
            branch = GateBranch.BRANCHED
        if turned:
            reason = "a branch reached the other verdict at " + "; ".join(turned)
            branch, decision, reason = escalation(edge, reason, typed_rule)

    prompt_tokens = 0
    completion_tokens = 0
    latency_ms = 0.0
    for call in calls:
        prompt_tokens += call.prompt_tokens
        completion_tokens += call.completion_tokens
        latency_ms += call.latency_ms
    manifest_path = PILOT_MANIFEST_PATH
    if load == Load.SEQUENTIAL:
        manifest_path = MANIFEST_PATH
    run = run_metadata(settings, manifest_path)
    if config is not None:
        run = run.model_copy(update={"gate_config_id": config.config_id})
    record = {
        "schema_version": 2,
        "run_id": run_id,
        "policy": policy,
        "edge_id": edge["edge_id"],
        "replay_index": replay_index,
        "recorded_at": datetime.now(timezone.utc),
        "condition": edge["condition"],
        "snapshot_hash": snapshot_hash(edge["snapshot"]),
        "first_decision": first.verdict,
        "first_probability": first.deciding_probability(),
        "gate_branch": branch,
        "votes": votes,
        "escalation_reason": reason,
        "decision": decision,
        "inference_calls": len(calls),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "latency_ms": latency_ms,
        "load": load,
        "answer_format": AnswerFormat.REASONING,
        "calls": calls,
        "run": run,
    }
    return DecisionRecord.model_validate(record)
