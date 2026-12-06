# Schemas

Machine-checkable definitions of the data the system reads and writes:

| File | Format | Defined by |
| --- | --- | --- |
| `decision_record.schema.json` | One line of the append-only JSON Lines trace, written for every routing decision | `DecisionRecord` in `src/cgee/schemas.py` |
| `gate_config.schema.json` | The gate settings that calibration fits and the runtime gate reads | `GateConfig` in `src/cgee/schemas.py` |
| `run_log_entry.schema.json` | One line of the append-only run log: a run starting or finishing | `RunLogEntry` (`RunStarted`, `RunFinished`) in `src/cgee/schemas.py` |
| `pilot_record.schema.json` | One replay of the reproduction pilot, with its load, answer format and full answer, under the high and constant loads a timeline of the answer, and when kept the most likely tokens at every answer token | `PilotRecord` in `src/cgee/schemas.py` |

The Pydantic models are the source. The JSON Schema files are exported from them with `uv run python -m cgee.export_schemas` and are never edited by hand, and a test fails when they fall out of date. What each form checks is set out in ADR 0003, linked below.

`examples/` holds hand-written examples used by the tests: one decision record for each gate branch, and one gate configuration. They are illustrations, not run data, and the gate configuration's values are not fitted.

The design and its reasons are in [ADR 0003](../docs/decisions/0003-decision-record-and-gate-config-schemas.md), for the run log in [ADR 0005](../docs/decisions/0005-run-log.md), and for pilot records in [ADR 0006](../docs/decisions/0006-reproduction-pilot.md), with the timeline added by [ADR 0008](../docs/decisions/0008-high-load-pilot.md) and extended to the constant load by [ADR 0009](../docs/decisions/0009-constant-load-pilot.md), and the token alternatives by [ADR 0010](../docs/decisions/0010-reasoning-under-load-pilot.md).
