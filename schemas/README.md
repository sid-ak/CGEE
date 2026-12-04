# Schemas

Machine-checkable definitions of the data the system reads and writes:

| File | Format | Defined by |
| --- | --- | --- |
| `decision_record.schema.json` | One line of the append-only JSON Lines trace, written for every routing decision | `DecisionRecord` in `src/cgee/schemas.py` |
| `gate_config.schema.json` | The gate settings that calibration fits and the runtime gate reads | `GateConfig` in `src/cgee/schemas.py` |

The Pydantic models are the source. The JSON Schema files are exported from them with `uv run python -m cgee.export_schemas` and are never edited by hand, and a test fails when they fall out of date.

`examples/` holds hand-written examples used by the tests: one decision record for each gate branch, and one gate configuration. They are illustrations, not run data, and the gate configuration's values are not fitted.

The design and its reasons are in the [decision records](../docs/decisions/README.md).
