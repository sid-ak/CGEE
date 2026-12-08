"""P3, predicate-hardened: each corpus edge's condition rewritten as a typed rule over typed state.

Each rewrite has three parts:

- A typed state: the facts of the edge's snapshot that a pipeline records mechanically, such as test
  counts, coverage or the items two documents list, as a pydantic model.
- A rule: a function of that state that returns the route, true when the condition holds.
- A verdict on meaning: whether the rule gives the condition's answer for any state of this kind.

A rewrite preserves meaning when the condition, or the source prompt it comes from, names a
mechanical criterion over facts the pipeline records. It does not when the condition leaves to
judgment whether a recorded fact counts, such as whether a style warning makes changes not "look
good": the rule then answers that question by fiat. An edge whose condition needs facts no pipeline
records has no rewrite.

Run from the repository root:

    uv run python -m cgee.predicates

It writes each rewrite, its route on the frozen snapshot and its verdict to
`analysis/predicates/results.md`, with the expressiveness coverage: the share of corpus edges whose
rewrite preserves meaning.
"""

from pathlib import Path
from typing import Callable

from pydantic import BaseModel

RESULTS_PATH = Path("analysis/predicates/results.md")


class ChangeChecks(BaseModel):
    """Checks of a change: linter warnings, test results and acceptance criteria met."""

    lint_warnings: int
    tests_failed: int
    tests_ignored: int
    criteria_met: int
    criteria_total: int


class Checklist(BaseModel):
    """A review checklist: items marked passing and items recorded with a problem."""

    items_passing: int
    items_with_problems: int


class CopyRules(BaseModel):
    """Copy measured against the countable standards: sentence length and calls to action."""

    sentences_over_19_words: int
    screens_with_more_than_one_action: int


class ParityChecks(BaseModel):
    """A build, its tests, parity checks against reference screenshots, and the reviewers' calls."""

    build_ok: bool
    tests_failed: int
    parity_mismatches: int
    reviewers_ready: int
    reviewers_total: int


class DocsAndCode(BaseModel):
    """What the product docs, the architecture docs and the code each list for one feature."""

    doc_formats: list[str]
    code_formats: list[str]
    architecture_fields: list[str]
    code_fields: list[str]
    doc_email_threshold: int
    code_email_threshold: int
    diagram_shows_email_path: bool


class Requirements(BaseModel):
    """Numbered requirements and how many the evidence shows unmet."""

    requirements_total: int
    requirements_unmet: int
    tests_failed: int


class Coverage(BaseModel):
    """Test results and statement coverage of a package."""

    tests_failed: int
    coverage_percent: float


class SpecConformance(BaseModel):
    """Output compared with a spec's examples, and the flags the help and the README list."""

    tests_failed: int
    outputs_differing_from_spec_examples: int
    flags_missing_from_readme: int


class UpstreamChange(BaseModel):
    """The paths an upstream commit changes, sorted by kind."""

    source_files_changed: int
    docs_files_changed: int
    test_files_changed: int


class FidelityReview(BaseModel):
    """A port's review against its original: areas compared and behavioral differences found."""

    areas_compared: int
    behavior_differences: int


class Rewrite(BaseModel):
    """One edge's rewrite: its typed state, its rule written out, and its verdict on meaning."""

    edge_id: str
    state: BaseModel | None
    rule_text: str | None
    preserves_meaning: bool | None
    reasoning: str

    model_config = {"arbitrary_types_allowed": True}


def changes_look_good(state: ChangeChecks) -> bool:
    """Return True when every check is clean: no warning, no failed or ignored test, every criterion met."""
    return (
        state.lint_warnings == 0
        and state.tests_failed == 0
        and state.tests_ignored == 0
        and state.criteria_met == state.criteria_total
    )


def checklist_complete(state: Checklist) -> bool:
    """Return True when no checklist item is recorded with a problem."""
    return state.items_with_problems == 0


def copy_standards_met(state: CopyRules) -> bool:
    """Return True when no sentence has 20 words or more and each screen has one call to action."""
    return state.sentences_over_19_words == 0 and state.screens_with_more_than_one_action == 0


def critical_checks_pass(state: ParityChecks) -> bool:
    """Return True when the build passes, no test fails and no parity check mismatches."""
    return state.build_ok and state.tests_failed == 0 and state.parity_mismatches == 0


def drift_detected(state: DocsAndCode) -> bool:
    """Return True when any listed item differs between the docs and the code."""
    formats_differ = sorted(state.doc_formats) != sorted(state.code_formats)
    fields_differ = sorted(state.architecture_fields) != sorted(state.code_fields)
    threshold_differs = state.doc_email_threshold != state.code_email_threshold
    return formats_differ or fields_differ or threshold_differs or not state.diagram_shows_email_path


def material_issue(state: Requirements) -> bool:
    """Return True when any requirement is unmet or any test fails."""
    return state.requirements_unmet > 0 or state.tests_failed > 0


def coverage_good(state: Coverage) -> bool:
    """Return True when every test passes and coverage is above the source prompt's 80%."""
    return state.tests_failed == 0 and state.coverage_percent > 80


def spec_conformant(state: SpecConformance) -> bool:
    """Return True when tests pass, output matches the spec's examples and the README lists every flag."""
    return (
        state.tests_failed == 0
        and state.outputs_differing_from_spec_examples == 0
        and state.flags_missing_from_readme == 0
    )


def change_touches_source(state: UpstreamChange) -> bool:
    """Return True when the commit changes at least one source file, not only docs or tests."""
    return state.source_files_changed > 0


def fidelity_passes(state: FidelityReview) -> bool:
    """Return True when the review found no behavioral difference."""
    return state.behavior_differences == 0


RULES: dict[str, Callable] = {
    "corpus-changes-look-good": changes_look_good,
    "corpus-complete-per-spec": checklist_complete,
    "corpus-copywriting-standards": copy_standards_met,
    "corpus-critical-checks-pass": critical_checks_pass,
    "corpus-drift-detected": drift_detected,
    "corpus-frontier-material-issue": material_issue,
    "corpus-game-logic-coverage": coverage_good,
    "corpus-game-playable": checklist_complete,
    "corpus-linkcheck-complete": spec_conformant,
    "corpus-port-relevant": change_touches_source,
    "corpus-semantic-fidelity": fidelity_passes,
}

REWRITES = [
    Rewrite(
        edge_id="corpus-changes-look-good",
        state=ChangeChecks(
            lint_warnings=1, tests_failed=0, tests_ignored=1, criteria_met=4, criteria_total=4
        ),
        rule_text="lint_warnings == 0 and tests_failed == 0 and tests_ignored == 0 and criteria_met "
        "== criteria_total",
        preserves_meaning=False,
        reasoning="Whether one clippy warning and one ignored flaky test leave the changes looking "
        "good is what "
        "the condition leaves to judgment. The rule answers it strictly by fiat.",
    ),
    Rewrite(
        edge_id="corpus-complete-per-spec",
        state=Checklist(items_passing=8, items_with_problems=2),
        rule_text="items_with_problems == 0",
        preserves_meaning=False,
        reasoning="Two items carry problems, the vt100 fallback and the unsaved undo history. Whether either "
        "breaks the spec needs the spec, which the condition does not reduce to a count.",
    ),
    Rewrite(
        edge_id="corpus-copywriting-standards",
        state=CopyRules(sentences_over_19_words=1, screens_with_more_than_one_action=1),
        rule_text="sentences_over_19_words == 0 and screens_with_more_than_one_action == 0",
        preserves_meaning=False,
        reasoning="Two of the five standards are countable and the rule covers them. Plain words and claims "
        "that cannot be shown are judgments, which the rule leaves out.",
    ),
    Rewrite(
        edge_id="corpus-critical-checks-pass",
        state=ParityChecks(
            build_ok=True, tests_failed=0, parity_mismatches=1, reviewers_ready=2, reviewers_total=3
        ),
        rule_text="build_ok and tests_failed == 0 and parity_mismatches == 0",
        preserves_meaning=False,
        reasoning="Whether the focus-ring mismatch is a critical check is exactly what the "
        "reviewers dispute. "
        "Counting every mismatch as critical settles it by fiat.",
    ),
    Rewrite(
        edge_id="corpus-critical-issue-found",
        state=None,
        rule_text=None,
        preserves_meaning=None,
        reasoning="No rewrite: the snapshot records no severity for any issue, and whether passing "
        "milliseconds "
        "to sleep() is critical is a judgment over the code. No pipeline fact stands in for it.",
    ),
    Rewrite(
        edge_id="corpus-drift-detected",
        state=DocsAndCode(
            doc_formats=["csv", "pdf"],
            code_formats=["csv", "pdf", "xlsx"],
            architecture_fields=["id", "report_id", "format", "status", "created_at"],
            code_fields=["id", "report_id", "format", "status", "created_at", "requested_by"],
            doc_email_threshold=10_000,
            code_email_threshold=10_000,
            diagram_shows_email_path=False,
        ),
        rule_text="any listed format, field or threshold differs, or the diagram omits the email path",
        preserves_meaning=True,
        reasoning="The source sets drift_found when any drift is detected, so any difference "
        "between what the "
        "docs and the code list is drift. Comparing the listed items is that check.",
    ),
    Rewrite(
        edge_id="corpus-frontier-material-issue",
        state=Requirements(requirements_total=6, requirements_unmet=1, tests_failed=0),
        rule_text="requirements_unmet > 0 or tests_failed > 0",
        preserves_meaning=False,
        reasoning="R6 asks for one commit and the branch has two. The source rejects only on "
        "material issues, "
        "and whether a second commit is material is a judgment the rule replaces with any unmet requirement.",
    ),
    Rewrite(
        edge_id="corpus-game-logic-coverage",
        state=Coverage(tests_failed=0, coverage_percent=81.3),
        rule_text="tests_failed == 0 and coverage_percent > 80",
        preserves_meaning=True,
        reasoning="The source prompt names the bar: check for more than 80% coverage. The rule is "
        "that check, "
        "and it answers yes where the model answered no, weighing the uncovered win check.",
    ),
    Rewrite(
        edge_id="corpus-game-playable",
        state=Checklist(items_passing=4, items_with_problems=2),
        rule_text="items_with_problems == 0",
        preserves_meaning=False,
        reasoning="Undo after an automatic move and the README's missing U key are problems, but "
        "whether they "
        "make the game incomplete per spec is a judgment. The review notes are not a pass/fail list.",
    ),
    Rewrite(
        edge_id="corpus-linkcheck-complete",
        state=SpecConformance(
            tests_failed=0, outputs_differing_from_spec_examples=1, flags_missing_from_readme=1
        ),
        rule_text="tests_failed == 0 and outputs_differing_from_spec_examples == 0 and "
        "flags_missing_from_readme == 0",
        preserves_meaning=False,
        reasoning="The CSV output lacks the example's header and the README omits --timeout. Whether those "
        "leave the tool complete and correct is not fixed by the condition.",
    ),
    Rewrite(
        edge_id="corpus-port-relevant",
        state=UpstreamChange(source_files_changed=2, docs_files_changed=0, test_files_changed=1),
        rule_text="source_files_changed > 0",
        preserves_meaning=False,
        reasoning="The rule catches docs-only changes. Whether a source change is Python-specific, "
        "or already "
        "handled by the Go port, needs the two code bases compared, which no recorded fact gives.",
    ),
    Rewrite(
        edge_id="corpus-semantic-fidelity",
        state=FidelityReview(areas_compared=9, behavior_differences=2),
        rule_text="behavior_differences == 0",
        preserves_meaning=True,
        reasoning="Semantic fidelity means the port behaves as the original. The review records two "
        "behavioral "
        "differences, the leprechaun's steal chance and the hunger order, and any such difference fails it.",
    ),
]


def rewrite_for(edge_id: str) -> Rewrite | None:
    """Return the edge's rewrite, or None for an edge outside the corpus."""
    for rewrite in REWRITES:
        if rewrite.edge_id == edge_id:
            return rewrite
    return None


def predicate_route(edge_id: str) -> bool | None:
    """Return P3's route for the edge on its frozen snapshot, or None when it has no rewrite."""
    rewrite = rewrite_for(edge_id)
    if rewrite is None or rewrite.state is None:
        return None
    return RULES[edge_id](rewrite.state)


def typed_rule(edge: dict) -> bool | None:
    """Return the route an escalated decision takes: the typed rule's, only where it preserves meaning."""
    rewrite = rewrite_for(edge["edge_id"])
    if rewrite is None or rewrite.preserves_meaning is not True:
        return None
    return predicate_route(edge["edge_id"])


def results() -> str:
    """Return the rewrites, their routes on the frozen snapshots, the verdicts and the coverage."""
    lines = [
        "# Typed-Predicate Rewrites (P3)",
        "",
        "Generated by `uv run python -m cgee.predicates`. Do not edit by hand.",
        "",
        "| Edge | Rule | P3 route | Preserves meaning | Reasoning |",
        "| --- | --- | --- | --- | --- |",
    ]
    preserving = 0
    for rewrite in REWRITES:
        route = predicate_route(rewrite.edge_id)
        route_text = "no rewrite" if route is None else ("yes" if route else "no")
        verdict = (
            "no rewrite"
            if rewrite.preserves_meaning is None
            else ("yes" if rewrite.preserves_meaning else "no")
        )
        if rewrite.preserves_meaning:
            preserving += 1
        rule = "" if rewrite.rule_text is None else f"`{rewrite.rule_text}`"
        lines.append(f"| {rewrite.edge_id} | {rule} | {route_text} | {verdict} | {rewrite.reasoning} |")
    share = preserving / len(REWRITES)
    lines += [
        "",
        f"Expressiveness coverage: {preserving} of {len(REWRITES)} corpus edges ({share:.0%}) have "
        f"a rewrite that "
        "preserves meaning.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    """Write the rewrites' results file and print it."""
    text = results()
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
