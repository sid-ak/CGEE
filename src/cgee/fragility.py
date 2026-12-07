"""Prototype the fragility gate: branch first answers at their near-ties, then flag the fragile ones.

A near-tie is a position before an answer's verdict where the token the answer took leads the most
likely other token by a small gap in log-probability. A branch continues the answer from that other
token. The gate flags a decision fragile when any branch reaches the opposite verdict.

Run from the repository root, with the server running and the tunnel open:

    uv run python -m cgee.fragility branch EDGE... --records-dir DIR --output-dir DIR
    uv run python -m cgee.fragility report --records-dir DIR --branches-dir DIR --results FILE

`branch` takes, for each edge, the first answer of its replay 0 in the reasoning format from the
records folder, and branches it at every near-tie up to `--max-gap`, closest first. Branching every
near-tie once lets `report` work out offline which edges a gate with any smaller gap and any branch
limit would flag, so that the gate's settings are chosen from one set of calls. `--load constant`
runs the branches under the constant load, as the busy server meets them. Every check is one run,
logged in the run log.
"""

import argparse
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path

from cgee.pilot import (
    MAX_TOKENS,
    PILOT_MANIFEST_PATH,
    BackgroundLoad,
    answer_fields,
    ask_server,
    find_verdict,
    idle_gaps,
    load_pilot_settings,
    pilot_prompt,
    read_records,
    run_metadata,
    send_streaming_request,
)
from cgee.replay import load_edge, new_run_id, snapshot_hash, started_entry
from cgee.run_log import RUN_LOG_PATH, record_run
from cgee.schemas import AnswerCall, AnswerFormat, BranchRecord, DecisionRecord, Load
from cgee.serving import MANIFEST_PATH, ServerSettings, build_chat_request, load_server_settings

# The widest gap branched by default: four steps of 0.125, twice the widest gap at which a locked-in
# answer chose its token in the reproduction pilot.
MAX_GAP = 0.5

# Most likely tokens asked for at each token of a branch: one, since only the branch's verdict is read.
BRANCH_TOP_LOGPROBS = 1

# Two log-probabilities this close are treated as equal, so a gap of exactly 0.125 counts at 0.125.
TOLERANCE = 1e-9


def near_ties(call: AnswerCall, max_gap: float) -> list[dict]:
    """Return every near-tie before the answer's verdict, in token order.

    At each position the rival is the most likely token other than the one the answer took. A
    position counts when the answer's token leads the rival by at most `max_gap`. An answer with no
    verdict, or with no kept alternatives, has no near-ties the gate can use.
    """
    if call.verdict_position is None or call.token_alternatives is None:
        return []
    ties = []
    for position in range(call.verdict_position):
        chosen = call.answer_tokens[position]
        chosen_logprob = None
        rival = None
        for alternative in call.token_alternatives[position]:
            if alternative.token == chosen and chosen_logprob is None:
                chosen_logprob = alternative.logprob
            elif alternative.token != chosen and rival is None:
                rival = alternative
        if chosen_logprob is None or rival is None:
            continue
        gap = chosen_logprob - rival.logprob
        if gap <= max_gap + TOLERANCE:
            ties.append({"position": position, "chosen": chosen, "rival": rival.token, "gap": gap})
    return ties


def tie_order(tie: dict) -> tuple[float, int]:
    """Return the order the gate branches near-ties in: the closest first, then the earliest."""
    return (tie["gap"], tie["position"])


def branch_body(edge: dict, call: AnswerCall, tie: dict, settings: ServerSettings) -> dict:
    """Return the request that continues the answer from the rival token at one near-tie.

    The answer so far, up to the near-tie and then the rival token, is sent as the assistant's
    unfinished message, and the server continues it rather than starting a new one.
    """
    prefix = "".join(call.answer_tokens[: tie["position"]]) + tie["rival"]
    remaining = MAX_TOKENS[AnswerFormat.REASONING] - tie["position"] - 1
    body = build_chat_request(
        pilot_prompt(edge, AnswerFormat.REASONING), settings, BRANCH_TOP_LOGPROBS, max(remaining, 1)
    )
    body["messages"].append({"role": "assistant", "content": prefix})
    body["continue_final_message"] = True
    body["add_generation_prompt"] = False
    return body


def branched_fields(first: AnswerCall, tie: dict, fields: dict) -> dict:
    """Return a branch's answer fields for the whole branched answer, with its verdict read from it.

    The whole answer is the first answer's tokens up to the near-tie, the rival token, and the
    continuation the server generated.
    """
    tokens = first.answer_tokens[: tie["position"]] + [tie["rival"]] + fields["answer_tokens"]
    verdict, verdict_position = find_verdict(tokens, AnswerFormat.REASONING)
    whole = dict(fields)
    whole["answer_tokens"] = tokens
    whole["answer_text"] = "".join(tokens)
    whole["verdict"] = verdict
    whole["verdict_position"] = verdict_position
    # The branch's own probabilities are not kept: it asks for one alternative per token, too few to
    # sum a verdict's spellings, and only its verdict decides the flag. A record with a verdict must
    # still carry both probabilities, so they are set to the verdict itself: 1 for the verdict given,
    # 0 for the other.
    whole["yes_probability"] = None
    whole["no_probability"] = None
    if verdict is not None:
        whole["yes_probability"] = 1.0 if verdict else 0.0
        whole["no_probability"] = 0.0 if verdict else 1.0
    return whole


def build_branch_record(
    edge: dict,
    source: DecisionRecord,
    tie: dict,
    response: dict,
    latency_ms: float,
    run_id: str,
    settings: ServerSettings,
    load: Load,
    background_requests: int,
    background_timeline: list | None,
    recorded_at: datetime,
) -> BranchRecord:
    """Return the validated record of one branch, its verdict read from the whole branched answer."""
    first = source.calls[0]
    fields = answer_fields(
        response, AnswerFormat.REASONING, latency_ms, background_requests, None, background_timeline
    )
    continuation_tokens = len(fields["answer_tokens"])
    fields = branched_fields(first, tie, fields)
    manifest_path = PILOT_MANIFEST_PATH
    if load == Load.SEQUENTIAL:
        manifest_path = MANIFEST_PATH
    record = {
        "run_id": run_id,
        "edge_id": edge["edge_id"],
        "recorded_at": recorded_at,
        "snapshot_hash": snapshot_hash(edge["snapshot"]),
        "source_run_id": source.run_id,
        "source_replay_index": source.replay_index,
        "source_load": source.load,
        "first_verdict": first.verdict,
        "position": tie["position"],
        "chosen_token": tie["chosen"],
        "rival_token": tie["rival"],
        "gap": tie["gap"],
        "continuation_tokens": continuation_tokens,
        "load": load,
        "run": run_metadata(settings, manifest_path),
    }
    record.update(fields)
    return BranchRecord.model_validate(record)


def first_answer(records_dir: Path, edge_id: str, load: Load) -> DecisionRecord:
    """Return the edge's reasoning decision record with replay index 0 under a load, from study records."""
    for path in sorted(records_dir.glob("*.jsonl")):
        for record in read_records(path, DecisionRecord):
            if (
                record.edge_id == edge_id
                and record.load == load
                and record.answer_format == AnswerFormat.REASONING
                and record.replay_index == 0
            ):
                return record
    raise ValueError(f"{records_dir} has no {load.value} reasoning replay 0 of {edge_id}")


def branch_seed(edge_id: str) -> int:
    """Return a fixed seed for an edge's background traffic, the same on every machine."""
    return zlib.crc32(f"fragility/{edge_id}".encode("utf-8"))


def check_edge(
    edge_path: Path,
    records_dir: Path,
    output_dir: Path,
    run_log: Path,
    max_gap: float = MAX_GAP,
    load: Load = Load.SEQUENTIAL,
    ask=ask_server,
    send_filler=send_streaming_request,
    source_load: Load = Load.SEQUENTIAL,
) -> Path | None:
    """Branch one edge's first answer at every near-tie up to `max_gap`, as one logged run.

    The first answer is the edge's replay 0 asked under `source_load`; the branches run under `load`.
    An answer with no near-tie has nothing to branch: no run is logged and None is returned.

    Under the constant load, the branches are sent once all background workers are running, and each
    record's timeline is built after the traffic stops, as the pilot's runner does.
    """
    edge = load_edge(edge_path)
    source = first_answer(records_dir, edge["edge_id"], source_load)
    ties = near_ties(source.calls[0], max_gap)
    ties.sort(key=tie_order)
    if not ties:
        return None
    if load == Load.SEQUENTIAL:
        settings = load_server_settings()
        manifest = MANIFEST_PATH
    else:
        settings = load_pilot_settings()
        manifest = PILOT_MANIFEST_PATH
    run_id = new_run_id(f"fragility-{edge['edge_id']}-from-{source_load.value}-{load.value}")
    output_path = output_dir / f"{run_id}.jsonl"
    started = started_entry(run_id, "cgee.fragility", edge, edge_path, len(ties), output_path, manifest)

    def collect(records: list) -> None:
        """Send every branch, appending each record once its timeline, if any, is complete."""
        if load == Load.SEQUENTIAL:
            for tie in ties:
                response, latency_ms = ask(
                    branch_body(edge, source.calls[0], tie, settings), settings.endpoint
                )
                records.append(
                    build_branch_record(
                        edge,
                        source,
                        tie,
                        response,
                        latency_ms,
                        run_id,
                        settings,
                        load,
                        0,
                        None,
                        datetime.now(timezone.utc),
                    )
                )
            return
        traffic = BackgroundLoad(settings, send_filler, branch_seed(edge["edge_id"]), idle_gaps(load))
        answered = []
        traffic.start()
        try:
            traffic.wait_until_running()
            for tie in ties:
                traffic.raise_if_failed()
                sent_at = time.monotonic()
                background = traffic.in_flight_at(sent_at)
                response, latency_ms = ask(
                    branch_body(edge, source.calls[0], tie, settings), settings.endpoint
                )
                answered.append((tie, response, latency_ms, background, sent_at, datetime.now(timezone.utc)))
        finally:
            traffic.stop()
        traffic.raise_if_failed()
        for tie, response, latency_ms, background, sent_at, recorded_at in answered:
            timeline = []
            for timing in traffic.overlapping(sent_at, sent_at + latency_ms / 1000):
                timeline.append(timing.span(sent_at))
            records.append(
                build_branch_record(
                    edge,
                    source,
                    tie,
                    response,
                    latency_ms,
                    run_id,
                    settings,
                    load,
                    background,
                    timeline,
                    recorded_at,
                )
            )

    return record_run(run_log, started, output_path, collect)


def is_flagged(first_verdict: bool | None, branches: list[BranchRecord], gap: float, limit: int) -> bool:
    """Return True when a gate with this gap and branch limit would flag the decision fragile.

    The gate branches the near-ties within `gap`, closest first, up to `limit` of them (0 for all),
    and flags the decision when any of those branches reaches the opposite verdict.
    """
    eligible = []
    for branch in branches:
        if branch.gap <= gap + TOLERANCE:
            eligible.append({"gap": branch.gap, "position": branch.position, "branch": branch})
    eligible.sort(key=tie_order)
    if limit > 0:
        eligible = eligible[:limit]
    for item in eligible:
        verdict = item["branch"].verdict
        if verdict is not None and first_verdict is not None and verdict != first_verdict:
            return True
    return False


# The settings the report tries: gaps in steps of 0.125, and branch limits, 0 meaning every near-tie.
REPORT_GAPS = [0.0, 0.125, 0.25, 0.375, 0.5]
REPORT_LIMITS = [1, 2, 4, 8, 0]


def read_branches(branches_dir: Path, source_load: Load) -> dict[tuple[str, Load], list[BranchRecord]]:
    """Return the branch records in a folder made from first answers asked under one load.

    They are keyed by their edge and the load they were branched under.
    """
    branches = {}
    for path in sorted(branches_dir.glob("*.jsonl")):
        for record in read_records(path, BranchRecord):
            if record.source_load != source_load:
                continue
            key = (record.edge_id, record.load)
            if key not in branches:
                branches[key] = []
            branches[key].append(record)
    return branches


def limit_name(limit: int) -> str:
    """Return a branch limit as the report writes it: a number, or "all"."""
    if limit == 0:
        return "all"
    return str(limit)


def fitted_settings(
    flags: dict[str, dict[tuple[float, int], bool]], fragile: list[str]
) -> tuple[float, int] | None:
    """Return the smallest gap, then the smallest branch limit, that flags exactly the fragile edges.

    The edges in `fragile` are those known to flip; every other edge is known not to. A limit of 0,
    every near-tie, counts as larger than any number. None means no setting separates them. An edge
    in `fragile` with no flags is refused, because leaving it out would let a setting that never flags
    it count as separating.
    """
    for edge_id in fragile:
        if edge_id not in flags:
            raise ValueError(f"no flags for {edge_id}, an edge known to flip")
    for gap in REPORT_GAPS:
        for limit in REPORT_LIMITS:
            separates = True
            for edge_id, edge_flags in flags.items():
                if edge_flags[(gap, limit)] != (edge_id in fragile):
                    separates = False
            if separates:
                return gap, limit
    return None


def report(
    records_dir: Path,
    branches_dir: Path,
    fragile: list[str],
    expected_forks: dict[str, list[int]],
    source_load: Load = Load.SEQUENTIAL,
) -> str:
    """Return the fragility results: near-ties, flags by setting, the fitted setting, lock-ins and cost."""
    branches = read_branches(branches_dir, source_load)
    lines = [
        "# Fragility Gate on the Pilot Edges",
        "",
        "Generated by `uv run python -m cgee.fragility report`. Do not edit by hand.",
        "",
        f"Edges known to flip: {', '.join(fragile) or 'none'}. Every other edge is known not to.",
    ]
    loads = []
    for _edge_id, load in branches:
        if load not in loads:
            loads.append(load)
    if fragile and not loads:
        raise ValueError(
            f"{branches_dir} holds no branches of first answers asked under the {source_load.value} load"
        )
    for load in loads:
        flags = {}
        lines += ["", f"## Branches under the {load.value} load", ""]
        header = "| Edge | First verdict | Near-ties branched | Branches to the opposite verdict |"
        lines += [header, "| --- | --- | --- | --- |"]
        # Every edge branched under this load, and every edge known to flip: one whose first answer had
        # nothing to branch has no records and is never flagged. Reading its first answer refuses an
        # edge identifier the records do not hold.
        edge_ids = set(fragile)
        for edge_id, branch_load in branches:
            if branch_load == load:
                edge_ids.add(edge_id)
        for edge_id in sorted(edge_ids):
            records = branches.get((edge_id, load), [])
            first_verdict = first_answer(records_dir, edge_id, source_load).calls[0].verdict
            opposite = 0
            for record in records:
                if record.verdict is not None and record.verdict != first_verdict:
                    opposite += 1
            lines.append(f"| {edge_id} | {first_verdict} | {len(records)} | {opposite} |")
            edge_flags = {}
            for gap in REPORT_GAPS:
                for limit in REPORT_LIMITS:
                    edge_flags[(gap, limit)] = is_flagged(first_verdict, records, gap, limit)
            flags[edge_id] = edge_flags
        lines += ["", "Flagged fragile, by gap and branch limit:", ""]
        limit_header = "| Edge | Gap |"
        rule = "| --- | --- |"
        for limit in REPORT_LIMITS:
            limit_header += f" {limit_name(limit)} |"
            rule += " --- |"
        lines += [limit_header, rule]
        for edge_id in sorted(flags):
            for gap in REPORT_GAPS:
                row = f"| {edge_id} | {gap} |"
                for limit in REPORT_LIMITS:
                    mark = "yes" if flags[edge_id][(gap, limit)] else ""
                    row += f" {mark} |"
                lines.append(row)
        fitted = fitted_settings(flags, fragile)
        lines.append("")
        if fitted is None:
            lines.append("No gap and branch limit flag exactly the edges known to flip.")
        else:
            lines.append(
                f"Fitted setting: gap {fitted[0]}, branch limit {limit_name(fitted[1])}, the smallest gap "
                "and then the smallest limit that flag exactly the edges known to flip."
            )
        for edge_id, positions in expected_forks.items():
            records = branches.get((edge_id, load), [])
            first_verdict = first_answer(records_dir, edge_id, source_load).calls[0].verdict
            lines += [
                "",
                f"Lock-in points of {edge_id}:",
                "",
                "| Position | Near-tie | Gap | Branch verdict |",
            ]
            lines.append("| --- | --- | --- | --- |")
            for position in positions:
                found = None
                for record in records:
                    if record.position == position:
                        found = record
                if found is None:
                    lines.append(f"| {position} | no | | |")
                else:
                    reached = (
                        "opposite" if found.verdict is not None and found.verdict != first_verdict else "same"
                    )
                    if found.verdict is None:
                        reached = "none"
                    lines.append(f"| {position} | yes | {found.gap:.3f} | {reached} |")
        total_branches = 0
        total_tokens = 0
        for (_edge_id, branch_load), records in branches.items():
            if branch_load != load:
                continue
            for record in records:
                total_branches += 1
                total_tokens += record.continuation_tokens
        if total_branches:
            lines += [
                "",
                f"Cost: {total_branches} branches, {total_tokens} generated tokens, "
                f"{total_tokens / total_branches:.0f} per branch.",
            ]
    return "\n".join(lines) + "\n"


def parse_forks(text: str) -> tuple[str, list[int]]:
    """Read "EDGE:8,22,30" as an edge identifier and its expected lock-in positions."""
    edge_id, positions = text.split(":")
    numbers = []
    for position in positions.split(","):
        numbers.append(int(position))
    return edge_id, numbers


def main() -> None:
    """Branch the given edges' first answers, or report the flags from branches already recorded."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["branch", "report"], help="branch first answers, or report")
    parser.add_argument("edges", type=Path, nargs="*", help="branch: edge files")
    parser.add_argument(
        "--records-dir", type=Path, required=True, help="study records holding the first answers"
    )
    parser.add_argument("--branches-dir", type=Path, help="report: folder of branch records")
    parser.add_argument("--output-dir", type=Path, help="branch: folder for the branch records")
    parser.add_argument(
        "--max-gap", type=float, default=MAX_GAP, help="branch: widest gap branched (default 0.5)"
    )
    parser.add_argument(
        "--load", default="sequential", choices=["sequential", "constant"], help="branch: load"
    )
    parser.add_argument(
        "--source-load",
        default="sequential",
        choices=["sequential", "constant"],
        help="the load the first answers were asked under",
    )
    parser.add_argument("--fragile", action="append", default=[], help="report: an edge known to flip")
    parser.add_argument(
        "--forks", type=parse_forks, action="append", default=[], help="report: EDGE:8,22,..."
    )
    parser.add_argument("--results", type=Path, help="report: results file to write")
    parser.add_argument("--run-log", type=Path, default=RUN_LOG_PATH, help="run log to append to")
    arguments = parser.parse_args()

    if arguments.command == "branch":
        for edge_path in arguments.edges:
            path = check_edge(
                edge_path,
                arguments.records_dir,
                arguments.output_dir,
                arguments.run_log,
                arguments.max_gap,
                Load(arguments.load),
                source_load=Load(arguments.source_load),
            )
            if path is None:
                print(f"{edge_path}: no near-tie within {arguments.max_gap}, so nothing to branch")
            else:
                print(f"wrote {path}")
        return
    forks = {}
    for edge_id, positions in arguments.forks:
        forks[edge_id] = positions
    source_load = Load(arguments.source_load)
    text = report(arguments.records_dir, arguments.branches_dir, arguments.fragile, forks, source_load)
    arguments.results.parent.mkdir(parents=True, exist_ok=True)
    arguments.results.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
