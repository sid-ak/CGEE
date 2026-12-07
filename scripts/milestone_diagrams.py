"""Generate one architecture diagram per milestone, with that milestone's parts outlined in red.

Each `docs/assets/milestone-N.svg` is `docs/assets/architecture.svg` with red outlines around the
boxes that milestone built, so each milestone page can show where its work sits in the whole
system. The copies are generated rather than edited by hand, so a change to the architecture
diagram reaches every milestone diagram, and `--check` fails the docs build when one is out of date.

Run from the repository root:

    uv run python scripts/milestone_diagrams.py           write the milestone diagrams
    uv run python scripts/milestone_diagrams.py --check   exit 1 if a committed diagram differs
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "docs" / "assets" / "architecture.svg"
TITLE = "<title>CGEE architecture</title>"

# How far an outline sits outside the boxes it surrounds, in SVG units.
PADDING = 6

# Each milestone's highlighted areas, as (x, y, width, height) around boxes in architecture.svg.
# An area may cover several neighbouring boxes. The outline is drawn PADDING outside it.
MILESTONES = {
    "1": (
        "Pinned serving environment",
        [
            (24, 76, 988, 64),  # start script, model server, model and environment manifest
            (24, 236, 588, 64),  # server client, probe and replay runner
            (24, 412, 588, 64),  # schemas, run log and decision records
        ],
    ),
    "1.5": (
        "Reproduction pilot",
        [
            (24, 76, 232, 64),  # the start script, which now passes extra server flags on
            (780, 76, 232, 64),  # the pilot server's manifest
            (624, 236, 388, 64),  # pilot runner and pilot analysis
            (624, 412, 388, 64),  # pilot records and pilot results
        ],
    ),
    "2": (
        "Frozen edge corpus",
        [
            (24, 580, 232, 64),  # the edge corpus
        ],
    ),
    "3": (
        "Calibration and gate configuration",
        [
            (276, 580, 232, 64),  # calibration
        ],
    ),
    "4": (
        "Tested runtime gate",
        [
            (528, 580, 232, 64),  # the runtime gate
        ],
    ),
}


def outline(area: tuple[int, int, int, int]) -> str:
    """Return the SVG rectangle that draws a red outline PADDING outside the area."""
    x, y, width, height = area
    return (
        f'  <rect x="{x - PADDING}" y="{y - PADDING}" width="{width + 2 * PADDING}" '
        f'height="{height + 2 * PADDING}" rx="10" fill="none" stroke="#dc2626" stroke-width="3"/>\n'
    )


def render(source: str, number: str, name: str, areas: list[tuple[int, int, int, int]]) -> str:
    """Return the source diagram with milestone `number`'s title and its areas outlined."""
    if TITLE not in source or "</svg>" not in source:
        raise SystemExit(f"error: {SOURCE} no longer has the title or closing tag this script edits")

    title = f"<title>Milestone {number}, {name}: its parts of the architecture outlined in red</title>"
    outlines = f"  <!-- Milestone {number} highlight -->\n"
    for area in areas:
        outlines += outline(area)
    header = "<!-- Generated from architecture.svg by scripts/milestone_diagrams.py. Do not edit. -->\n"

    body = source.replace(TITLE, title, 1).replace("</svg>", outlines + "</svg>", 1)
    declaration, rest = body.split("\n", 1)
    return f"{declaration}\n{header}{rest}"


def main(arguments: list[str]) -> int:
    """Write every milestone diagram, or with `--check` report the ones that are out of date."""
    if arguments[1:] not in ([], ["--check"]):
        print("usage: scripts/milestone_diagrams.py [--check]", file=sys.stderr)
        return 2
    check = arguments[1:] == ["--check"]
    source = SOURCE.read_text(encoding="utf-8")
    stale = []

    for number, (name, areas) in MILESTONES.items():
        target = SOURCE.with_name(f"milestone-{number}.svg")
        expected = render(source, number, name, areas)
        current = None
        if target.exists():
            current = target.read_text(encoding="utf-8")

        if current == expected:
            continue
        if check:
            stale.append(target.relative_to(ROOT))
        else:
            target.write_text(expected, encoding="utf-8")
            print(f"wrote {target.relative_to(ROOT)}")

    if stale:
        print("error: milestone diagrams are out of date; run scripts/milestone_diagrams.py", file=sys.stderr)
        for path in stale:
            print(f"  {path}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
