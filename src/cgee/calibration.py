"""Analyse the calibration records: each edge's flips on the busy server, the noise floor and the pinned arm.

Run from the repository root:

    uv run python -m cgee.calibration

It reads every study record in `data/raw/calibration/` and the edges' roles from
`corpus/manifest.json`, and writes `analysis/calibration/results.md`, following the metrics of
evaluation protocol v1:

- Each edge's answers on the busy server, its minority share with a 95% Clopper-Pearson interval,
  and its flip rate over the routes yes, no and no verdict.
- The noise floor: the mean flip rate of the negative controls. Each corpus edge's flip rate is
  reported beside its difference from it.
- The positive control's minority share against the pilot's two constant-load runs.
- On the pinned arm, whether each edge's reasoning answers are identical, and whether its reasoning
  and verdict-first answers agree.

The stages of one cell are merged by replay index; two records with the same index are refused.
"""

import argparse
import json
from pathlib import Path

from cgee.corpus import MANIFEST_PATH as CORPUS_MANIFEST_PATH
from cgee.pilot import read_records
from cgee.pilot_analysis import clopper_pearson, environment_section, flip_rate, minority_count
from cgee.replay import load_edge
from cgee.run_log import RUN_LOG_PATH
from cgee.schemas import AnswerFormat, DecisionRecord, Load
from cgee.study import CALIBRATION_DATA_DIR

RESULTS_PATH = Path("analysis/calibration/results.md")

# The pilot's two constant-load runs of the positive control: minority answers out of replays.
PILOT_POSITIVE_CONTROL_RUNS = [(51, 200), (43, 200)]


def route(record: DecisionRecord) -> str:
    """Return the route a record took: yes, no, or none when its answer gave no verdict."""
    if record.decision is None:
        return "none"
    if record.decision:
        return "yes"
    return "no"


def read_cells(records_dir: Path) -> dict[tuple[str, Load, AnswerFormat], list[DecisionRecord]]:
    """Return every cell's records, its stages merged in replay order; a repeated replay index is an error."""
    cells = {}
    for path in sorted(records_dir.glob("*.jsonl")):
        for record in read_records(path, DecisionRecord):
            key = (record.edge_id, record.load, record.answer_format)
            if key not in cells:
                cells[key] = []
            cells[key].append(record)
    for key, records in cells.items():
        records.sort(key=replay_index)
        seen = set()
        for record in records:
            if record.replay_index in seen:
                raise ValueError(f"cell {key} has replay {record.replay_index} twice")
            seen.add(record.replay_index)
    return cells


def replay_index(record: DecisionRecord) -> int:
    """Return a record's replay index, for sorting."""
    return record.replay_index


def edge_roles(manifest_path: Path) -> dict[str, dict]:
    """Return each frozen edge's role and, for a negative control, the answer it was written for."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    roles = {}
    for row in manifest["edges"]:
        edge = load_edge(Path(row["file"]))
        roles[row["edge_id"]] = {"role": row["role"], "author_answer": edge.get("author_answer")}
    return roles


def busy_summary(records: list[DecisionRecord]) -> dict:
    """Return one busy-arm cell's counts, minority share with its interval, and flip rate."""
    routes = []
    counts = {"yes": 0, "no": 0, "none": 0}
    for record in records:
        routes.append(route(record))
        counts[route(record)] += 1
    minority = minority_count(routes)
    low, high = clopper_pearson(minority, len(routes))
    majority = "yes"
    for name in ("no", "none"):
        if counts[name] > counts[majority]:
            majority = name
    return {
        "replays": len(routes),
        "counts": counts,
        "majority": majority,
        "minority": minority,
        "interval": (low, high),
        "flip_rate": flip_rate(routes),
    }


def intervals_overlap(first: tuple[float, float], second: tuple[float, float]) -> bool:
    """Return True when two intervals share at least one point."""
    return first[0] <= second[1] and second[0] <= first[1]


def percent(value: float) -> str:
    """Return a share as a percentage with one decimal."""
    return f"{100 * value:.1f}%"


def results(records_dir: Path, manifest_path: Path, run_log: Path) -> str:
    """Return the calibration results as Markdown."""
    cells = read_cells(records_dir)
    roles = edge_roles(manifest_path)
    busy = {}
    for (edge_id, load, answer_format), records in cells.items():
        if load == Load.CONSTANT and answer_format == AnswerFormat.REASONING:
            busy[edge_id] = busy_summary(records)

    controls = []
    for edge_id, summary in busy.items():
        if roles[edge_id]["role"] == "negative control":
            controls.append(summary["flip_rate"])
    noise_floor = None
    if controls:
        noise_floor = sum(controls) / len(controls)

    lines = [
        "# Calibration Results",
        "",
        f"Generated by `uv run python -m cgee.calibration` from `{records_dir.as_posix()}/`. "
        "Do not edit by hand.",
        "",
        "## Busy Server, Constant Load",
        "",
        "| Edge | Role | Replays | yes / no / none | Minority share (95% interval) | Flip rate "
        "| Delta from noise floor |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for edge_id in sorted(busy, key=role_order(roles)):
        summary = busy[edge_id]
        counts = summary["counts"]
        low, high = summary["interval"]
        share = summary["minority"] / summary["replays"]
        delta = ""
        if noise_floor is not None and roles[edge_id]["role"] != "negative control":
            delta = percent(summary["flip_rate"] - noise_floor)
        lines.append(
            f"| {edge_id} | {roles[edge_id]['role']} | {summary['replays']} "
            f"| {counts['yes']} / {counts['no']} / {counts['none']} "
            f"| {percent(share)} ({percent(low)} to {percent(high)}) "
            f"| {percent(summary['flip_rate'])} | {delta} |"
        )

    lines += ["", "## Noise Floor", ""]
    if noise_floor is None:
        lines.append("No negative control has busy-arm records yet.")
    else:
        lines.append(
            f"The mean flip rate of the {len(controls)} negative controls is {percent(noise_floor)}. "
            "Each negative control's majority answer against the answer its snapshot was written for:"
        )
        lines += ["", "| Negative control | Written for | Majority | Matches |", "| --- | --- | --- | --- |"]
        for edge_id in sorted(busy):
            if roles[edge_id]["role"] != "negative control":
                continue
            written = roles[edge_id]["author_answer"]
            majority = busy[edge_id]["majority"]
            lines.append(f"| {edge_id} | {written} | {majority} | {'yes' if written == majority else 'no'} |")

    lines += ["", "## Positive Control", ""]
    for edge_id, summary in busy.items():
        if roles[edge_id]["role"] != "positive control":
            continue
        overlaps = True
        pilot_text = []
        for minority, replays in PILOT_POSITIVE_CONTROL_RUNS:
            pilot_interval = clopper_pearson(minority, replays)
            pilot_text.append(f"{minority} in {replays}")
            if not intervals_overlap(summary["interval"], pilot_interval):
                overlaps = False
        verdict = "overlaps" if overlaps else "does not overlap"
        lines.append(
            f"{edge_id}: {summary['minority']} minority answers in {summary['replays']}. Its 95% interval "
            f"{verdict} the intervals of the pilot's constant-load runs ({' and '.join(pilot_text)})."
        )

    lines += [
        "",
        "## Pinned Server",
        "",
        "| Edge | Role | Reasoning answers | Distinct | Reasoning verdict | Verdict-first verdict "
        "| Formats agree |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for edge_id in sorted(roles, key=role_order(roles)):
        reasoning = cells.get((edge_id, Load.SEQUENTIAL, AnswerFormat.REASONING), [])
        verdict_first = cells.get((edge_id, Load.SEQUENTIAL, AnswerFormat.VERDICT_FIRST), [])
        if not reasoning:
            continue
        texts = set()
        for record in reasoning:
            texts.add(record.calls[0].answer_text)
        first_route = route(reasoning[0])
        other = ""
        agree = ""
        if verdict_first:
            other = route(verdict_first[0])
            agree = "yes" if other == first_route else "no"
        lines.append(
            f"| {edge_id} | {roles[edge_id]['role']} | {len(reasoning)} | {len(texts)} | {first_route} "
            f"| {other} | {agree} |"
        )

    all_records = []
    for records in cells.values():
        all_records.extend(records)
    if all_records:
        lines += [""] + environment_section(all_records, run_log)
    return "\n".join(lines) + "\n"


def role_order(roles: dict[str, dict]):
    """Return a sort key that lists corpus edges, then negative controls, then the positive control."""
    order = {"corpus": 0, "negative control": 1, "positive control": 2}

    def key(edge_id: str) -> tuple[int, str]:
        """Return the edge's role rank, then its identifier."""
        return (order[roles[edge_id]["role"]], edge_id)

    return key


def main() -> None:
    """Write the calibration results file and print it."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--records-dir", type=Path, default=CALIBRATION_DATA_DIR, help="calibration records")
    parser.add_argument("--run-log", type=Path, default=RUN_LOG_PATH, help="run log the runs were logged in")
    parser.add_argument("--results", type=Path, default=RESULTS_PATH, help="results file to write")
    arguments = parser.parse_args()
    text = results(arguments.records_dir, CORPUS_MANIFEST_PATH, arguments.run_log)
    arguments.results.parent.mkdir(parents=True, exist_ok=True)
    arguments.results.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
