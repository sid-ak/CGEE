# Edge Corpus

The frozen inputs to every run:

- 8–12 real edge conditions taken from public Attractor-style specifications, each with its source.
- For each edge, a serialized snapshot of the upstream pipeline state and a content hash of that snapshot.
- The control edges: unambiguous edges used to measure the serving stack's noise floor.
- Typed-predicate rewrites, each with a verdict on whether it preserves the condition's meaning and the reasoning behind it.

The corpus is hashed and versioned before any run, and does not change once runs start.

## Harvest

The conditions come from a harvest of public Attractor-style pipelines:

- [Selection Criteria](selection-criteria.md): where conditions are looked for, how each routing point is classified, and how the corpus is drawn. Written before the inventory.
- [`sources/`](sources/README.md): pinned copies of every source file, with their licenses, and what was left out and why.
- [`classification.json`](classification.json): the hand classification of every model-decided routing point, each judgment with its decisive text quoted word for word and the route its yes answer takes.
- [`routing_points.json`](routing_points.json): every routing point the harvest found, with its deciding node, prompt and edges. Generated.
- [Corpus Inventory](inventory.md): the counts, every model-decided condition by class, and the 12 conditions drawn for the corpus. Generated.

`uv run python -m cgee.harvest` regenerates both generated files from the sources and the classification. It stops with a list of problems if a model-decided routing point is not classified, or if a quoted decisive text is not in its source.

## Frozen Edges

The edges every run uses, written by the [Snapshot Rules](snapshot-rules.md):

- [`edges/`](edges/): the 12 corpus edges, one file each, for the 12 conditions the harvest drew. Each snapshot leaves its condition in question.
- [`controls/`](controls/): the 6 negative controls, real predicate-like conditions drawn from the harvest, each with a snapshot that settles it, three for yes and three for no.
- The positive control, [`pilot/moderate-build-warnings.json`](pilot/moderate-build-warnings.json), unchanged.
- [`manifest.json`](manifest.json): the SHA-256 of every snapshot, and one hash over the whole set. Generated.

Each edge file follows the [corpus edge schema](../schemas/corpus_edge.schema.json). Beside the condition asked and its snapshot, it keeps the source's decisive text word for word, the route a yes answer takes, a link to the source, the author's answer and the evidence behind it.

`uv run python -m cgee.corpus` checks that the edge files are exactly what the harvest drew and writes the manifest. `uv run python -m cgee.corpus --check` writes nothing and fails if any snapshot differs from the manifest, and a test runs the same check, so a changed snapshot fails the build.

## Other Edges

`smoke/` holds one provisional edge used to check the serving setup and the replay runner end to end. It is not part of the study corpus. An edge file is JSON with three fields: `edge_id`, `condition` (the natural-language condition) and `snapshot` (the frozen pipeline state, as text). The snapshot hash in each decision record is the SHA-256 of `snapshot`.

`pilot/` holds the candidate edges of the reproduction pilot. They are provisional, are not part of the study corpus, and never enter it, because they are chosen by the model's probability of "yes". Their files add two fields: `intended_closeness`, the closeness class each was written for, and `source`. One question comes from the Attractor specification, the review gate's Approve and Fix choice, and is therefore left out of the corpus. The smoke-test edge also takes part in the pilot, from `smoke/`. The plan is [Experiment 1](../docs/experiments/01-reproduction-pilot.md).
