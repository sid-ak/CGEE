# Data

Records produced by runs. Every record in this folder, pilot runs included, is raw: an append-only JSON Lines file that is never edited. Cleaning and aggregation happen in derived files under `analysis/`, so that every reported number can be traced back to the replays that produced it.

| Folder | Contents |
| --- | --- |
| `raw/calibration/` | Control-edge sweep and single-shot baseline replays |
| `pilot/` | Pilot runs on a subset of edges, used to check the metrics and the protocol |
| `raw/final/` | Final runs of all three policies, 30 replays per edge |
| `smoke/` | Replays of the provisional smoke-test edge, which check the serving setup and the replay runner |

Every record follows the decision-record schema in `schemas/`.

A run file exists only for a completed run. The replay runner writes its file after every replay has succeeded, so a run that fails, because the server cannot be reached or the model answers something other than yes or no, leaves no file behind.
