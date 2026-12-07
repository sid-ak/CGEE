"""Harvest the routing points of the corpus sources, check their classification and write the inventory.

Run from the repository root:

    uv run python -m cgee.harvest

It reads every pipeline graph under `corpus/sources/`, finds each routing point and the node whose
output chooses its route, and writes them all to `corpus/routing_points.json`. It then checks that
`corpus/classification.json` classifies every model-decided routing point exactly once, with its
decisive text quoted word for word, draws the corpus from the judgment conditions, and writes
`corpus/inventory.md`. The rules it applies are in `corpus/selection-criteria.md`.
"""

import argparse
import json
import random
import re
from pathlib import Path
from urllib.parse import quote

SOURCES_DIR = Path("corpus/sources")
SOURCES_LIST_NAME = "sources.json"
PRODUCT_PAGE_NAME = "product-page.json"
PRODUCT_PAGE_REPOSITORY = "strongdm/product-page"
ROUTING_POINTS_PATH = Path("corpus/routing_points.json")
CLASSIFICATION_PATH = Path("corpus/classification.json")
INVENTORY_PATH = Path("corpus/inventory.md")

# The most conditions the corpus holds, and the seed of the draw when there are more candidates.
CORPUS_LIMIT = 12
CORPUS_SEED = 0

# How a routing point's route is chosen.
PERSON = "person"
TOOL = "tool"
STATE = "state"
MODEL = "model"
HOW_ROUTED = [PERSON, TOOL, STATE, MODEL]

# The classes of a model-decided condition.
JUDGMENT = "judgment"
PREDICATE_LIKE = "predicate-like"
OUT_OF_SCOPE = "out of scope"
UNSTATED = "unstated"
CLASSES = [JUDGMENT, PREDICATE_LIKE, OUT_OF_SCOPE, UNSTATED]

# The tokens of the DOT language, tried in this order at each position: comments, quoted strings,
# the edge arrow, punctuation, then identifiers and numbers. Anything else, such as HTML labels, is skipped.
TOKEN_PATTERN = re.compile(
    r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|->|[\[\]{};,=]|-?[\w.]+',
    re.DOTALL,
)
# Words that start a statement which is not a node or an edge.
GRAPH_KEYWORDS = {"strict", "digraph", "graph", "subgraph"}
DEFAULT_KEYWORDS = {"graph", "node", "edge"}
# A key read from the run context inside an edge condition, such as `context.drift_found`.
CONTEXT_KEY_PATTERN = re.compile(r"context\.([\w.]+)")


def tokenize(text: str) -> list[tuple[str, int]]:
    """Return the DOT tokens of a text with the line each starts on, leaving out comments."""
    tokens = []
    line = 1
    position = 0
    for match in TOKEN_PATTERN.finditer(text):
        line += text.count("\n", position, match.start())
        position = match.start()
        token = match.group(0)
        if token.startswith("/*") or token.startswith("//"):
            continue
        tokens.append((token, line))
    return tokens


def unquote(token: str) -> str:
    """Return a token's value: a quoted string loses its quotes and escapes, anything else is unchanged."""
    if not token.startswith('"'):
        return token
    value = token[1:-1]
    # A backslash at the end of a line continues the string on the next line.
    value = value.replace("\\\n", "")
    value = value.replace('\\"', '"')
    value = value.replace("\\n", "\n")
    return value


def read_attributes(tokens: list[tuple[str, int]], index: int) -> tuple[dict[str, str], int]:
    """Read one attribute list that starts at `index` with "[", returning it and the index after its "]"."""
    attributes = {}
    index += 1
    while index < len(tokens) and tokens[index][0] != "]":
        token = tokens[index][0]
        if token in (",", ";"):
            index += 1
            continue
        has_value = index + 2 < len(tokens) and tokens[index + 1][0] == "="
        if has_value:
            attributes[unquote(token)] = unquote(tokens[index + 2][0])
            index += 3
        else:
            index += 1
    return attributes, index + 1


def parse_graph(text: str) -> tuple[dict[str, dict], list[dict]]:
    """Return the nodes and edges of one DOT graph.

    Each node maps to its attributes and the line it was first given attributes on. Each edge has its
    source, target, attributes and line. A chain `a -> b -> c [attributes]` gives one edge per arrow,
    each with the chain's attributes. Default attribute statements (`node [...]`) are skipped.
    """
    tokens = tokenize(text)
    nodes = {}
    edges = []
    index = 0
    while index < len(tokens):
        token, line = tokens[index]
        if token in ("{", "}", ";", ","):
            index += 1
            continue
        next_token = ""
        if index + 1 < len(tokens):
            next_token = tokens[index + 1][0]
        if token in DEFAULT_KEYWORDS and next_token == "[":
            _attributes, index = read_attributes(tokens, index + 1)
            continue
        if token in GRAPH_KEYWORDS:
            index += 1
            # Skip the graph's name, if it has one.
            if next_token not in ("{", "["):
                index += 1
            continue
        if next_token == "=":
            # A graph attribute such as rankdir=LR.
            index += 3
            continue
        chain = [unquote(token)]
        index += 1
        while index + 1 < len(tokens) and tokens[index][0] == "->":
            chain.append(unquote(tokens[index + 1][0]))
            index += 2
        attributes = {}
        while index < len(tokens) and tokens[index][0] == "[":
            more, index = read_attributes(tokens, index)
            attributes.update(more)
        if len(chain) == 1:
            name = chain[0]
            if name not in nodes:
                nodes[name] = {"attributes": {}, "line": line}
            nodes[name]["attributes"].update(attributes)
            continue
        for position in range(len(chain) - 1):
            edges.append(
                {"from": chain[position], "to": chain[position + 1], "attributes": attributes, "line": line}
            )
    return nodes, edges


def graphs_in_file(path: Path) -> list[tuple[str, int]]:
    """Return the DOT graphs in a file, each with the number of lines before it in the file.

    A `.dot` or `.gv` file is one graph. In a Markdown file each fenced block that contains a
    `digraph` is one graph.
    """
    text = path.read_text(encoding="utf-8")
    if path.suffix != ".md":
        return [(text, 0)]
    graphs = []
    lines = text.split("\n")
    block_start = None
    for number, line in enumerate(lines):
        if not line.startswith("```"):
            continue
        if block_start is None:
            block_start = number
            continue
        block = "\n".join(lines[block_start + 1 : number])
        if "digraph" in block:
            graphs.append((block, block_start + 1))
        block_start = None
    return graphs


def node_prompt(attributes: dict[str, str], graph_dir: Path) -> str:
    """Return a node's prompt, reading it from a file when it is given as `@path`.

    A node with no prompt uses its label as its prompt, as the Attractor specification states.
    """
    prompt = attributes.get("prompt", "") or attributes.get("llm_prompt", "")
    if prompt.startswith("@"):
        prompt_path = graph_dir / prompt[1:]
        if not prompt_path.exists():
            raise FileNotFoundError(f"prompt file {prompt_path} is missing from the sources")
        return prompt_path.read_text(encoding="utf-8")
    if prompt:
        return prompt
    return attributes.get("label", "")


def deciding_node(name: str, nodes: dict[str, dict], edges: list[dict]) -> str:
    """Return the node whose output chooses a routing point's route.

    It is the node itself, except for a diamond with no prompt and one predecessor, which routes on
    that predecessor's outcome.
    """
    attributes = nodes.get(name, {"attributes": {}})["attributes"]
    is_bare_diamond = attributes.get("shape") == "diamond" and not attributes.get("prompt")
    if not is_bare_diamond:
        return name
    predecessors = set()
    for edge in edges:
        if edge["to"] == name:
            predecessors.add(edge["from"])
    if len(predecessors) == 1:
        return predecessors.pop()
    return name


def how_routed(
    node: dict[str, str], decider_name: str, decider: dict[str, str], prompt: str, conditions: list[str]
) -> str:
    """Return who chooses a routing point's route: a person, a tool, earlier state or a model."""
    node_type = node.get("type", "")
    if node.get("shape") == "hexagon" or "human" in node_type:
        return PERSON
    decider_type = decider.get("type", "") or decider.get("handler", "")
    if decider_type == "conditional":
        return STATE
    is_other_handler = decider_type not in ("", "codergen") and "human" not in decider_type
    if decider.get("shape") == "parallelogram" or "tool_command" in decider or is_other_handler:
        return TOOL
    for condition in conditions:
        if not condition:
            continue
        if "outcome" in condition or "preferred_label" in condition:
            return MODEL
        if "tool." in condition:
            return TOOL
        for key in CONTEXT_KEY_PATTERN.findall(condition):
            set_by_decider = key.startswith(decider_name + ".") or key in prompt
            if not set_by_decider:
                return STATE
    return MODEL


def routing_points_in_graph(text: str, graph_dir: Path) -> list[dict]:
    """Return the routing points of one graph, with lines counted from the start of the graph."""
    nodes, edges = parse_graph(text)
    outgoing = {}
    for edge in edges:
        if edge["from"] not in outgoing:
            outgoing[edge["from"]] = []
        outgoing[edge["from"]].append(edge)
    points = []
    for name, node_edges in outgoing.items():
        if len(node_edges) < 2:
            continue
        guarded = False
        for edge in node_edges:
            if "condition" in edge["attributes"] or "label" in edge["attributes"]:
                guarded = True
        if not guarded:
            continue
        decider_name = deciding_node(name, nodes, edges)
        node = nodes.get(name, {"attributes": {}, "line": node_edges[0]["line"]})
        decider_node = nodes.get(decider_name, {"attributes": {}, "line": node["line"]})
        decider = decider_node["attributes"]
        prompt = node_prompt(decider, graph_dir)
        point_edges = []
        conditions = []
        for edge in node_edges:
            condition = edge["attributes"].get("condition", "")
            conditions.append(condition)
            point_edges.append(
                {"to": edge["to"], "label": edge["attributes"].get("label", ""), "condition": condition}
            )
        points.append(
            {
                "node": name,
                "line": node["line"],
                "decider": decider_name,
                "decider_line": decider_node["line"],
                "how": how_routed(node["attributes"], decider_name, decider, prompt, conditions),
                "edges": point_edges,
                "prompt": prompt,
            }
        )
    return points


def product_page_points(path: Path) -> list[dict]:
    """Return the example edges quoted from the Attractor product page as model-decided routing points."""
    page = json.loads(path.read_text(encoding="utf-8"))
    points = []
    for number, quoted in enumerate(page["routing_points"], start=1):
        labels = []
        for edge in quoted["edges"]:
            labels.append(edge["label"])
        points.append(
            {
                "id": f"{PRODUCT_PAGE_REPOSITORY}:{number}:{quoted['node']}",
                "repository": PRODUCT_PAGE_REPOSITORY,
                "commit": "",
                "path": "",
                "line": number,
                "url": page["url"],
                "node": quoted["node"],
                "decider": quoted["node"],
                "decider_line": number,
                "how": MODEL,
                "edges": quoted["edges"],
                "prompt": "\n".join(labels),
            }
        )
    return points


def harvest(sources_dir: Path) -> list[dict]:
    """Return every routing point in the sources, sorted by identifier."""
    sources = json.loads((sources_dir / SOURCES_LIST_NAME).read_text(encoding="utf-8"))
    points = []
    for source in sources:
        repository = source["repository"]
        repository_dir = sources_dir / repository
        for path in sorted(repository_dir.rglob("*")):
            if path.suffix not in (".dot", ".gv", ".md"):
                continue
            relative = path.relative_to(repository_dir).as_posix()
            for text, lines_before in graphs_in_file(path):
                for point in routing_points_in_graph(text, path.parent):
                    line = point["line"] + lines_before
                    decider_line = point["decider_line"] + lines_before
                    point["id"] = f"{repository}/{relative}:{line}:{point['node']}"
                    point["repository"] = repository
                    point["commit"] = source["commit"]
                    point["path"] = relative
                    point["line"] = line
                    point["decider_line"] = decider_line
                    # The link goes to the deciding node, whose prompt holds the decisive text.
                    point["url"] = (
                        f"https://github.com/{repository}/blob/{source['commit']}/{quote(relative)}#L{decider_line}"
                    )
                    points.append(point)
    product_page = sources_dir / PRODUCT_PAGE_NAME
    if product_page.exists():
        points.extend(product_page_points(product_page))
    points.sort(key=point_id)
    return points


def point_id(point: dict) -> str:
    """Return a routing point's identifier, for sorting."""
    return point["id"]


def normalize_space(text: str) -> str:
    """Return a text with every run of white space made one space, for comparing quotations."""
    return " ".join(text.split())


def points_by_id(points: list[dict]) -> dict[str, dict]:
    """Return the routing points keyed by their identifiers."""
    by_id = {}
    for point in points:
        by_id[point["id"]] = point
    return by_id


def check_classification(points: list[dict], entries: list[dict]) -> list[str]:
    """Return every problem with the classification, or an empty list when it is complete and consistent.

    Every model-decided routing point must be in exactly one entry, every entry's points must be
    model-decided points, its class must be known, and its decisive text, when given, must appear
    word for word in the prompt of each of its points. Judgments and out-of-scope judgments must give
    their decisive text, and judgments the route their yes answer takes, as an edge condition or label.
    """
    problems = []
    by_id = points_by_id(points)
    seen = {}
    for number, entry in enumerate(entries, start=1):
        if entry["class"] not in CLASSES:
            problems.append(f"entry {number}: unknown class {entry['class']!r}")
        text = entry.get("decisive_text", "")
        if entry["class"] in (JUDGMENT, OUT_OF_SCOPE) and not text:
            problems.append(f"entry {number}: a {entry['class']} entry needs its decisive text")
        if entry["class"] == JUDGMENT and not yes_route_exists(entry, by_id):
            problems.append(
                f"entry {number}: its yes route {entry.get('yes', '')!r} is not an edge of its first point"
            )
        for identifier in entry["points"]:
            if identifier not in by_id:
                problems.append(f"entry {number}: no routing point {identifier}")
                continue
            if by_id[identifier]["how"] != MODEL:
                problems.append(f"entry {number}: {identifier} is not decided by a model")
            if identifier in seen:
                problems.append(f"entry {number}: {identifier} is already in entry {seen[identifier]}")
            seen[identifier] = number
            if text and normalize_space(text) not in normalize_space(by_id[identifier]["prompt"]):
                problems.append(f"entry {number}: the decisive text is not in the prompt of {identifier}")
    for point in points:
        if point["how"] == MODEL and point["id"] not in seen:
            problems.append(f"{point['id']} is decided by a model but not classified")
    return problems


def yes_route_exists(entry: dict, by_id: dict[str, dict]) -> bool:
    """Return True when a judgment's yes route is an edge condition or label of its first routing point."""
    first = by_id.get(entry["points"][0])
    if first is None:
        return False
    for edge in first["edges"]:
        if entry.get("yes") and entry["yes"] in (edge["condition"], edge["label"]):
            return True
    return False


def candidate_source(entry: dict) -> str:
    """Return the source of a condition: the owner and repository its first point's identifier starts with."""
    location = entry["points"][0].split(":")[0]
    parts = location.split("/")
    return parts[0] + "/" + parts[1]


def candidate_key(entry: dict) -> str:
    """Return a condition's identifier: its first routing point's identifier."""
    return entry["points"][0]


def alphabetical(names: list[str]) -> list[str]:
    """Return names in alphabetical order, ignoring case, as the selection criteria state.

    A plain sort orders by code point, which puts every capitalized name before every lowercase one.
    `key=str.lower` compares the lowercase form of each name instead.
    """
    return sorted(names, key=str.lower)


def select_corpus(candidates: list[dict], limit: int = CORPUS_LIMIT, seed: int = CORPUS_SEED) -> list[dict]:
    """Return the corpus conditions drawn from the candidates, as the selection criteria state.

    With `limit` candidates or fewer, all are taken. Otherwise one is drawn from each source, sources
    in alphabetical order, and the remaining places are drawn from all remaining candidates, with
    one seeded generator throughout.
    """
    ordered = sorted(candidates, key=candidate_key)
    if len(ordered) <= limit:
        return ordered
    by_source = {}
    for entry in ordered:
        source = candidate_source(entry)
        if source not in by_source:
            by_source[source] = []
        by_source[source].append(entry)
    if len(by_source) > limit:
        raise ValueError(f"{len(by_source)} sources have candidates, more than the {limit} places")
    generator = random.Random(seed)
    chosen = []
    for source in alphabetical(list(by_source)):
        chosen.append(generator.choice(by_source[source]))
    remaining = []
    for entry in ordered:
        if entry not in chosen:
            remaining.append(entry)
    chosen.extend(generator.sample(remaining, limit - len(chosen)))
    return sorted(chosen, key=candidate_key)


def drawn_corpus(entries: list[dict]) -> list[dict]:
    """Return the judgment conditions drawn for the corpus."""
    candidates = []
    for entry in entries:
        if entry["class"] == JUDGMENT:
            candidates.append(entry)
    return select_corpus(candidates)


def table_text(text: str) -> str:
    """Return a text fit for one Markdown table cell: one line, with its pipes escaped."""
    return normalize_space(text).replace("|", "\\|")


def point_link(point: dict) -> str:
    """Return a Markdown link to a routing point in its pinned source."""
    if point["path"]:
        return f"[`{point['path']}`, `{point['decider']}`]({point['url']})"
    return f"[product page]({point['url']})"


def share(part: int, whole: int) -> str:
    """Return a part of a whole as a percentage with no decimals, or a dash when the whole is 0."""
    if whole == 0:
        return "–"
    return f"{round(100 * part / whole)}%"


def condition_rows(entries: list[dict], by_id: dict[str, dict], selected: list[dict]) -> list[str]:
    """Return one table row per condition: its source, first routing point, decisive text and size."""
    rows = []
    for entry in sorted(entries, key=candidate_key):
        first = by_id[entry["points"][0]]
        in_corpus = "yes" if entry in selected else ""
        decisive_text = table_text(entry.get("decisive_text", ""))
        yes_route = table_text(entry.get("yes", ""))
        rows.append(
            f"| {candidate_source(entry)} | {point_link(first)} | {decisive_text} "
            f"| {yes_route} | {len(entry['points'])} | {in_corpus} |"
        )
    return rows


def inventory_markdown(
    points: list[dict], entries: list[dict], sources: list[dict], selected: list[dict]
) -> str:
    """Return the corpus inventory: counts, sources, every model-decided condition and the corpus."""
    by_id = points_by_id(points)
    how_counts = {}
    for how in HOW_ROUTED:
        how_counts[how] = 0
    for point in points:
        how_counts[point["how"]] += 1
    by_class = {}
    for name in CLASSES:
        by_class[name] = []
    for entry in entries:
        by_class[entry["class"]].append(entry)
    point_counts = {}
    for name in CLASSES:
        total = 0
        for entry in by_class[name]:
            total += len(entry["points"])
        point_counts[name] = total
    model_conditions = len(entries)
    predicate_conditions = len(by_class[PREDICATE_LIKE])
    not_by_person = len(points) - how_counts[PERSON]
    typed = how_counts[TOOL] + how_counts[STATE] + point_counts[PREDICATE_LIKE]
    lines = [
        "# Corpus Inventory",
        "",
        "Generated by `uv run python -m cgee.harvest` from [`sources/`](sources/README.md) and "
        "[`classification.json`](classification.json), by the rules in "
        "[Selection Criteria](selection-criteria.md). Every routing point, with its prompt and edges, is in "
        "[`routing_points.json`](routing_points.json). Do not edit by hand.",
        "",
        "## Summary",
        "",
        "| How the route is chosen | Routing points |",
        "| --- | --- |",
    ]
    for how in HOW_ROUTED:
        lines.append(f"| {how} | {how_counts[how]} |")
    lines.append(f"| all | {len(points)} |")
    lines += [
        "",
        "| Class of model-decided condition | Conditions | Routing points |",
        "| --- | --- | --- |",
    ]
    for name in CLASSES:
        lines.append(f"| {name} | {len(by_class[name])} | {point_counts[name]} |")
    lines += [
        "",
        f"- Of the {model_conditions} model-decided conditions, {predicate_conditions} are predicate-like "
        f"({share(predicate_conditions, model_conditions)}) and {len(by_class[JUDGMENT])} are judgments "
        f"({share(len(by_class[JUDGMENT]), model_conditions)}).",
        f"- Of the {not_by_person} routing points not chosen by a person, {typed} are chosen by a tool, "
        f"by earlier state or by a predicate-like condition ({share(typed, not_by_person)}).",
        f"- {len(selected)} judgment conditions form the corpus.",
        "",
        "## Sources",
        "",
        "| Repository | Commit | License | Routing points |",
        "| --- | --- | --- | --- |",
    ]
    for source in sources:
        count = count_for_repository(points, source["repository"])
        commit = source["commit"][:12]
        lines.append(
            f"| [{source['repository']}](https://github.com/{source['repository']}) "
            f"| [`{commit}`](https://github.com/{source['repository']}/tree/{source['commit']}) "
            f"| {source['license']} | {count} |"
        )
    page_count = count_for_repository(points, PRODUCT_PAGE_REPOSITORY)
    if page_count:
        lines.append(f"| Attractor product page | – | quoted | {page_count} |")
    header = [
        "| Source | Deciding node | Decisive text | Yes route | Routing points | In corpus |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    lines += ["", "## Judgment Conditions", ""] + header + condition_rows(by_class[JUDGMENT], by_id, selected)
    lines += (
        ["", "## Out-of-Scope Judgments", ""]
        + header
        + condition_rows(by_class[OUT_OF_SCOPE], by_id, selected)
    )
    lines += (
        ["", "## Predicate-Like Conditions", ""]
        + header
        + condition_rows(by_class[PREDICATE_LIKE], by_id, selected)
    )
    lines += ["", "## Unstated Conditions", ""] + header + condition_rows(by_class[UNSTATED], by_id, selected)
    lines += ["", "## Corpus", ""]
    for number, entry in enumerate(selected, start=1):
        first = by_id[entry["points"][0]]
        lines.append(
            f"{number}. {candidate_source(entry)}, {point_link(first)}: {table_text(entry['decisive_text'])} "
            f"Yes route: `{table_text(entry['yes'])}`."
        )
    return "\n".join(lines) + "\n"


def count_for_repository(points: list[dict], repository: str) -> int:
    """Return how many routing points come from one repository."""
    count = 0
    for point in points:
        if point["repository"] == repository:
            count += 1
    return count


def main() -> None:
    """Harvest the routing points, check the classification, draw the corpus and write the inventory."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sources", type=Path, default=SOURCES_DIR, help="folder of source copies")
    parser.add_argument(
        "--classification", type=Path, default=CLASSIFICATION_PATH, help="classification file"
    )
    parser.add_argument(
        "--points", type=Path, default=ROUTING_POINTS_PATH, help="routing points file to write"
    )
    parser.add_argument("--inventory", type=Path, default=INVENTORY_PATH, help="inventory file to write")
    arguments = parser.parse_args()

    points = harvest(arguments.sources)
    arguments.points.write_text(json.dumps(points, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    entries = json.loads(arguments.classification.read_text(encoding="utf-8"))
    problems = check_classification(points, entries)
    if problems:
        raise SystemExit("The classification does not match the routing points:\n" + "\n".join(problems))
    selected = drawn_corpus(entries)
    sources = json.loads((arguments.sources / SOURCES_LIST_NAME).read_text(encoding="utf-8"))
    text = inventory_markdown(points, entries, sources, selected)
    arguments.inventory.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
