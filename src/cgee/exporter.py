"""Export the UI's factories into a bulk file for its Cloudflare KV store.

A factory is a pipeline the UI draws and plays. It is described by a small manifest and by files the
study already uses:

- the pipeline, as a DOT file;
- the edge files its routing points are decided on;
- the decision records of every pass through it, one records file or more per policy;
- for a gated policy, the gate config its records were made with.

What a policy is, its code, description and which gate settings it uses, is written once for every
factory in the policy catalogue, `data/factories/policies.json`, under the policy tag the records
carry.

The exporter reads the pipeline with the same parser and routing rules as the executor, validates
every edge and record, and works out the path each recorded pass took. It writes one KV entry per
file, keyed by the file's path in the repository. Each entry keeps the file's text unchanged, with
its source path and SHA-256, so what the UI shows can be traced back to the repository.

Run from the repository root:

    uv run python -m cgee.exporter --out <bulk file>
"""

import argparse
import hashlib
import json
from pathlib import Path

from cgee.executor import MAX_STEPS, node_with_shape, outgoing, route_target
from cgee.harvest import parse_graph, routing_points_in_graph
from cgee.replay import load_edge
from cgee.schemas import CallRole, DecisionRecord, GateConfig

INDEX_PATH = Path("data/factories/index.json")
POLICIES_PATH = Path("data/factories/policies.json")

# The two policies a factory compares: the gate switched off, and the gate switched on.
POLICY_KEYS = ["off", "on"]

MANIFEST_FIELDS = ["slug", "name", "description", "data_label", "pipeline", "edges", "bindings", "policies"]
POLICY_FIELDS = ["records"]


def require_file(path: Path) -> None:
    """Stop with an error naming the file when a file a factory refers to does not exist."""
    if not path.exists():
        raise FileNotFoundError(f"{path} is referenced by a factory but does not exist")


def file_entry(path: Path) -> dict:
    """Return a file's KV value: its repository path, its SHA-256 and its text, unchanged."""
    require_file(path)
    raw = path.read_bytes()
    return {
        "source": path.as_posix(),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "content": raw.decode("utf-8"),
    }


def read_json(path: Path) -> dict:
    """Read a JSON file, naming the file when it is missing."""
    require_file(path)
    return json.loads(path.read_text(encoding="utf-8"))


def check_manifest(manifest: dict, path: Path) -> None:
    """Refuse a manifest that misses a field the export needs."""
    for field in MANIFEST_FIELDS:
        if field not in manifest:
            raise ValueError(f"{path} has no {field!r} field")
    for key in POLICY_KEYS:
        if key not in manifest["policies"]:
            raise ValueError(f"{path} has no {key!r} policy")
        for field in POLICY_FIELDS:
            if field not in manifest["policies"][key]:
                raise ValueError(f"{path}: the {key!r} policy has no {field!r} field")


def read_pipeline(path: Path) -> dict:
    """Read a DOT pipeline into the graph the UI draws.

    The graph lists every node with its label and shape, every link with its label and condition,
    the start and exit nodes, and each routing point with how its route is chosen. A hexagon is a
    human gate inside the flow and is read like any other node: human review is not part of the
    pipeline but of the policy that escalates to it.
    """
    text = path.read_text(encoding="utf-8")
    nodes, edges = parse_graph(text)
    start = node_with_shape(nodes, "Mdiamond")
    exit_node = node_with_shape(nodes, "Msquare")

    # A node can appear only in links; it is still a node of the graph.
    names = list(nodes)
    for edge in edges:
        for name in (edge["from"], edge["to"]):
            if name not in names:
                names.append(name)

    graph_nodes = []
    for name in names:
        attributes = nodes.get(name, {"attributes": {}})["attributes"]
        graph_nodes.append(
            {
                "id": name,
                "label": attributes.get("label", name),
                "shape": attributes.get("shape", "box"),
                "max_retries": attributes.get("max_retries"),
            }
        )

    graph_links = []
    for edge in edges:
        graph_links.append(
            {
                "id": f"{edge['from']}->{edge['to']}",
                "from": edge["from"],
                "to": edge["to"],
                "label": edge["attributes"].get("label", ""),
                "condition": edge["attributes"].get("condition", ""),
            }
        )

    routing = {}
    for point in routing_points_in_graph(text, path.parent):
        routing[point["node"]] = {"how": point["how"], "routes": len(point["edges"])}

    return {
        "nodes": graph_nodes,
        "links": graph_links,
        "start": start,
        "exit": exit_node,
        "routing": routing,
        "dot_edges": edges,
    }


def visit_limit(graph: dict, node: str) -> int | None:
    """Return how many times a pass may reach a node: one, plus its `max_retries`; None when unset."""
    for graph_node in graph["nodes"]:
        if graph_node["id"] == node and graph_node["max_retries"] is not None:
            return 1 + int(graph_node["max_retries"])
    return None


def review_step(node: str, escalates: bool) -> str | None:
    """Return the ID of a routing point's own human-review step, or None when no policy escalates.

    Each routing point gets its own review step, so the person deciding there leads on to that point's
    yes and no targets.
    """
    if not escalates:
        return None
    return f"review@{node}"


def bind_routes(graph: dict, bindings: dict, edges_by_id: dict, escalates: bool) -> dict:
    """Return each bound routing point's yes and no targets, worked out as the executor does.

    When one of the factory's policies escalates to a person, each also gets its own review step.
    """
    routes = {}
    for node, binding in bindings.items():
        if node not in graph["routing"]:
            raise ValueError(f"{node} is bound but is not a routing point of the pipeline")
        if graph["routing"][node]["routes"] != 2:
            raise ValueError(
                f"{node} has {graph['routing'][node]['routes']} routes; only yes or no can be bound"
            )
        yes_route = binding.get("yes_route")
        for edge_id in binding["edges"]:
            if edge_id not in edges_by_id:
                raise ValueError(f"{node} is bound to {edge_id}, which is not among the factory's edges")
            if yes_route is None:
                yes_route = edges_by_id[edge_id].get("yes_route")
        if yes_route is None:
            raise ValueError(f"{node} has no yes_route, in its binding or its edges")
        leaving = outgoing(graph["dot_edges"], node)
        routes[node] = {
            "yes": route_target(leaving, yes_route, True),
            "no": route_target(leaving, yes_route, False),
            "edge_ids": binding["edges"],
            "review": review_step(node, escalates),
        }
    return routes


def read_records(paths: list[str]) -> list[dict]:
    """Read and validate every decision record of a policy, keeping where each came from."""
    records = []
    for path_text in paths:
        path = Path(path_text)
        require_file(path)
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines, start=1):
            record = DecisionRecord.model_validate_json(line)
            records.append({"record": record, "file": path.as_posix(), "line": number})
    return records


def group_passes(records: list[dict]) -> list[list[dict]]:
    """Group records into passes through the pipeline, each in step order.

    Records that share a pipeline run ID are one pass, ordered by step. A record without one is a
    pass on its own. Passes are ordered by their first record's replay index.
    """
    linked = {}
    passes = []
    for entry in records:
        record = entry["record"]
        if record.pipeline_run_id is None:
            passes.append([entry])
            continue
        if record.pipeline_run_id not in linked:
            linked[record.pipeline_run_id] = []
            passes.append(linked[record.pipeline_run_id])
        linked[record.pipeline_run_id].append(entry)
    for one_pass in passes:
        one_pass.sort(key=step_of)
    passes.sort(key=first_replay_index)
    return passes


def step_of(entry: dict) -> int:
    """Return a record's step within its pass, 0 for a record that is a pass on its own."""
    step = entry["record"].pipeline_step
    if step is None:
        return 0
    return step


def first_replay_index(one_pass: list[dict]) -> int:
    """Return the replay index of a pass's first record, which orders the passes."""
    return one_pass[0]["record"].replay_index


def decision_summary(entry: dict, node: str, round_number: int) -> dict:
    """Return what the UI shows of one decision: its answers, the gate's outcome and its cost."""
    record = entry["record"]
    reasks = []
    answer_text = None
    if record.calls is not None:
        for call in record.calls:
            if call.role == CallRole.RESAMPLE:
                reasks.append(call.verdict)
        answer_text = record.calls[0].answer_text
    votes = None
    if record.votes is not None:
        votes = {"holds": record.votes.holds, "fails": record.votes.fails}
    return {
        "node": node,
        "round": round_number,
        "edge_id": record.edge_id,
        "first_decision": record.first_decision,
        "first_probability": record.first_probability,
        "gate_branch": record.gate_branch.value,
        "votes": votes,
        "decision": record.decision,
        "calls": record.inference_calls,
        "reasks": reasks,
        "answer_text": answer_text,
        "file": entry["file"],
        "line": entry["line"],
        "model": record.run.model,
        "load": record.load.value if record.load is not None else None,
        "answer_format": record.answer_format.value if record.answer_format is not None else None,
    }


def walk_pass(graph: dict, routes: dict, one_pass: list[dict]) -> dict:
    """Follow one recorded pass from start to exit or to human review, and return its path.

    Each routing point the pass reaches takes the next of its records, in step order. A decision
    escalated to a person ends the pass at that routing point's review step.
    """
    node = graph["start"]
    path = [node]
    links = []
    decisions = []
    visits = {}
    used = 0
    while node != graph["exit"]:
        if len(path) > MAX_STEPS:
            raise ValueError(f"a pass passed {MAX_STEPS} nodes without reaching the exit")
        if node in routes:
            if used >= len(one_pass):
                raise ValueError(f"a pass reaches {node} but has no record left for it")
            entry = one_pass[used]
            used += 1
            record = entry["record"]
            if record.edge_id not in routes[node]["edge_ids"]:
                raise ValueError(f"{entry['file']}:{entry['line']}: {record.edge_id} is not bound to {node}")
            visits[node] = visits.get(node, 0) + 1
            limit = visit_limit(graph, node)
            if limit is not None and visits[node] > limit:
                raise ValueError(
                    f"a pass reaches {node} {visits[node]} times; its max_retries allows {limit}"
                )
            decisions.append(decision_summary(entry, node, visits[node]))
            if record.decision is None:
                review = routes[node]["review"]
                if review is None:
                    raise ValueError(
                        f"{entry['file']}:{entry['line']} went to a person, "
                        "but neither policy's catalogue entry names a review step to escalate to"
                    )
                links.append(f"{node}->{review}")
                path.append(review)
                break
            if record.decision:
                next_node = routes[node]["yes"]
            else:
                next_node = routes[node]["no"]
        else:
            leaving = outgoing(graph["dot_edges"], node)
            if len(leaving) != 1:
                raise ValueError(
                    f"node {node} has {len(leaving)} outgoing links and no binding to choose one"
                )
            next_node = leaving[0]["to"]
        links.append(f"{node}->{next_node}")
        path.append(next_node)
        node = next_node
    if used != len(one_pass):
        raise ValueError(f"a pass ended with {len(one_pass) - used} of its records unused")
    return {"path": path, "links": links, "decisions": decisions}


def config_value(config: dict, field: str):
    """Return a gate config's value at a dotted field path, such as confidence.log_odds_threshold."""
    value = config
    for part in field.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def check_policy(records: list[dict], policy: dict, catalogue: dict, where: str) -> str:
    """Return the tag a policy's records share, checking it against the catalogue and the gate config.

    Every record must carry the same policy tag, and the catalogue must describe it. A policy whose
    catalogue entry shows gate settings needs the gate config its records name, with each setting in it.
    """
    tags = []
    for entry in records:
        tag = entry["record"].policy.value
        if tag not in tags:
            tags.append(tag)
    if len(tags) != 1:
        raise ValueError(f"{where}: the records carry {len(tags)} policy tags, {tags}; one is needed")
    tag = tags[0]
    if tag not in catalogue:
        raise ValueError(f"{where}: policy {tag} is not in {POLICIES_PATH}")
    settings = catalogue[tag]["settings"]
    if len(settings) == 0:
        if "gate_config" in policy:
            raise ValueError(f"{where}: policy {tag} shows no gate settings, so it takes no gate_config")
        return tag
    if "gate_config" not in policy:
        raise ValueError(f"{where}: policy {tag} shows gate settings, so it needs a gate_config")
    config_path = Path(policy["gate_config"])
    require_file(config_path)
    config = GateConfig.model_validate_json(config_path.read_text(encoding="utf-8"))
    for entry in records:
        named = entry["record"].run.gate_config_id
        if named != config.config_id:
            raise ValueError(
                f"{entry['file']}:{entry['line']} was made with gate config {named}, "
                f"but {config_path} is {config.config_id}"
            )
    config_data = config.model_dump(mode="json")
    for setting in settings:
        if config_value(config_data, setting["field"]) is None:
            raise ValueError(f"{config_path} has no value at {setting['field']}")
    return tag


def export_factory(manifest_path: Path) -> tuple[dict, list[Path]]:
    """Return a factory's view for the UI, and every file it was built from."""
    manifest = read_json(manifest_path)
    check_manifest(manifest, manifest_path)
    pipeline_path = Path(manifest["pipeline"])
    graph = read_pipeline(pipeline_path)

    edges_by_id = {}
    sources = [manifest_path, pipeline_path]
    for edge_path_text in manifest["edges"]:
        edge_path = Path(edge_path_text)
        edge = load_edge(edge_path)
        edges_by_id[edge["edge_id"]] = edge
        sources.append(edge_path)

    # Each policy's records and tag come first: whether a policy escalates to a person, which its
    # catalogue entry says, decides whether the routing points get review steps.
    catalogue = read_json(POLICIES_PATH)
    sources.append(POLICIES_PATH)
    records_by_key = {}
    tags = {}
    escalates = False
    for key in POLICY_KEYS:
        policy = manifest["policies"][key]
        records_by_key[key] = read_records(policy["records"])
        tags[key] = check_policy(records_by_key[key], policy, catalogue, f"{manifest_path}, {key!r} policy")
        if "escalates_to" in catalogue[tags[key]]:
            escalates = True
    routes = bind_routes(graph, manifest["bindings"], edges_by_id, escalates)

    policies = {}
    pass_counts = []
    for key in POLICY_KEYS:
        policy = manifest["policies"][key]
        records = records_by_key[key]
        tag = tags[key]
        passes = []
        for one_pass in group_passes(records):
            passes.append(walk_pass(graph, routes, one_pass))
        pass_counts.append(len(passes))
        for records_path in policy["records"]:
            sources.append(Path(records_path))
        gate_config = None
        if len(catalogue[tag]["settings"]) > 0:
            gate_config = policy["gate_config"]
            sources.append(Path(gate_config))
        policies[key] = {
            "tag": tag,
            "gate_config": gate_config,
            "records": policy["records"],
            "passes": passes,
        }
    if pass_counts[0] != pass_counts[1]:
        raise ValueError(f"{manifest_path}: the policies have {pass_counts[0]} and {pass_counts[1]} passes")

    edges = {}
    for edge_id, edge in edges_by_id.items():
        # An edge file may name what its snapshot is, such as "Build output"; otherwise its ID stands in.
        edges[edge_id] = {
            "condition": edge["condition"],
            "snapshot": edge["snapshot"],
            "title": edge.get("snapshot_title", edge_id),
        }

    routing = {}
    for node, details in graph["routing"].items():
        routing[node] = {"how": details["how"], "routes": details["routes"]}
        if node in routes:
            routing[node]["yes"] = routes[node]["yes"]
            routing[node]["no"] = routes[node]["no"]
            routing[node]["edge_ids"] = routes[node]["edge_ids"]
            routing[node]["review"] = routes[node]["review"]
            routing[node]["visit_limit"] = visit_limit(graph, node)

    view = {
        "slug": manifest["slug"],
        "name": manifest["name"],
        "description": manifest["description"],
        "data_label": manifest["data_label"],
        "graph": {
            "nodes": graph["nodes"],
            "links": graph["links"],
            "start": graph["start"],
            "exit": graph["exit"],
            "routing": routing,
        },
        "edges": edges,
        "policies": policies,
        "run_count": pass_counts[0],
    }
    return view, sources


def build_bulk(index_path: Path) -> list[dict]:
    """Return the KV bulk entries for every factory the index lists."""
    index = read_json(index_path)
    entries = []
    listed = []
    seen = set()
    for manifest_path_text in index["factories"]:
        manifest_path = Path(manifest_path_text)
        view, sources = export_factory(manifest_path)
        listed.append({"slug": view["slug"], "name": view["name"], "key": manifest_path.as_posix()})
        for source in sources:
            key = source.as_posix()
            if key in seen:
                continue
            seen.add(key)
            value = file_entry(source)
            if source == manifest_path:
                value["view"] = view
            entries.append({"key": key, "value": json.dumps(value)})
    # The index names the catalogue, so it is stored even when no factory is listed.
    if POLICIES_PATH.as_posix() not in seen:
        entries.append({"key": POLICIES_PATH.as_posix(), "value": json.dumps(file_entry(POLICIES_PATH))})
    index_value = file_entry(index_path)
    index_value["factories"] = listed
    index_value["policies"] = POLICIES_PATH.as_posix()
    entries.insert(0, {"key": index_path.as_posix(), "value": json.dumps(index_value)})
    return entries


def main() -> None:
    """Write the KV bulk file for every factory in the index."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--out", type=Path, required=True, help="bulk file to write, for wrangler kv bulk put"
    )
    parser.add_argument("--index", type=Path, default=INDEX_PATH, help="the factory index")
    arguments = parser.parse_args()
    entries = build_bulk(arguments.index)
    arguments.out.parent.mkdir(parents=True, exist_ok=True)
    arguments.out.write_text(json.dumps(entries), encoding="utf-8")
    print(f"{len(entries)} entries written to {arguments.out}")


if __name__ == "__main__":
    main()
