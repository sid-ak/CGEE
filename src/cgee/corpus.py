"""Check the frozen corpus against the harvest, hash every snapshot and write or verify the manifest.

Run from the repository root:

    uv run python -m cgee.corpus

It reads the corpus edges in `corpus/edges/` and the negative controls in `corpus/controls/`,
validates each against the corpus edge schema, and checks that they are exactly the conditions the
harvest drew: the corpus from the judgments, and the controls from the predicate-like conditions
with a quoted decisive text, with the same seeded draw. It then writes `corpus/manifest.json`: the
SHA-256 of every snapshot and of every whole edge file, the positive control's included, and one hash
over all of them, so a change to any field of any edge, the question asked included, changes the manifest.

With `--check` it writes nothing, and fails if the manifest does not match the edge files.
"""

import argparse
import hashlib
import json
from pathlib import Path

from cgee.harvest import (
    CLASSIFICATION_PATH,
    PREDICATE_LIKE,
    ROUTING_POINTS_PATH,
    drawn_corpus,
    points_by_id,
    select_corpus,
    yes_route_exists,
)
from cgee.replay import load_edge, snapshot_hash
from cgee.schemas import AuthorAnswer, CorpusEdge, EdgeRole

EDGES_DIR = Path("corpus/edges")
CONTROLS_DIR = Path("corpus/controls")
POSITIVE_CONTROL_PATH = Path("corpus/pilot/moderate-build-warnings.json")
MANIFEST_PATH = Path("corpus/manifest.json")

# How many negative controls are drawn, and the answers they are written for, in drawn order.
CONTROL_COUNT = 6
CONTROL_ANSWERS = [AuthorAnswer.YES, AuthorAnswer.NO]

POSITIVE_CONTROL = "positive control"


def load_corpus_edges(folder: Path) -> list[CorpusEdge]:
    """Return every edge file in a folder, validated against the corpus edge schema, sorted by identifier."""
    edges = []
    for path in sorted(folder.glob("*.json")):
        edge = CorpusEdge.model_validate_json(path.read_text(encoding="utf-8"))
        if path.stem != edge.edge_id:
            raise ValueError(f"{path} holds edge {edge.edge_id}; the file is named after its edge")
        edges.append(edge)
    return edges


def drawn_controls(entries: list[dict]) -> list[dict]:
    """Return the predicate-like conditions drawn as negative controls, each with its intended answer."""
    pool = []
    for entry in entries:
        if entry["class"] == PREDICATE_LIKE and entry.get("decisive_text"):
            pool.append(entry)
    controls = []
    for number, entry in enumerate(select_corpus(pool, limit=CONTROL_COUNT)):
        answer = CONTROL_ANSWERS[number % len(CONTROL_ANSWERS)]
        controls.append({"entry": entry, "answer": answer})
    return controls


def edge_problems(edge: CorpusEdge, entry: dict, by_id: dict[str, dict]) -> list[str]:
    """Return what does not match between an edge file and the condition it was drawn as."""
    problems = []
    if edge.decisive_text != entry["decisive_text"]:
        problems.append(f"{edge.edge_id}: its decisive text differs from the classification's")
    if edge.source_url != by_id[edge.source]["url"]:
        problems.append(f"{edge.edge_id}: its source link differs from the harvested one")
    route = {"points": [edge.source], "yes": edge.yes_route}
    if not yes_route_exists(route, by_id):
        problems.append(f"{edge.edge_id}: its yes route is not an edge of {edge.source}")
    if "yes" in entry and edge.yes_route != entry["yes"]:
        problems.append(f"{edge.edge_id}: its yes route differs from the classification's")
    return problems


def check_corpus(
    corpus: list[CorpusEdge], controls: list[CorpusEdge], entries: list[dict], points: list[dict]
) -> list[str]:
    """Return every problem with the edge files, or an empty list when they are exactly what was drawn."""
    by_id = points_by_id(points)
    problems = []
    expected = {}
    for entry in drawn_corpus(entries):
        expected[entry["points"][0]] = {
            "entry": entry,
            "role": EdgeRole.CORPUS,
            "answer": AuthorAnswer.IN_QUESTION,
        }
    for control in drawn_controls(entries):
        first = control["entry"]["points"][0]
        expected[first] = {
            "entry": control["entry"],
            "role": EdgeRole.NEGATIVE_CONTROL,
            "answer": control["answer"],
        }
    found = set()
    for edge in corpus + controls:
        if edge.source not in expected:
            problems.append(f"{edge.edge_id}: {edge.source} was not drawn")
            continue
        if edge.source in found:
            problems.append(f"{edge.edge_id}: {edge.source} has more than one edge file")
        found.add(edge.source)
        wanted = expected[edge.source]
        if edge.role != wanted["role"]:
            problems.append(f"{edge.edge_id}: drawn as {wanted['role'].value}, filed as {edge.role.value}")
        if edge.author_answer != wanted["answer"]:
            problems.append(
                f"{edge.edge_id}: written for {edge.author_answer.value}, drawn for {wanted['answer'].value}"
            )
        problems.extend(edge_problems(edge, wanted["entry"], by_id))
    for source in expected:
        if source not in found:
            problems.append(f"{source} was drawn but has no edge file")
    for edge in corpus:
        if edge.role != EdgeRole.CORPUS:
            problems.append(f"{edge.edge_id}: a file in the corpus folder must be a corpus edge")
    for edge in controls:
        if edge.role != EdgeRole.NEGATIVE_CONTROL:
            problems.append(f"{edge.edge_id}: a file in the controls folder must be a negative control")
    return problems


def file_hash(path: Path) -> str:
    """Return the SHA-256 of a file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest_row(edge_id: str, role: str, file: Path, source: str, snapshot: str) -> dict:
    """Return one manifest row: an edge, its file, its source, and its snapshot's and file's hashes."""
    return {
        "edge_id": edge_id,
        "role": role,
        "file": file.as_posix(),
        "source": source,
        "snapshot_sha256": snapshot_hash(snapshot),
        "file_sha256": file_hash(file),
    }


def build_manifest(
    corpus: list[CorpusEdge],
    controls: list[CorpusEdge],
    edges_dir: Path,
    controls_dir: Path,
    positive_path: Path,
) -> dict:
    """Return the manifest: every edge's snapshot and file hashes, and one hash over all of them in order."""
    rows = []
    for edge in corpus:
        rows.append(
            manifest_row(
                edge.edge_id, edge.role.value, edges_dir / f"{edge.edge_id}.json", edge.source, edge.snapshot
            )
        )
    for edge in controls:
        file = controls_dir / f"{edge.edge_id}.json"
        rows.append(manifest_row(edge.edge_id, edge.role.value, file, edge.source, edge.snapshot))
    positive = load_edge(positive_path)
    rows.append(
        manifest_row(positive["edge_id"], POSITIVE_CONTROL, positive_path, "pilot", positive["snapshot"])
    )
    lines = []
    for row in rows:
        lines.append(f"{row['edge_id']} {row['snapshot_sha256']} {row['file_sha256']}")
    set_hash = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
    return {"set_sha256": set_hash, "edges": rows}


def current_manifest() -> dict:
    """Load the edge files, check them against the harvest's draw, and return the manifest they hash to.

    Raises ValueError listing every problem when the edge files are not exactly what was drawn.
    """
    corpus = load_corpus_edges(EDGES_DIR)
    controls = load_corpus_edges(CONTROLS_DIR)
    entries = json.loads(CLASSIFICATION_PATH.read_text(encoding="utf-8"))
    points = json.loads(ROUTING_POINTS_PATH.read_text(encoding="utf-8"))
    problems = check_corpus(corpus, controls, entries, points)
    if problems:
        raise ValueError("The edge files do not match the harvest's draw:\n" + "\n".join(problems))
    return build_manifest(corpus, controls, EDGES_DIR, CONTROLS_DIR, POSITIVE_CONTROL_PATH)


def manifest_text(manifest: dict) -> str:
    """Return the manifest as it is written to its file."""
    return json.dumps(manifest, indent=2) + "\n"


def drawn_manifest() -> dict:
    """Return the manifest the edge files hash to, stopping with a message if they are not the draw."""
    try:
        return current_manifest()
    except ValueError as problem:
        raise SystemExit(str(problem)) from problem


def check_frozen() -> dict:
    """Return the manifest after checking that the edge files are still the draw and still hash to it."""
    manifest = drawn_manifest()
    if MANIFEST_PATH.read_text(encoding="utf-8") != manifest_text(manifest):
        raise SystemExit(f"{MANIFEST_PATH} does not match the edge files: an edge changed after freezing")
    return manifest


def main() -> None:
    """Check the edge files against the harvest's draw, then write the manifest, or with --check verify it."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="verify the manifest instead of writing it")
    arguments = parser.parse_args()

    if arguments.check:
        manifest = check_frozen()
        print(f"{MANIFEST_PATH} matches all {len(manifest['edges'])} edges; set {manifest['set_sha256']}")
        return
    manifest = drawn_manifest()
    MANIFEST_PATH.write_text(manifest_text(manifest), encoding="utf-8")
    print(f"wrote {MANIFEST_PATH}: {len(manifest['edges'])} edges; set {manifest['set_sha256']}")


if __name__ == "__main__":
    main()
