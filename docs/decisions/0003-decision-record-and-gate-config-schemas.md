# 0003. Decision record and gate configuration schemas

- Status: Accepted
- Date: 2026-12-03
- Task: T03 (#10)

## Context

Every run of the study writes one decision record per routing decision (FR5), and the analysis computes every metric from those records. Calibration writes a gate configuration (FR9), and the gate reads it (FR2–FR4). Both formats have to stay identical across all three policies and every run, or the policies cannot be compared, and every record has to be attributable to its model, serving setup and input (QR4). The proposal lists the record's fields but not its exact shape or the rules between fields.

## Options considered

How the schemas are defined:

- Hand-written JSON Schema files, with Python code that builds records separately: any tool can read the files, but the code and the files can drift apart.
- Pydantic models as the single source, with JSON Schema exported from them: the code validates each record as it is created, and a test fails when the exported files no longer match.

How the three policies are recorded:

- A separate record type per policy: each type is simpler, but the analysis has to read three shapes.
- One record type for all policies, with a gate branch field naming the path each decision took, and rules that say which fields each branch fills in.

## Decision

- The Pydantic models in `src/cgee/schemas.py` define both formats. `schemas/*.schema.json` is exported from them and never edited by hand.
- One decision record type serves all policies. Its `gate_branch` field takes one of six values:
  - `single_shot`: P1, or a P3 edge with no typed-predicate rewrite.
  - `accepted`: P2, outside the band.
  - `settled`: P2, inside the band, with the vote reaching the margin.
  - `escalated_predicate`: P2, unsettled vote, decided by the typed predicate.
  - `escalated_human`: P2, unsettled vote, no typed predicate.
  - `predicate`: P3, decided by the typed predicate with no model call.
- The routing decision is a boolean: true when the condition holds.
- The first model call has its own fields (`first_decision`, `first_probability`), separate from `votes`, as the [FR3 clarification](../requirements.md#changes-from-the-research-proposal) requires.
- Human escalation during replays follows the [FR4 change](../requirements.md#changes-from-the-research-proposal), so that one escalation does not stop the experiment. In production use the pipeline would stop at that transition.
- Rules that tie fields together are checked by the Pydantic model only. Examples:
  - A resampled decision carries its votes.
  - The call count equals the first call plus the votes.
  - A settled decision matches the majority.

  JSON Schema checks each field's type and range.
- Each format carries `schema_version: 1`. A change to a format makes a new version rather than editing this one.

## Consequences

- A malformed record or configuration is rejected when it is created, so the raw data stays comparable across policies and runs.
- A tool that uses only the JSON Schema files checks the shape of a record but not the cross-field rules. The analysis therefore loads records through the Pydantic models.
- Only the first call's probability is stored. The resampled calls contribute their vote, not their probabilities. If the analysis needs per-resample probabilities, that is schema version 2.
- Open question for calibration (T10, #17 and T12, #19): T05 showed that with temperature 0 and a pinned batch size, repeated identical requests return identical results. Resampling at temperature 0 would then never split a vote, so the resampled evaluations will have to sample at a temperature above 0. The record stores one `temperature` per decision. If the first call and the resamples use different temperatures, the record needs a second temperature field, which is schema version 2.
