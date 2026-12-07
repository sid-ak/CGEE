"""T15's pilot: P1, P2, P4 and P5 on a few edges under the constant load, with metrics and a cost estimate.

Run from the repository root, in three steps:

    uv run python -m cgee.policy_pilot busy EDGE... --replays 10
    uv run python -m cgee.policy_pilot branch
    uv run python -m cgee.policy_pilot report

`busy` runs on the temporary server under the constant load. For each edge and policy it makes the
given number of decisions with the runtime gate, one logged run per edge and policy. P4's branches
run on the pinned server, which cannot run beside the temporary one on this GPU, so `busy` saves
P4's first answers instead, and `branch` finishes those decisions on the pinned server. The branches
are deterministic there, so when they run does not change the decision.

`report` writes each cell's routes, flip rate, calls and tokens per decision and escalations, and
estimates the final runs' server time, to `analysis/policy_pilot/results.md`.

Pilot data is development data: it lives in `data/pilot/policies/` and is never counted in the
final results.
"""

import argparse
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path

from cgee.calibration import route as answer_route
from cgee.pilot import (
    PILOT_MANIFEST_PATH,
    BackgroundLoad,
    answer_fields,
    idle_gaps,
    load_pilot_settings,
    read_records,
    send_streaming_request,
)
from cgee.pilot_analysis import flip_rate, minority_count
from cgee.predicates import typed_rule
from cgee.replay import ask_server, load_edge, new_run_id, started_entry
from cgee.run_log import RUN_LOG_PATH, record_run
from cgee.runtime import ALTERNATIVES, answer_body, decide, sequential_ask
from cgee.schemas import (
    AnswerFormat,
    CallRole,
    DecisionRecord,
    GateBranch,
    GateConfig,
    Load,
    Policy,
    StrictModel,
)
from cgee.serving import MANIFEST_PATH, load_server_settings

DATA_DIR = Path("data/pilot/policies")
PENDING_DIR = DATA_DIR / "p4_first_answers"
RESULTS_PATH = Path("analysis/policy_pilot/results.md")
CONFIG_PATH = Path("configs/gate_config.json")

BUSY_POLICIES = [Policy.SINGLE_SHOT, Policy.INSTABILITY_GATED, Policy.CONFIDENCE_GATED]

# How long a background request may take to finish after the request it overlapped returned.
FINISH_TIMEOUT_SECONDS = 300

# Final runs of protocol v1: 50 replays of 12 corpus edges and the positive control under each policy.
FINAL_DECISIONS_PER_POLICY = 13 * 50


class PendingAnswer(StrictModel):
    """A P4 first answer asked on the busy server, waiting for its branches on the pinned server."""

    edge_file: str
    edge_id: str
    replay_index: int
    recorded_at: datetime
    fields: dict


def traffic_seed(edge_id: str, policy: Policy) -> int:
    """Return a fixed seed for one cell's background traffic, the same on every machine."""
    return zlib.crc32(f"policy-pilot/{edge_id}/{policy.value}".encode("utf-8"))


def wait_until_finished(timings: list, timeout_seconds: float = FINISH_TIMEOUT_SECONDS) -> None:
    """Wait until every background request in the list has finished and reported its token counts."""
    deadline = time.monotonic() + timeout_seconds
    while True:
        unfinished = 0
        for timing in timings:
            if timing.finished_at is None or timing.completion_tokens is None:
                unfinished += 1
        if unfinished == 0:
            return
        if time.monotonic() > deadline:
            raise RuntimeError(
                f"{unfinished} background requests did not finish within {timeout_seconds} seconds"
            )
        time.sleep(0.05)


def busy_ask(traffic: BackgroundLoad, settings, alternatives: int = ALTERNATIVES, ask=ask_server):
    """Return an ask_call that sends each request under the running background traffic.

    A timeline entry needs its background request's finish time and token counts, so after each
    request returns, the call waits for every background request that overlapped it to finish before
    it builds the timeline. The traffic keeps running meanwhile, so the next request meets the same
    load.
    """

    def ask_call(body: dict) -> dict:
        """Send the request under load and return the answer's fields with the load it met."""
        traffic.raise_if_failed()
        sent_at = time.monotonic()
        background = traffic.in_flight_at(sent_at)
        response, latency_ms = ask(body, settings.endpoint)
        overlapping = traffic.overlapping(sent_at, sent_at + latency_ms / 1000)
        wait_until_finished(overlapping)
        timeline = []
        for timing in overlapping:
            timeline.append(timing.span(sent_at))
        return answer_fields(
            response, AnswerFormat.REASONING, latency_ms, background, None, timeline, alternatives
        )

    return ask_call


def run_busy_cell(
    edge_path: Path, policy: Policy, replays: int, config: GateConfig, run_log: Path, send_filler
) -> Path:
    """Make one edge's decisions under one policy on the busy server, as one logged run.

    For P4 the first answers are saved for `branch` instead of decisions.
    """
    edge = load_edge(edge_path)
    settings = load_pilot_settings()
    run_id = new_run_id(f"policy-pilot-{edge['edge_id']}-{policy.value}")
    if policy == Policy.FRAGILITY_GATED:
        output_path = PENDING_DIR / f"{run_id}.jsonl"
    else:
        output_path = DATA_DIR / f"{run_id}.jsonl"
    started = started_entry(
        run_id, "cgee.policy_pilot", edge, edge_path, replays, output_path, PILOT_MANIFEST_PATH, policy
    )

    def collect(records: list) -> None:
        """Make every decision with the background traffic running."""
        traffic = BackgroundLoad(
            settings, send_filler, traffic_seed(edge["edge_id"], policy), idle_gaps(Load.CONSTANT)
        )
        traffic.start()
        try:
            traffic.wait_until_running()
            ask_call = busy_ask(traffic, settings)
            for replay_index in range(replays):
                if policy == Policy.FRAGILITY_GATED:
                    fields = ask_call(answer_body(edge, settings))
                    records.append(
                        PendingAnswer(
                            edge_file=edge_path.as_posix(),
                            edge_id=edge["edge_id"],
                            replay_index=replay_index,
                            recorded_at=datetime.now(timezone.utc),
                            fields=fields,
                        )
                    )
                else:
                    records.append(
                        decide(
                            edge,
                            policy,
                            config,
                            settings,
                            Load.CONSTANT,
                            ask_call,
                            typed_rule=typed_rule,
                            run_id=run_id,
                            replay_index=replay_index,
                        )
                    )
        finally:
            traffic.stop()
        traffic.raise_if_failed()

    return record_run(run_log, started, output_path, collect)


def branch_run_id(pending_path: Path) -> str:
    """Return the run ID of the step that branches a busy run's saved P4 first answers."""
    return f"{pending_path.stem}-branches"


def finish_fragility(pending_path: Path, config: GateConfig, run_log: Path) -> Path:
    """Branch one cell's saved P4 first answers on the pinned server, as one logged run."""
    pending = read_records(pending_path, PendingAnswer)
    edge_path = Path(pending[0].edge_file)
    edge = load_edge(edge_path)
    busy_settings = load_pilot_settings()
    branch_call = sequential_ask(load_server_settings(), alternatives=0)
    # The branch step is a run of its own, so it takes the busy step's run ID with a suffix.
    run_id = branch_run_id(pending_path)
    output_path = DATA_DIR / f"{run_id}.jsonl"
    started = started_entry(
        run_id,
        "cgee.policy_pilot",
        edge,
        edge_path,
        len(pending),
        output_path,
        MANIFEST_PATH,
        Policy.FRAGILITY_GATED,
    )

    def collect(records: list) -> None:
        """Finish each decision from its saved first answer."""
        for answer in pending:

            def saved_first(body: dict, fields: dict = answer.fields) -> dict:
                """Return the saved first answer instead of asking again."""
                return dict(fields)

            records.append(
                decide(
                    edge,
                    Policy.FRAGILITY_GATED,
                    config,
                    busy_settings,
                    Load.CONSTANT,
                    saved_first,
                    branch_call=branch_call,
                    typed_rule=typed_rule,
                    run_id=run_id,
                    replay_index=answer.replay_index,
                )
            )

    return record_run(run_log, started, output_path, collect)


def policy_route(record: DecisionRecord) -> str:
    """Return a decision's route: yes, no, none for an answer with no verdict, or review for a person."""
    if record.gate_branch == GateBranch.ESCALATED_HUMAN:
        return "review"
    return answer_route(record)


def report(data_dir: Path) -> str:
    """Return each cell's routes, flip rate, cost and escalations, and the final runs' estimated time."""
    cells = {}
    for path in sorted(data_dir.glob("*.jsonl")):
        for record in read_records(path, DecisionRecord):
            key = (record.edge_id, record.policy.value)
            if key not in cells:
                cells[key] = []
            cells[key].append(record)
    lines = [
        "# Policy Pilot",
        "",
        "Generated by `uv run python -m cgee.policy_pilot report` from `data/pilot/policies/`. Development "
        "data, never counted in the final results. Do not edit by hand.",
        "",
        "| Edge | Policy | Decisions | yes / no / none / review | Minority | Flip rate | Calls per decision "
        "| Tokens per decision | Seconds per decision |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    seconds_by_policy = {}
    branch_seconds = []
    for (edge_id, policy), records in sorted(cells.items()):
        routes = []
        calls = 0
        tokens = 0
        seconds = 0.0
        for record in records:
            routes.append(policy_route(record))
            calls += record.inference_calls
            tokens += record.completion_tokens
            for call in record.calls:
                if call.role == CallRole.BRANCH:
                    branch_seconds.append(call.latency_ms / 1000)
                else:
                    seconds += call.latency_ms / 1000
        route_counts = []
        for name in ("yes", "no", "none", "review"):
            route_counts.append(str(routes.count(name)))
        counts = " / ".join(route_counts)
        rate = f"{flip_rate(routes):.3f}" if len(routes) > 1 else ""
        count = len(records)
        lines.append(
            f"| {edge_id} | {policy} | {count} | {counts} | {minority_count(routes)} | {rate} "
            f"| {calls / count:.2f} | {tokens / count:.0f} | {seconds / count:.1f} |"
        )
        if policy not in seconds_by_policy:
            seconds_by_policy[policy] = []
        seconds_by_policy[policy].append(seconds / count)
    lines += [
        "",
        "## Final-Run Estimate",
        "",
        f"Each policy's final runs make {FINAL_DECISIONS_PER_POLICY} decisions, one at a time, on the busy "
        "server. "
        "The estimate takes the mean busy-server seconds per decision across the pilot's cells.",
        "",
        "| Policy | Seconds per decision | Busy-server hours |",
        "| --- | --- | --- |",
    ]
    for policy, values in sorted(seconds_by_policy.items()):
        mean = sum(values) / len(values)
        lines.append(f"| {policy} | {mean:.1f} | {mean * FINAL_DECISIONS_PER_POLICY / 3600:.1f} |")
    if branch_seconds:
        mean_branch = sum(branch_seconds) / len(branch_seconds)
        lines += [
            "",
            f"P4's branches ran on the pinned server: {len(branch_seconds)} branches, "
            f"{mean_branch:.1f} seconds each.",
        ]
    return "\n".join(lines) + "\n"


def main() -> None:
    """Parse the command line and run the busy step, the branch step or the report."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["busy", "branch", "report"], help="which step to run")
    parser.add_argument("edges", type=Path, nargs="*", help="busy: edge files")
    parser.add_argument("--replays", type=int, default=10, help="busy: decisions per edge and policy")
    parser.add_argument(
        "--policies",
        default="single_shot,instability_gated,fragility_gated,confidence_gated",
        help="busy: comma-separated policies",
    )
    parser.add_argument("--config", type=Path, default=CONFIG_PATH, help="gate configuration")
    parser.add_argument("--run-log", type=Path, default=RUN_LOG_PATH, help="run log to append to")
    arguments = parser.parse_args()
    config = GateConfig.model_validate_json(arguments.config.read_text(encoding="utf-8"))

    if arguments.command == "busy":
        policies = []
        for name in arguments.policies.split(","):
            policies.append(Policy(name))
        for edge_path in arguments.edges:
            for policy in policies:
                path = run_busy_cell(
                    edge_path, policy, arguments.replays, config, arguments.run_log, send_streaming_request
                )
                print(f"wrote {path}")
        return
    if arguments.command == "branch":
        for pending_path in sorted(PENDING_DIR.glob("*.jsonl")):
            if (DATA_DIR / f"{branch_run_id(pending_path)}.jsonl").exists():
                print(f"skipping {pending_path.name}: already branched")
                continue
            print(f"wrote {finish_fragility(pending_path, config, arguments.run_log)}")
        return
    text = report(DATA_DIR)
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
