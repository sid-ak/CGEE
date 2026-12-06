# Edge Corpus

The frozen inputs to every run:

- 8–12 real edge conditions taken from public Attractor-style specifications, each with its source.
- For each edge, a serialized snapshot of the upstream pipeline state and a content hash of that snapshot.
- The control edges: unambiguous edges used to measure the serving stack's noise floor.
- Typed-predicate rewrites, each with a verdict on whether it preserves the condition's meaning and the reasoning behind it.

The corpus is hashed and versioned before any run, and does not change once runs start.

`smoke/` holds one provisional edge used to check the serving setup and the replay runner end to end. It is not part of the study corpus. An edge file is JSON with three fields: `edge_id`, `condition` (the natural-language condition) and `snapshot` (the frozen pipeline state, as text). The snapshot hash in each decision record is the SHA-256 of `snapshot`.

`pilot/` holds the candidate edges of the reproduction pilot. They are provisional, are not part of the study corpus, and never enter it, because they are chosen by the model's probability of "yes". Their files add two fields: `intended_closeness`, the closeness class each was written for, and `source`. One question comes from the Attractor specification, the review gate's Approve and Fix choice, and is therefore left out of the corpus. The smoke-test edge also takes part in the pilot, from `smoke/`. The plan is [Experiment 1](../docs/experiments/01-reproduction-pilot.md).
