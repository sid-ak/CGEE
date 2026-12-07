"""Tests for the corpus harvest: DOT parsing, routing points, the classification check and the corpus draw."""

import json
from pathlib import Path

import pytest

from cgee.harvest import (
    JUDGMENT,
    MODEL,
    PERSON,
    PREDICATE_LIKE,
    STATE,
    TOOL,
    alphabetical,
    candidate_source,
    check_classification,
    deciding_node,
    graphs_in_file,
    harvest,
    how_routed,
    inventory_markdown,
    parse_graph,
    routing_points_in_graph,
    select_corpus,
)

REVIEW_GRAPH = """digraph review {
    // A comment that mentions -> an arrow.
    start [shape=Mdiamond]
    review [prompt="Review the change. If it is \\"good\\", return success.\\
 Otherwise fail."]
    gate [shape=diamond, label="Good?"]
    start -> review -> gate
    gate -> exit [condition="outcome=success"]
    gate -> review [condition="outcome!=success", label="Fix"]
}
"""


def test_parse_graph_reads_chains_escapes_and_skips_comments() -> None:
    """A chain gives one edge per arrow, quoted escapes are undone, and a comment adds nothing."""
    nodes, edges = parse_graph(REVIEW_GRAPH)
    assert (
        nodes["review"]["attributes"]["prompt"]
        == 'Review the change. If it is "good", return success. Otherwise fail.'
    )
    assert nodes["review"]["line"] == 4
    pairs = []
    for edge in edges:
        pairs.append((edge["from"], edge["to"]))
    assert pairs == [("start", "review"), ("review", "gate"), ("gate", "exit"), ("gate", "review")]
    assert edges[3]["attributes"] == {"condition": "outcome!=success", "label": "Fix"}


def test_bare_diamond_routes_on_its_one_predecessor() -> None:
    """A diamond with no prompt is decided by the node before it."""
    nodes, edges = parse_graph(REVIEW_GRAPH)
    assert deciding_node("gate", nodes, edges) == "review"
    assert deciding_node("review", nodes, edges) == "review"


def test_routing_point_takes_the_deciding_nodes_prompt(tmp_path: Path) -> None:
    """The gate is one model-decided routing point whose prompt is the review node's."""
    points = routing_points_in_graph(REVIEW_GRAPH, tmp_path)
    assert len(points) == 1
    point = points[0]
    assert point["node"] == "gate"
    assert point["decider"] == "review"
    assert point["decider_line"] == 4
    assert point["how"] == MODEL
    assert point["prompt"].startswith("Review the change.")


def test_prompt_files_are_read_and_a_missing_one_is_an_error(tmp_path: Path) -> None:
    """A prompt given as @path is read from the graph's folder; a missing file stops the harvest."""
    graph = (
        'digraph g { check [prompt="@prompts/check.md"]\n'
        ' check -> a [condition="outcome=success"]\n'
        " check -> b }"
    )
    with pytest.raises(FileNotFoundError):
        routing_points_in_graph(graph, tmp_path)
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / "check.md").write_text("Return SUCCESS only if it builds.", encoding="utf-8")
    points = routing_points_in_graph(graph, tmp_path)
    assert points[0]["prompt"] == "Return SUCCESS only if it builds."


@pytest.mark.parametrize(
    ("node", "decider", "prompt", "conditions", "expected"),
    [
        ({"shape": "hexagon"}, {}, "", ["", ""], PERSON),
        ({"type": "wait.human"}, {}, "", ["", ""], PERSON),
        ({}, {"shape": "parallelogram"}, "", ["outcome=success"], TOOL),
        ({}, {"handler": "conditional"}, "", ["", ""], STATE),
        ({}, {}, "Set context.drift_found to true if drift is found.", ["context.drift_found=true"], MODEL),
        ({}, {}, "Write the report.", ["context.internal.loop_restart_count=0"], STATE),
        ({}, {}, "", ['tool.output contains "id"'], TOOL),
        ({}, {}, "Review it.", ["preferred_label=PASS", "preferred_label=FAIL"], MODEL),
    ],
)
def test_how_routed_names_who_chooses_the_route(
    node: dict, decider: dict, prompt: str, conditions: list[str], expected: str
) -> None:
    """Human gates, tools, engine state and model outputs are told apart by shape, handler and condition."""
    assert how_routed(node, "check", decider, prompt, conditions) == expected


def test_markdown_graphs_keep_their_place_in_the_file(tmp_path: Path) -> None:
    """Only fenced blocks with a digraph are graphs, each with the lines before it."""
    path = tmp_path / "spec.md"
    path.write_text("# Spec\n\n```\nnot a graph\n```\n\n```\ndigraph g { a -> b }\n```\n", encoding="utf-8")
    graphs = graphs_in_file(path)
    assert graphs == [("digraph g { a -> b }", 7)]


def write_sources(root: Path) -> None:
    """Write a sources folder with one repository holding the review graph."""
    repository = root / "owner" / "repo"
    repository.mkdir(parents=True)
    (repository / "review.dot").write_text(REVIEW_GRAPH, encoding="utf-8")
    sources = [{"repository": "owner/repo", "commit": "abc123", "license": "MIT"}]
    (root / "sources.json").write_text(json.dumps(sources), encoding="utf-8")


def test_harvest_names_each_point_by_source_file_line_and_node(tmp_path: Path) -> None:
    """The identifier carries the routing node's line; the link goes to the deciding node's line."""
    write_sources(tmp_path)
    points = harvest(tmp_path)
    assert len(points) == 1
    assert points[0]["id"] == "owner/repo/review.dot:6:gate"
    assert points[0]["url"] == "https://github.com/owner/repo/blob/abc123/review.dot#L4"


def judgment_entry(text: str, yes: str = "outcome=success") -> dict:
    """Return a judgment entry for the harvested review point."""
    return {"class": JUDGMENT, "points": ["owner/repo/review.dot:6:gate"], "decisive_text": text, "yes": yes}


def test_classification_check_accepts_a_verbatim_quote(tmp_path: Path) -> None:
    """A quote that differs from the prompt only in white space is word for word."""
    write_sources(tmp_path)
    points = harvest(tmp_path)
    assert check_classification(points, [judgment_entry('If it is "good",   return success.')]) == []


@pytest.mark.parametrize(
    ("entries", "problem"),
    [
        ([], "decided by a model but not classified"),
        ([judgment_entry("If it is great, return success.")], "decisive text is not in the prompt"),
        ([judgment_entry("return success.", yes="outcome=retry")], "yes route"),
        ([judgment_entry("return success."), judgment_entry("return success.")], "already in entry 1"),
        (
            [{"class": JUDGMENT, "points": ["owner/repo/review.dot:6:gate"], "yes": "outcome=success"}],
            "needs",
        ),
        ([{"class": "maybe", "points": ["owner/repo/review.dot:6:gate"]}], "unknown class"),
        ([{"class": PREDICATE_LIKE, "points": ["owner/repo/other.dot:1:x"]}], "no routing point"),
    ],
)
def test_classification_check_reports_each_problem(tmp_path: Path, entries: list[dict], problem: str) -> None:
    """Missing, misquoted, doubled, unknown and dangling entries are each reported."""
    write_sources(tmp_path)
    points = harvest(tmp_path)
    problems = check_classification(points, entries)
    assert any(problem in line for line in problems), problems


def candidates_from(counts: dict[str, int]) -> list[dict]:
    """Return judgment entries, the given number from each source."""
    entries = []
    for source, count in counts.items():
        for number in range(count):
            entries.append({"class": JUDGMENT, "points": [f"{source}/file.dot:{number}:node"]})
    return entries


def sources_of(entries: list[dict]) -> set[str]:
    """Return the sources the given entries come from."""
    sources = set()
    for entry in entries:
        sources.add(candidate_source(entry))
    return sources


def test_sources_are_drawn_in_alphabetical_order_ignoring_case() -> None:
    """A capitalized owner sorts among the lowercase ones, not before all of them."""
    names = ["strongdm/product-page", "TheFellow/fkyeah", "brynary/attractor"]
    assert alphabetical(names) == ["brynary/attractor", "strongdm/product-page", "TheFellow/fkyeah"]


def test_draw_takes_sources_in_alphabetical_order_ignoring_case() -> None:
    """The draw itself visits a lowercase source before a capitalized one that follows it alphabetically.

    With these candidates the two orders draw different conditions, so a draw that sorted sources
    by code point, capitals first, would pick a/two's condition 2 instead of 5.
    """
    candidates = candidates_from({"B/one": 2, "a/two": 7})
    drawn = []
    for entry in select_corpus(candidates, limit=3):
        drawn.append(entry["points"][0])
    assert drawn == ["B/one/file.dot:1:node", "a/two/file.dot:5:node", "a/two/file.dot:6:node"]


def test_corpus_takes_every_candidate_when_there_are_few() -> None:
    """With 12 or fewer candidates nothing is drawn."""
    candidates = candidates_from({"a/one": 5, "b/two": 3})
    assert len(select_corpus(candidates)) == 8


def test_corpus_draw_covers_every_source_and_repeats_exactly() -> None:
    """With more than 12, every source is in the corpus, it holds 12, and the same seed draws the same 12."""
    candidates = candidates_from({"a/one": 20, "b/two": 1, "c/three": 2, "d/four": 9})
    first = select_corpus(candidates)
    assert len(first) == 12
    assert sources_of(first) == {"a/one", "b/two", "c/three", "d/four"}
    assert select_corpus(candidates) == first
    assert select_corpus(candidates, seed=1) != first


def test_inventory_reports_the_predicate_like_share(tmp_path: Path) -> None:
    """One predicate-like condition out of one model-decided condition is 100%."""
    write_sources(tmp_path)
    points = harvest(tmp_path)
    entries = [{"class": PREDICATE_LIKE, "points": ["owner/repo/review.dot:6:gate"], "decisive_text": ""}]
    sources = json.loads((tmp_path / "sources.json").read_text(encoding="utf-8"))
    text = inventory_markdown(points, entries, sources, [])
    assert "1 are predicate-like (100%)" in text
    assert "| [owner/repo](https://github.com/owner/repo) |" in text
