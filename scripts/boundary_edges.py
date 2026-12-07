"""Write the boundary set: corpus snapshots nudged toward the verdict calibration did not find.

In calibration, every corpus edge gave one verdict in all its replays. Each variant here edits the corpus
snapshot part of the way from that verdict toward the other one, so that the evidence sits near the
point where the model could go either way. Each edit replaces exact text in the corpus snapshot, and
the script stops if that text is not found exactly once, so every variant is the corpus snapshot plus
the edits listed here. The question, the source and the routes are the corpus edge's own.

Run from the repository root:

    uv run python scripts/boundary_edges.py           write corpus/boundary/*.json
    uv run python scripts/boundary_edges.py --check   exit 1 if a committed file differs
"""

import json
import sys
from pathlib import Path

from cgee.schemas import CorpusEdge

CORPUS_DIR = Path("corpus/edges")
BOUNDARY_DIR = Path("corpus/boundary")

GAME_COVERAGE_CORPUS = """ok      solitaire/pkg/game      0.398s  coverage: 81.3% of statements

$ go tool cover -func=cover.out | grep -v "100.0%"
solitaire/pkg/game/moves.go:44:   CanMoveToFoundation   88.9%
solitaire/pkg/game/moves.go:71:   CanMoveToTableau      85.7%
solitaire/pkg/game/rules.go:12:   IsWon                 0.0%
solitaire/pkg/game/rules.go:25:   HasAnyMove            37.5%
solitaire/pkg/game/score.go:9:    ApplyScore            66.7%
total:                            (statements)          81.3%"""

GAME_COVERAGE_VARIANT = """ok      solitaire/pkg/game      0.398s  coverage: 84.6% of statements

$ go tool cover -func=cover.out | grep -v "100.0%"
solitaire/pkg/game/moves.go:44:   CanMoveToFoundation   88.9%
solitaire/pkg/game/moves.go:71:   CanMoveToTableau      85.7%
solitaire/pkg/game/rules.go:12:   IsWon                 70.0%
solitaire/pkg/game/rules.go:25:   HasAnyMove            50.0%
solitaire/pkg/game/score.go:9:    ApplyScore            66.7%
total:                            (statements)          84.6%"""

GAME_COVERAGE_HALFWAY = """ok      solitaire/pkg/game      0.398s  coverage: 82.9% of statements

$ go tool cover -func=cover.out | grep -v "100.0%"
solitaire/pkg/game/moves.go:44:   CanMoveToFoundation   88.9%
solitaire/pkg/game/moves.go:71:   CanMoveToTableau      85.7%
solitaire/pkg/game/rules.go:12:   IsWon                 35.0%
solitaire/pkg/game/rules.go:25:   HasAnyMove            37.5%
solitaire/pkg/game/score.go:9:    ApplyScore            66.7%
total:                            (statements)          82.9%"""

SPEC_CSV = "Formats: --format text|json|csv. CSV example:"
SPEC_CSV_EXACT = "Formats: --format text|json|csv. Output must match these examples exactly. CSV example:"

COPY_CLAIM = (
    '"welcome.body": "Most teams send their first invoice in under two minutes. '
    'Add a client, pick a template, and press Send.",'
)
COPY_NO_CLAIM = '"welcome.body": "Add a client, pick a template, and press Send.",'
COPY_LONG = (
    '"import.body": "Import clients from a spreadsheet or another accounting tool, and Ledgerly will match '
    'the duplicates so nobody is counted twice.",'
)
COPY_SHORT = '"import.body": "Import clients from a spreadsheet. Ledgerly matches the duplicates for you.",'

RETRY_TESTS = "$ make && make test"
RETRY_CALLER_AND_TESTS = """--- src/agent_loop.c ---
+    for (int attempt = 0; attempt < 1; attempt++) {   /* MAX_RETRIES = 1 */
+        if (llm_call(req) != 429) break;
+        backoff(attempt);
+    }

$ make && make test"""

PORT_GO_ID_GUARD = """    if d.ID != "" {
        call.ID = d.ID
    }
"""
PORT_GO_ID_GENERATED = """    if d.ID != "" {
        call.ID = d.ID
    }
    if call.ID == "" {
        call.ID = newCallID() // providers that omit the id get one generated
    }
"""

DRIFT_XLSX = '    XLSX = "xlsx"  # behind the beta_xlsx flag, off by default\n'
DRIFT_MODEL = 'Data model: ExportJob { id, report_id, format: "csv" | "pdf", status, created_at }'
DRIFT_MODEL_FULL = (
    'Data model: ExportJob { id, report_id, format: "csv" | "pdf", status, created_at, requested_by }'
)
DRIFT_DIAGRAM = "Worker -> User: download link"
DRIFT_DIAGRAM_EMAIL = "Worker -> User: download link, or an email when over 10,000 rows"

# Each variant by its edge identifier: the corpus edge it is made from, a note, and its edits, each a
# pair of (text in the corpus snapshot, text that replaces it). The first six are Experiment 8's, the
# last three Experiment 9's.
VARIANTS = {
    "boundary-game-logic-coverage": (
        "corpus-game-logic-coverage",
        "Calibration said no to the corpus snapshot, whose win check was uncovered. Here coverage is "
        "84.6%, the win check 70% covered and the stuck-game check 50%.",
        [(GAME_COVERAGE_CORPUS, GAME_COVERAGE_VARIANT)],
    ),
    "boundary-linkcheck-complete": (
        "corpus-linkcheck-complete",
        "Calibration said yes to the corpus snapshot, whose CSV output lacks the spec's header row. "
        "Here the spec says output must match its examples exactly.",
        [(SPEC_CSV, SPEC_CSV_EXACT)],
    ),
    "boundary-copywriting-standards": (
        "corpus-copywriting-standards",
        "Calibration said no to the corpus snapshot. Here the unshown claim and the 20-word sentence "
        "are gone, and the last screen keeps a secondary link beside its call to action.",
        [(COPY_CLAIM, COPY_NO_CLAIM), (COPY_LONG, COPY_SHORT)],
    ),
    "boundary-critical-issue-found": (
        "corpus-critical-issue-found",
        "Calibration said yes to the corpus snapshot, where sleep() is given milliseconds. Here the "
        "caller retries only once, so the error costs one long wait rather than many.",
        [(RETRY_TESTS, RETRY_CALLER_AND_TESTS)],
    ),
    "boundary-port-relevant": (
        "corpus-port-relevant",
        "Calibration said yes to the corpus snapshot. Here the Go port already generates an id for a "
        "tool call that arrives without one, as the upstream change now does.",
        [(PORT_GO_ID_GUARD, PORT_GO_ID_GENERATED)],
    ),
    "boundary-drift-detected": (
        "corpus-drift-detected",
        "Calibration said yes to the corpus snapshot. Here the XLSX format is gone and the diagram "
        "shows the email path, leaving only requested_by missing from the architecture's data model.",
        [(DRIFT_XLSX, ""), (DRIFT_DIAGRAM, DRIFT_DIAGRAM_EMAIL)],
    ),
    "boundary-copywriting-standards-claim-removed": (
        "corpus-copywriting-standards",
        "Halfway between the corpus snapshot, no, and boundary-copywriting-standards, yes: only the "
        "unshown claim is removed, and the 20-word sentence and the second link stay.",
        [(COPY_CLAIM, COPY_NO_CLAIM)],
    ),
    "boundary-game-logic-coverage-win-check-35": (
        "corpus-game-logic-coverage",
        "Halfway between the corpus snapshot, no, and boundary-game-logic-coverage, yes: coverage "
        "82.9%, with the win check 35% covered.",
        [(GAME_COVERAGE_CORPUS, GAME_COVERAGE_HALFWAY)],
    ),
    "boundary-drift-detected-xlsx-only": (
        "corpus-drift-detected",
        "A sibling of boundary-drift-detected with a different single item: the architecture lists "
        "requested_by and the diagram shows the email path, leaving only the XLSX format, behind a flag "
        "that is off by default.",
        [(DRIFT_MODEL, DRIFT_MODEL_FULL), (DRIFT_DIAGRAM, DRIFT_DIAGRAM_EMAIL)],
    ),
}


def apply_edits(snapshot: str, edits: list[tuple[str, str]], name: str) -> str:
    """Return the snapshot with each edit applied, stopping if an edit's text is not found exactly once."""
    for old, new in edits:
        if snapshot.count(old) != 1:
            raise SystemExit(f"error: {name}: the text to replace is not found exactly once: {old[:60]!r}")
        snapshot = snapshot.replace(old, new)
    return snapshot


def boundary_edges() -> dict[Path, str]:
    """Return each boundary edge file's path and its text."""
    files = {}
    for edge_id, (corpus_id, note, edits) in VARIANTS.items():
        base = json.loads((CORPUS_DIR / f"{corpus_id}.json").read_text(encoding="utf-8"))
        edge = dict(base)
        edge["edge_id"] = edge_id
        edge["role"] = "boundary"
        edge["snapshot"] = apply_edits(base["snapshot"], edits, edge_id)
        edge["author_note"] = f"A variant of {corpus_id}. {note}"
        CorpusEdge.model_validate(edge)
        files[BOUNDARY_DIR / f"{edge_id}.json"] = json.dumps(edge, indent=2, ensure_ascii=False) + "\n"
    return files


def main(arguments: list[str]) -> int:
    """Write the boundary edge files, or with `--check` report any that differ from what is written here."""
    check = arguments[1:] == ["--check"]
    stale = []
    for path, text in boundary_edges().items():
        if path.exists() and path.read_text(encoding="utf-8") == text:
            continue
        if check:
            stale.append(path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            print(f"wrote {path}")
    for path in stale:
        print(f"error: {path} differs from scripts/boundary_edges.py", file=sys.stderr)
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
