# Functional requirements

The functional requirements FR1–FR9, frozen in T03 (#10). FR1–FR5 describe the runtime gate, which wraps every edge decision. FR6–FR9 describe calibration, which runs offline once per model and serving configuration and produces the gate configuration that the runtime gate reads.

The data the requirements produce and consume is defined by the schemas in [`schemas/`](../schemas/). The reasons behind the schema design and the clarifications below are in [ADR 0003](decisions/0003-decision-record-and-gate-config-schemas.md).

## Runtime gate

| ID | Requirement | Component |
| --- | --- | --- |
| FR1 | Evaluate each edge condition with a single model call and capture the routing decision and the deciding-token probability p from that call. | R1 single evaluation |
| FR2 | Compare p with the calibrated uncertainty band and accept the decision without further calls when p lies outside the band. | R2 confidence gate |
| FR3 | For decisions inside the band, re-evaluate the condition k times against the identical frozen state and resolve by majority. | R3 bounded resampler |
| FR4 | When the vote does not reach the calibrated margin, escalate to a typed state predicate where one exists, otherwise halt for human review. | R4 escalation handler |
| FR5 | Write one schema-stable record per transition, including accepted decisions that were not resampled. | R5 trace log |

## Calibration

| ID | Requirement | Component |
| --- | --- | --- |
| FR6 | Assemble a corpus of 8–12 real edge conditions, each paired with a frozen upstream state snapshot and a content hash. | C1 edge corpus |
| FR7 | Replay each edge and snapshot pair N = 30 times under a pinned serving configuration. | C2 replay runner |
| FR8 | Replay unambiguous control edges across a sweep of batch sizes to measure the serving-stack noise floor. | C3 noise floor |
| FR9 | Fit the band boundaries, the resample count k and the settlement margin above the measured noise floor, and emit them as a gate configuration. | C4 threshold fitting |

## Related requirements

Two non-functional requirements from the research proposal constrain the schemas directly:

- QR4: every decision is attributable. Raw traces are immutable and carry the model version, the serving configuration and the snapshot hash.
- DR2: decision records are written to append-only JSON Lines files.

## Changes from the research proposal

The requirements keep the proposal's wording, with these changes:

- FR4: "halt the run for human review" became "halt for human review". During evaluation runs, a decision escalated to a person is recorded with no routing decision, and the replay series continues.
- FR5: one record is written per transition per replay, for all three policies, in the same schema. The proposal states this in its evaluation design (ER1) rather than in FR5.
- FR7: N is fixed at 30, the replay count in the evaluation design.
- FR3, clarified rather than changed: the vote is taken over the k resampled evaluations, and the first evaluation is recorded separately. The settlement margin is a count of votes.
