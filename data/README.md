# Data

Records produced by runs. Every record in this folder, pilot runs included, is raw: an append-only JSON Lines file that is never edited. Cleaning and aggregation happen in derived files under `analysis/`, so that every reported number can be traced back to the replays that produced it.

| Folder | Contents |
| --- | --- |
| `raw/calibration/` | Control-edge sweep and single-shot baseline replays |
| `pilot/` | Pilot runs on a subset of edges, used to check the metrics and the protocol |
| `raw/final/` | Final runs of all three policies, 30 replays per edge |
| `smoke/` | Replays of the provisional smoke-test edge, which check the serving setup and the replay runner |
| `run_log.jsonl` | One started and one finished entry for every run attempted, completed or failed, with the code version it ran under |

Every record follows the decision-record schema in `schemas/`.

Every records file is a complete run: the replay runner writes it only after every replay has succeeded. Every attempt, including a run that failed and so wrote no records, is in `run_log.jsonl`, with how many replays it collected and the error that stopped it. A started entry with no finished entry marks a run that was killed. The completed runs in the log are exactly the records files here, and a test checks this. The reasons are in [ADR 0005](../docs/decisions/0005-run-log.md).
