# Data

Records produced by runs. Every record in this folder, pilot runs included, is raw: an append-only JSON Lines file that is never edited. Cleaning and aggregation happen in derived files under `analysis/`, so that every reported number can be traced back to the replays that produced it.

| Folder | Contents | Written by |
| --- | --- | --- |
| `raw/calibration/` | Control-edge sweep and single-shot baseline replays | T11 (#18) |
| `pilot/` | Pilot runs on a subset of edges, used to check the metrics and the protocol | T15 (#22) |
| `raw/final/` | Final runs of all three policies, 30 replays per edge | T23 (#30) |

Every record follows the decision-record schema in `schemas/`.
