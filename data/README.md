# Data

Records produced by runs. Every record in this folder, pilot runs included, is raw: an append-only JSON Lines file that is never edited. Cleaning and aggregation happen in derived files under `analysis/`, so that every reported number can be traced back to the replays that produced it.

| Folder | Contents |
| --- | --- |
| `raw/calibration/` | Control-edge sweep and single-shot baseline replays |
| `pilot/` | Pilot runs on a subset of edges, used to check the metrics and the protocol |
| `raw/final/` | Final runs of all three policies, 30 replays per edge |
| `smoke/` | Replays of the provisional smoke-test edge, which check the serving setup and the replay runner |
| `run_log.jsonl` | The run log: every run attempted, completed or failed |

Every records file follows the decision-record schema in `schemas/`, and the run log follows the run log entry schema there.

Every records file is a complete run, and every attempt, including one that failed and wrote no records, is in `run_log.jsonl`. What the run log records, and why, is in [ADR 0005](../docs/decisions/0005-run-log.md).
