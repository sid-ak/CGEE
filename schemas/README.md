# Schemas

Machine-checkable definitions of the data the system reads and writes:

| File | Format | Defined by |
| --- | --- | --- |
| `decision_record.schema.json` | One line of the append-only JSON Lines trace, written for every routing decision | `DecisionRecord` in `src/cgee/schemas.py` |
| `gate_config.schema.json` | The gate settings that calibration fits and the runtime gate reads | `GateConfig` in `src/cgee/schemas.py` |

The Pydantic models are the source. The JSON Schema files are exported from them with `uv run python -m cgee.export_schemas` and are never edited by hand, and a test fails when they fall out of date. JSON Schema checks each field's type and range. The rules that tie fields together, such as a resampled decision carrying its votes, are checked by the Pydantic models only, so the analysis loads records through them.

`examples/` holds hand-written examples used by the tests: one decision record for each gate branch, and one gate configuration. They are illustrations, not run data, and the gate configuration's values are not fitted.

The design and its reasons are in [ADR 0003](../docs/decisions/0003-decision-record-and-gate-config-schemas.md). Written in T03 (#10).
