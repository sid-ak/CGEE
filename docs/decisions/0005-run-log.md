# 0005. Run Log: Every Attempted Run, With Its Code Version

- Status: Accepted
- Date: 2026-12-05
- Task: none

## Context

The replay runner writes a run's decision records only after every replay has succeeded, so a records file in `data/` is always a complete run. A run that fails, because the server cannot be reached or the model answers something other than yes or no, therefore leaves nothing behind: no records, and no sign that the run was attempted or why it stopped. The study promises that nothing is discarded quietly, so a failed attempt has to be visible.

Two further gaps: the decision records name the model and serving settings but not the version of the code that produced them, and the research proposal plans a result log that links each run to its configuration tag (Section 5.11).

## Options considered

How a failed run is made visible:

- Write records as each replay finishes, and keep a failed run's partial file in `data/`: no collected record is lost, but `data/` then holds incomplete runs, and the analysis needs another source to tell them apart.
- Keep writing records only for completed runs, and record every attempt in a separate append-only run log: every file in `data/` stays a complete run, and the log shows every attempt, how far it got and why it failed. A failed run's partial records are lost, which costs a rerun.

How a run's code version is recorded:

- Add it to every decision record: needs schema version 2 and repeats the same value in every line.
- Record it once per run, in the run log.

## Decision

Every run appends to `data/run_log.jsonl`. A started entry is written before the first model call, with the run ID, the edge and its snapshot hash, the replays requested, the output file, the serving manifest, the Git commit and whether any file outside `data/` differed from it. A finished entry is written when the run ends: completed with its output file, or failed with the number of replays collected and the error. A started entry with no finished entry marks a run that was killed. Records files are still written only for completed runs.

The entries are defined by `RunStarted` and `RunFinished` in `src/cgee/schemas.py`, exported as `schemas/run_log_entry.schema.json`. A run that predates the log gets entries marked as backfilled, with a note on where their values came from.

## Consequences

- The completed runs in the log are exactly the records files in `data/`, and a test checks this on the committed data.
- A failed run's partial records are not kept. With one-token answers, a run takes seconds to minutes, so a rerun is cheap. If runs become long and expensive, for example with reasoning before the answer, keeping partial records is worth revisiting.
- The modified flag ignores `data/`, because every run appends to it. A run marked as modified ran code that no commit holds exactly, so results meant for the report should come from runs on committed code.
- The run log is the starting point for the result log the proposal plans. Linking runs to milestone tags is left to that work.
