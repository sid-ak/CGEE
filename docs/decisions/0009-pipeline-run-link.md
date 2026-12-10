# 0009. Pipeline Run Link on Decision Records

- Status: Accepted
- Date: 2026-12-10
- Task: none (UI prototype)

## Context

A pipeline run passes through several routing points, and a loop can bring it back to the same routing point more than once. The executor (`cgee.executor`) logs every routing decision as its own run, with its own `run_id`, as [ADR 0005](0005-run-log.md) sets out for the run log. Nothing in the decision records says which decisions were made in the same pass through the pipeline, or in what order.

Readers that replay whole pipeline runs need that link:

- The UI prototype draws a pipeline and plays its runs from recorded decisions.
- An analysis of how disagreement compounds across a pipeline would group decisions the same way.

Without a link, the decisions of one pass can only be matched up by their timestamps, which is a guess rather than a recorded fact.

## Options Considered

- Optional fields on the decision record, naming the pass and the decision's position in it. Each record describes itself, and readers need no second file. The record model and its exported JSON Schema change.
- A separate file per pass, listing the run IDs of its decisions in order. Decision records stay as they are, but readers have to join two kinds of file, and a pass file can drift from the records it lists.
- One `run_id` for the whole pass. The records then group themselves, but one run would hold several decisions, which changes what a run means in the run log.

## Decision

The decision record gains two optional fields, given together or not at all:

- `pipeline_run_id`: shared by every decision of one pass through a pipeline.
- `pipeline_step`: the decision's position in that pass, counted from 0.

The executor creates one pipeline run ID each time it walks a pipeline, and stamps it and the step on every record it writes. A record made outside a pipeline leaves both empty.

## Consequences

- Every existing record stays valid: both fields default to empty, and `schema_version` stays 2.
- A reader groups a pass by `pipeline_run_id` and orders it by `pipeline_step`. A loop shows as the same routing point appearing again later in the pass. A record without the fields is a pass of its own, which is correct for single-decision pipelines.
- The four records of the executor's dry run in `data/raw/dry_run/` predate the fields and stay unlinked, since raw records are never edited. Linked dry-run records need the executor to run again against the model server.
- If the run log ever needs to list passes as well as runs, a pass entry would build on the same ID.
