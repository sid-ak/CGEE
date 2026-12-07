# Schemas

Machine-checkable definitions of the data the system reads and writes:

| File | Format | Defined by |
| --- | --- | --- |
| `decision_record.schema.json` | One line of the append-only JSON Lines trace, written for every routing decision. Version 2, written by the study, adds the load, the answer format and every model call with its full answer, timeline and most likely tokens | `DecisionRecord` and `ModelCall` in `src/cgee/schemas.py` |
| `gate_config.schema.json` | The gate settings that calibration fits and the runtime gate reads | `GateConfig` in `src/cgee/schemas.py` |
| `run_log_entry.schema.json` | One line of the append-only run log: a run starting or finishing | `RunLogEntry` (`RunStarted`, `RunFinished`) in `src/cgee/schemas.py` |
| `corpus_edge.schema.json` | One frozen edge of the study: a harvested condition, the question asked, and its snapshot, for the corpus and the negative controls | `CorpusEdge` in `src/cgee/schemas.py` |
| `pilot_record.schema.json` | One replay of the reproduction pilot, with its load, answer format and full answer, under the high and constant loads a timeline of the answer, and when kept the most likely tokens at every answer token | `PilotRecord` in `src/cgee/schemas.py` |

The Pydantic models are the source. The JSON Schema files are exported from them with `uv run python -m cgee.export_schemas` and are never edited by hand, and a test fails when they fall out of date. What each form checks is set out in ADR 0003, linked below.

`examples/` holds hand-written examples used by the tests: one decision record for each gate branch, and one gate configuration. They are illustrations, not run data, and the gate configuration's values are not fitted.

The design and its reasons are in [ADR 0003](../docs/decisions/0003-decision-record-and-gate-config-schemas.md), for the run log in [ADR 0005](../docs/decisions/0005-run-log.md), and for pilot records in [Experiment 1](../docs/experiments/01-reproduction-pilot.md), with the timeline added by [Experiment 3](../docs/experiments/03-high-load.md) and extended to the constant load by [Experiment 4](../docs/experiments/04-constant-load.md), and the token alternatives by [Experiment 5](../docs/experiments/05-reasoning-under-load.md).
