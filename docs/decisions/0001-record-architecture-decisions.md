# 0001. Record Architecture Decisions

- Status: Accepted
- Date: 2026-12-03
- Task: T04 (#11)

## Context

The project makes design choices whose reasons the final report has to explain: the serving environment, the model, the schemas, the gating basis and the thresholds. Several task issues already ask for a short decision note (T05, #12 and T12, #19). Without one place for these reasons, they end up repeated across issue comments, weekly records and the report, in slightly different words, and it becomes unclear which version is current.

## Options considered

- Decision notes inside issue comments: no extra files, but the reasons stay outside the repository and are hard to cite from the report.
- Reasons written into the weekly records: already required, but a weekly record describes a week, so one decision would be spread over several records.
- Architecture decision records in `docs/decisions/`: one short file per decision, versioned with the code it explains.

## Decision

Significant decisions are recorded as architecture decision records in `docs/decisions/`, following the conventions in its README. A task's decision note is written as an ADR in the task's pull request.

## Consequences

- Each reason is stated once, and the report, the weekly records and the issues link to it.
- A changed decision leaves a visible trail, because the old record is superseded rather than edited.
- Each decision costs a short file. Routine choices that do not affect results or the report are not recorded.
