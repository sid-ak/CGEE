"""A minimal Attractor-style executor that routes a pipeline's conditions through the runtime gate.

The executor walks a DOT pipeline from its start node (shape Mdiamond) to its exit (shape Msquare).
A task node with one outgoing edge is followed without work, since a dry run runs no tasks. A routing
node is bound to a corpus edge file: the runtime gate decides that edge's condition, through the same
single-call interface a model call would have, and the executor takes the outgoing edge whose
`condition` attribute is the edge's yes route when the decision is yes, and the other one when it is
no. A decision escalated to a person stops the run at the review node. The graph is not changed.

Each routing decision is one logged run, whose decision record is written to the trace folder, so the
trace holds every decision of the run in order. Every record of one invocation shares a pipeline run ID
and gives its step in the pass, so the decisions of one pass can be put back together. The path taken
is printed.

Run from the repository root, with the pinned server up and the tunnel open:

    uv run python -m cgee.executor configs/pipelines/dry_run.dot --policy confidence_gated \
        --bind check_coverage=corpus/edges/corpus-game-logic-coverage.json \
        --bind check_drift=corpus/edges/corpus-drift-detected.json --trace-dir data/raw/dry_run
"""

import argparse
import json
from pathlib import Path

from cgee.harvest import parse_graph
from cgee.predicates import typed_rule
from cgee.replay import load_edge, new_run_id, started_entry
from cgee.run_log import RUN_LOG_PATH, record_run
from cgee.runtime import decide, sequential_ask
from cgee.schemas import DecisionRecord, GateBranch, GateConfig, Load, Policy
from cgee.serving import MANIFEST_PATH, load_server_settings

CONFIG_PATH = Path("configs/gate_config.json")

# A run that visits more nodes than this has a cycle the dry run does not expect.
MAX_STEPS = 50


def node_with_shape(nodes: dict[str, dict], shape: str) -> str:
    """Return the one node with the given shape, refusing a graph with none or several."""
    found = []
    for name, node in nodes.items():
        if node["attributes"].get("shape") == shape:
            found.append(name)
    if len(found) != 1:
        raise ValueError(f"the pipeline needs exactly one {shape} node, and has {len(found)}")
    return found[0]


def outgoing(edges: list[dict], node: str) -> list[dict]:
    """Return the edges that leave the node, in the order the graph gives them."""
    found = []
    for edge in edges:
        if edge["from"] == node:
            found.append(edge)
    return found


def route_target(leaving: list[dict], yes_route: str, decision: bool) -> str:
    """Return where a routing node goes: the edge whose condition is the yes route, or the other one."""
    if len(leaving) != 2:
        raise ValueError("a routing node has two outgoing edges, its yes route and its no route")
    for edge in leaving:
        is_yes = edge["attributes"].get("condition") == yes_route
        if is_yes == decision:
            return edge["to"]
    raise ValueError(f"no outgoing edge has the condition {yes_route!r}")


def run_pipeline(
    graph_text: str, bindings: dict[str, dict], decide_edge
) -> tuple[list[str], list[DecisionRecord]]:
    """Walk the pipeline from start to exit, deciding each routing node, and return the path and decisions.

    `decide_edge` takes a corpus edge and the decision's step in this pass, counted from 0, and returns
    its decision record.
    """
    nodes, edges = parse_graph(graph_text)
    node = node_with_shape(nodes, "Mdiamond")
    exit_node = node_with_shape(nodes, "Msquare")
    path = [node]
    records = []
    while node != exit_node:
        if len(path) > MAX_STEPS:
            raise ValueError(f"the run passed {MAX_STEPS} nodes without reaching the exit")
        leaving = outgoing(edges, node)
        if node in bindings:
            edge = bindings[node]
            record = decide_edge(edge, len(records))
            records.append(record)
            if record.gate_branch == GateBranch.ESCALATED_HUMAN or record.decision is None:
                path.append(node_with_shape(nodes, "hexagon"))
                return path, records
            node = route_target(leaving, edge["yes_route"], record.decision)
        elif len(leaving) == 1:
            node = leaving[0]["to"]
        else:
            raise ValueError(f"node {node} has {len(leaving)} outgoing edges and no bound condition")
        path.append(node)
    return path, records


def main() -> None:
    """Run the pipeline once against the pinned server and write its trace."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pipeline", type=Path, help="DOT pipeline file")
    parser.add_argument("--policy", choices=[p.value for p in Policy], required=True, help="routing policy")
    parser.add_argument("--bind", action="append", default=[], help="NODE=EDGE_FILE for each routing node")
    parser.add_argument("--config", type=Path, default=CONFIG_PATH, help="gate configuration")
    parser.add_argument("--trace-dir", type=Path, required=True, help="folder for the decision records")
    parser.add_argument("--run-log", type=Path, default=RUN_LOG_PATH, help="run log to append to")
    arguments = parser.parse_args()

    bindings = {}
    edge_paths = {}
    for binding in arguments.bind:
        node, edge_file = binding.split("=", 1)
        bindings[node] = load_edge(Path(edge_file))
        edge_paths[bindings[node]["edge_id"]] = Path(edge_file)
    config = GateConfig.model_validate_json(arguments.config.read_text(encoding="utf-8"))
    settings = load_server_settings()
    policy = Policy(arguments.policy)
    ask_call = sequential_ask(settings)
    branch_call = sequential_ask(settings, alternatives=0)
    trace_files = []
    # One pass through the pipeline: every decision it makes carries this ID and its step.
    pipeline_run_id = new_run_id(f"pipeline-{arguments.pipeline.stem}-{policy.value}")

    def decide_edge(edge: dict, step: int) -> DecisionRecord:
        """Decide one routing node's condition on the pinned server, as one logged run of this pass."""
        run_id = new_run_id(f"dry-run-{arguments.pipeline.stem}-{policy.value}-{edge['edge_id']}")
        output_path = arguments.trace_dir / f"{run_id}.jsonl"
        started = started_entry(
            run_id, "cgee.executor", edge, edge_paths[edge["edge_id"]], 1, output_path, MANIFEST_PATH, policy
        )
        decided = []

        def collect(records: list) -> None:
            """Make the one decision."""
            record = decide(
                edge,
                policy,
                config,
                settings,
                Load.SEQUENTIAL,
                ask_call,
                branch_call=branch_call,
                typed_rule=typed_rule,
                run_id=run_id,
                pipeline_run_id=pipeline_run_id,
                pipeline_step=step,
            )
            records.append(record)
            decided.append(record)

        trace_files.append(record_run(arguments.run_log, started, output_path, collect))
        return decided[0]

    path, _records = run_pipeline(arguments.pipeline.read_text(encoding="utf-8"), bindings, decide_edge)
    # Read the trace back and validate every record, as the dry run's completeness check.
    written = []
    for trace_file in trace_files:
        for line in trace_file.read_text(encoding="utf-8").splitlines():
            written.append(DecisionRecord.model_validate_json(line))
    print(" -> ".join(path))
    for record in written:
        print(
            json.dumps(
                {
                    "edge": record.edge_id,
                    "branch": record.gate_branch.value,
                    "decision": record.decision,
                    "calls": record.inference_calls,
                }
            )
        )
    print(f"{len(written)} decisions in {arguments.trace_dir}, every one schema-valid and logged")


if __name__ == "__main__":
    main()
