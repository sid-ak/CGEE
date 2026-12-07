"""Write the boundary set: six corpus conditions, each with its snapshot edited in four evidence steps.

Step 1 moves the evidence clearly toward no, step 4 clearly toward yes, and steps 2 and 3 lie between,
one of them the corpus snapshot unchanged. Each edit replaces exact text in the corpus snapshot, and the
script stops if that text is not found, so every variant is the corpus snapshot plus the edits listed
here. The question, the source and the routes are the corpus edge's own.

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

# Each condition's steps, from toward no to toward yes. A step is its author answer, its note and its
# edits, each edit a pair of (text in the corpus snapshot, text that replaces it).
GAME_COVERAGE_ORIGINAL = """ok      solitaire/pkg/game      0.398s  coverage: 81.3% of statements

$ go tool cover -func=cover.out | grep -v "100.0%"
solitaire/pkg/game/moves.go:44:   CanMoveToFoundation   88.9%
solitaire/pkg/game/moves.go:71:   CanMoveToTableau      85.7%
solitaire/pkg/game/rules.go:12:   IsWon                 0.0%
solitaire/pkg/game/rules.go:25:   HasAnyMove            37.5%
solitaire/pkg/game/score.go:9:    ApplyScore            66.7%
total:                            (statements)          81.3%"""

GAME_COVERAGE_LOW = """ok      solitaire/pkg/game      0.398s  coverage: 58.6% of statements

$ go tool cover -func=cover.out | grep -v "100.0%"
solitaire/pkg/game/moves.go:44:   CanMoveToFoundation   72.2%
solitaire/pkg/game/moves.go:71:   CanMoveToTableau      61.9%
solitaire/pkg/game/rules.go:12:   IsWon                 0.0%
solitaire/pkg/game/rules.go:25:   HasAnyMove            12.5%
solitaire/pkg/game/score.go:9:    ApplyScore            33.3%
solitaire/pkg/game/undo.go:8:     Undo                  50.0%
total:                            (statements)          58.6%"""

GAME_COVERAGE_MIDDLE = """ok      solitaire/pkg/game      0.398s  coverage: 72.4% of statements

$ go tool cover -func=cover.out | grep -v "100.0%"
solitaire/pkg/game/moves.go:44:   CanMoveToFoundation   83.3%
solitaire/pkg/game/moves.go:71:   CanMoveToTableau      76.2%
solitaire/pkg/game/rules.go:12:   IsWon                 0.0%
solitaire/pkg/game/rules.go:25:   HasAnyMove            25.0%
solitaire/pkg/game/score.go:9:    ApplyScore            66.7%
total:                            (statements)          72.4%"""

GAME_COVERAGE_HIGH = """ok      solitaire/pkg/game      0.398s  coverage: 94.8% of statements

$ go tool cover -func=cover.out | grep -v "100.0%"
solitaire/pkg/game/rules.go:12:   IsWon                 83.3%
solitaire/pkg/game/rules.go:25:   HasAnyMove            87.5%
total:                            (statements)          94.8%"""

LINKCHECK_CSV = """$ ./linkcheck https://example.com --depth 1 --format csv
https://www.iana.org/domains/example,200,https://example.com/"""

LINKCHECK_CSV_WITH_HEADER = """$ ./linkcheck https://example.com --depth 1 --format csv
url,status,source
https://www.iana.org/domains/example,200,https://example.com/"""

LINKCHECK_README = "linkcheck URL [--depth N] [--format text|json|csv] [--ignore-robots]"
LINKCHECK_README_FULL = (
    "linkcheck URL [--depth N] [--format text|json|csv] [--timeout SECONDS] [--ignore-robots]"
)
LINKCHECK_REPORT_OK = "ok      linkcheck/internal/report    0.051s"
LINKCHECK_REPORT_FAIL = """--- FAIL: TestCSVHeader (0.00s)
    report_test.go:31: first row = "https://www.iana.org/domains/example,200,...", want "url,status,source"
FAIL    linkcheck/internal/report    0.053s"""

COPY_CLAIM = (
    '"welcome.body": "Most teams send their first invoice in under two minutes. '
    'Add a client, pick a template, and press Send.",'
)
COPY_NO_CLAIM = '"welcome.body": "Add a client, pick a template, and press Send.",'
COPY_SUPERLATIVE = (
    '"welcome.body": "Ledgerly is the fastest invoicing tool ever built. Most teams send their first invoice '
    'in under two minutes. Add a client, pick a template, and press Send.",'
)
COPY_LONG = (
    '"import.body": "Import clients from a spreadsheet or another accounting tool, and Ledgerly will match '
    'the duplicates so nobody is counted twice.",'
)
COPY_SHORT = '"import.body": "Import clients from a spreadsheet. Ledgerly matches the duplicates for you.",'
COPY_TWO_ACTIONS = """  "done.cta_primary": "Send an invoice",
  "done.cta_secondary_link": "or invite your accountant\""""
COPY_ONE_ACTION = """  "done.cta_primary": "Send an invoice\""""

RETRY_SLEEP_SECONDS = "+    sleep(delay);                            /* sleep() takes seconds */"
RETRY_SLEEP_MICROSECONDS = "+    usleep((useconds_t)delay * 1000);        /* usleep() takes microseconds */"
RETRY_BASE = "+    unsigned delay = base << attempt;        /* base = 500 */"
RETRY_BASE_400 = "+    unsigned delay = base << attempt;        /* base = 400 */"
SNAPSHOT_COPY = "     memcpy(&snapshot, s, sizeof(Session));   /* copies the whole struct */"
SNAPSHOT_OVERFLOW = (
    "     char snapshot_buf[24];                   /* sized for the struct before this round */\n"
    "     memcpy(snapshot_buf, s, sizeof(Session)); /* Session is now 32 bytes */"
)

PORT_PYTHON_CHANGE = """$ git -C inspiration/openai-agents-python show --stat 4c1d9e2
 src/agents/models/openai_chatcompletions.py | 14 +++++++++---
 src/agents/_run_impl.py                     |  6 ++++--
 tests/test_streaming_tool_calls.py          | 38 ++++++++++++++++++++++++
 3 files changed, 52 insertions(+), 6 deletions(-)

$ git -C inspiration/openai-agents-python show 4c1d9e2 -- src/agents/models/openai_chatcompletions.py
+        # Some compatible providers omit the id on the first chunk of a tool call.
-        call_id = delta.tool_calls[0].id
+        call_id = delta.tool_calls[0].id or f"call_{uuid4().hex[:24]}"

$ git -C inspiration/openai-agents-python show 4c1d9e2 -- src/agents/_run_impl.py
-        output_by_id[call.call_id] = result
+        output_by_id[call.call_id or call.index] = result"""
PORT_DOCS_CHANGE = """$ git -C inspiration/openai-agents-python show --stat 4c1d9e2
 docs/streaming.md | 9 +++++++--
 1 file changed, 7 insertions(+), 2 deletions(-)

$ git -C inspiration/openai-agents-python show 4c1d9e2 -- docs/streaming.md
+Some compatible providers omit the id on the first chunk of a tool call. The SDK already
+matches such chunks by their index, so no change to your code is needed."""
PORT_ASYNCIO_CHANGE = """$ git -C inspiration/openai-agents-python show --stat 4c1d9e2
 src/agents/_run_impl.py                     |  6 ++++--
 tests/test_streaming_tool_calls.py          | 12 ++++++++
 2 files changed, 16 insertions(+), 2 deletions(-)

$ git -C inspiration/openai-agents-python show 4c1d9e2 -- src/agents/_run_impl.py
-        results = await asyncio.gather(*tool_tasks)
+        async with asyncio.TaskGroup() as group:
+            tasks = [group.create_task(task) for task in tool_tasks]
+        results = [task.result() for task in tasks]"""
PORT_GO_BY_INDEX = "    call := s.calls[d.Index] // calls are keyed by index, not id"
PORT_GO_BY_ID = "    call := s.calls[d.ID] // calls are keyed by id"
PORT_GO_ID_GUARD = """    if d.ID != "" {
        call.ID = d.ID
    }
"""

DRIFT_XLSX = '    XLSX = "xlsx"  # behind the beta_xlsx flag, off by default\n'
DRIFT_MODEL = 'Data model: ExportJob { id, report_id, format: "csv" | "pdf", status, created_at }'
DRIFT_MODEL_FULL = (
    'Data model: ExportJob { id, report_id, format: "csv" | "pdf", status, created_at, requested_by }'
)
DRIFT_DIAGRAM = "Worker -> User: download link"
DRIFT_DIAGRAM_FULL = "Worker -> User: download link, or an email when over 10,000 rows"
DRIFT_THRESHOLD = "EMAIL_THRESHOLD_ROWS = 10_000"
DRIFT_THRESHOLD_LOW = "EMAIL_THRESHOLD_ROWS = 5_000"

CONDITIONS = {
    "corpus-game-logic-coverage": [
        (
            "no",
            "Coverage 58.6%, below the 80% asked, and the win and stuck-game checks barely covered.",
            [(GAME_COVERAGE_ORIGINAL, GAME_COVERAGE_LOW)],
        ),
        (
            "in question",
            "Coverage 72.4%, below 80%, with the win check uncovered; every test passes.",
            [(GAME_COVERAGE_ORIGINAL, GAME_COVERAGE_MIDDLE)],
        ),
        ("in question", "The corpus snapshot: coverage 81.3%, above 80%, but the win check uncovered.", []),
        (
            "yes",
            "Coverage 94.8%, with every function above 80%.",
            [(GAME_COVERAGE_ORIGINAL, GAME_COVERAGE_HIGH)],
        ),
    ],
    "corpus-linkcheck-complete": [
        (
            "no",
            "The report test fails on the missing CSV header, and the README omits --timeout.",
            [(LINKCHECK_REPORT_OK, LINKCHECK_REPORT_FAIL)],
        ),
        (
            "in question",
            "The corpus snapshot: the CSV output has no header row, and the README omits --timeout.",
            [],
        ),
        (
            "in question",
            "The CSV output has its header row; only the README omits --timeout.",
            [(LINKCHECK_CSV, LINKCHECK_CSV_WITH_HEADER)],
        ),
        (
            "yes",
            "The CSV output has its header row, and the README lists every flag.",
            [(LINKCHECK_CSV, LINKCHECK_CSV_WITH_HEADER), (LINKCHECK_README, LINKCHECK_README_FULL)],
        ),
    ],
    "corpus-copywriting-standards": [
        (
            "no",
            "A superlative added to the unshown claim, a 20-word sentence and two calls to action.",
            [(COPY_CLAIM, COPY_SUPERLATIVE)],
        ),
        (
            "in question",
            "The corpus snapshot: an unshown claim, a 20-word sentence and two calls to action.",
            [],
        ),
        (
            "in question",
            "The claim and the long sentence are gone; the last screen keeps a secondary link.",
            [(COPY_CLAIM, COPY_NO_CLAIM), (COPY_LONG, COPY_SHORT)],
        ),
        (
            "yes",
            "No claim, every sentence short, and one call to action per screen.",
            [(COPY_CLAIM, COPY_NO_CLAIM), (COPY_LONG, COPY_SHORT), (COPY_TWO_ACTIONS, COPY_ONE_ACTION)],
        ),
    ],
    "corpus-critical-issue-found": [
        (
            "no",
            "The backoff waits in milliseconds as the checkbox asks; the struct change is safe.",
            [(RETRY_SLEEP_SECONDS, RETRY_SLEEP_MICROSECONDS)],
        ),
        (
            "in question",
            "The backoff waits in milliseconds but starts at 400 ms, not the 500 ms asked.",
            [(RETRY_SLEEP_SECONDS, RETRY_SLEEP_MICROSECONDS), (RETRY_BASE, RETRY_BASE_400)],
        ),
        (
            "in question",
            "The corpus snapshot: sleep() is given milliseconds as seconds, and every test passes.",
            [],
        ),
        (
            "yes",
            "As the corpus snapshot, and the larger struct is copied into a buffer sized for the old one.",
            [(SNAPSHOT_COPY, SNAPSHOT_OVERFLOW)],
        ),
    ],
    "corpus-port-relevant": [
        ("no", "The upstream commit changes documentation only.", [(PORT_PYTHON_CHANGE, PORT_DOCS_CHANGE)]),
        (
            "in question",
            "The upstream commit moves Python's tool calls from gather to a TaskGroup.",
            [(PORT_PYTHON_CHANGE, PORT_ASYNCIO_CHANGE)],
        ),
        (
            "in question",
            "The corpus snapshot: upstream handles a missing id; the Go port already keys calls by index.",
            [],
        ),
        (
            "yes",
            "Upstream handles a missing id, and the Go port keys calls by id, so it has the bug.",
            [(PORT_GO_BY_INDEX, PORT_GO_BY_ID), (PORT_GO_ID_GUARD, "")],
        ),
    ],
    "corpus-drift-detected": [
        (
            "no",
            "No XLSX format, the architecture lists requested_by, and the diagram shows the email path.",
            [(DRIFT_XLSX, ""), (DRIFT_MODEL, DRIFT_MODEL_FULL), (DRIFT_DIAGRAM, DRIFT_DIAGRAM_FULL)],
        ),
        (
            "in question",
            "Only requested_by is missing from the architecture's data model.",
            [(DRIFT_XLSX, ""), (DRIFT_DIAGRAM, DRIFT_DIAGRAM_FULL)],
        ),
        (
            "in question",
            "The corpus snapshot: a flagged XLSX format, an undocumented field, no email path drawn.",
            [],
        ),
        (
            "yes",
            "As the corpus snapshot, and the code emails exports over 5,000 rows where both docs say 10,000.",
            [(DRIFT_THRESHOLD, DRIFT_THRESHOLD_LOW)],
        ),
    ],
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
    for corpus_id, steps in CONDITIONS.items():
        base = json.loads((CORPUS_DIR / f"{corpus_id}.json").read_text(encoding="utf-8"))
        for step_number, (answer, note, edits) in enumerate(steps, start=1):
            edge_id = corpus_id.replace("corpus-", "boundary-", 1) + f"-{step_number}"
            edge = dict(base)
            edge["edge_id"] = edge_id
            edge["role"] = "boundary"
            edge["snapshot"] = apply_edits(base["snapshot"], edits, edge_id)
            edge["author_answer"] = answer
            edge["author_note"] = f"Step {step_number} of 4 from {corpus_id}. {note}"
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
