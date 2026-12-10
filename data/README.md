# Data

Records produced by runs. Every record in this folder, pilot runs included, is raw: an append-only JSON Lines file that is never edited. The exceptions are `factories/`, which describes the UI's factories, and `sample/`, which holds hand-written data rather than run output. Cleaning and aggregation happen in derived files under `analysis/`, so that every reported number can be traced back to the replays that produced it.

| Folder | Contents |
| --- | --- |
| `raw/calibration/` | Calibration replays from `cgee.study`: every corpus edge and control under the single-shot policy, on the busy server under the constant load and on the pinned server, one records file per stage of a cell, each record a version 2 decision record |
| `pilot/` | Reproduction pilot runs, one records file per cell, and `pilot/screening/` for the calls that placed each pilot edge in its closeness class |
| `pilot_varied/` | The varied-load follow-up to the pilot, one records file per cell |
| `pilot_high/` | The high-load run of one pilot edge, one records file per cell, each record with a timeline of its answer |
| `pilot_constant/` | The constant-load run of the same edge, in the same layout as `pilot_high/` |
| `pilot_reasoning/` | Reasoning answers of review-approve and build-warnings under the high and constant loads, one records file per stage of a cell, each record with the 5 most likely tokens at every answer token |
| `pilot_verdict_first/` | Build-warnings answered verdict first under the constant load, with its quiet-server first call in `first_call/` |
| `raw/final/` | Final runs of the policies, at the replay counts of the [evaluation protocol](../docs/protocol_v1.md) |
| `smoke/` | Replays of the provisional smoke-test edge, which check the serving setup and the replay runner |
| `run_log.jsonl` | The run log: every run attempted, completed or failed |
| `factories/` | The UI's factories: an `index.json` listing them, a `policies.json` describing each policy once for all of them, and per factory a manifest and its DOT pipeline. `cgee.exporter` turns them, with the edges, records and gate configs they name, into the UI's data |
| `sample/` | Illustrative data for the UI, per sample factory: edge files, decision records and the gate config they name, such as `sample/hexfall/`. It is not run output, may be edited, no analysis reads it, and the run log does not list it |

Pilot records files follow the pilot record schema in `schemas/`, every other records file follows the decision-record schema there, and the run log follows the run log entry schema.

Every records file is a complete run, and every attempt, including one that failed and wrote no records, is in `run_log.jsonl`. What the run log records, and why, is in [ADR 0005](../docs/decisions/0005-run-log.md).
