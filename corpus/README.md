# Edge Corpus

The frozen inputs to every run:

- 8–12 real edge conditions taken from public Attractor-style specifications, each with its source.
- For each edge, a serialized snapshot of the upstream pipeline state and a content hash of that snapshot.
- The control edges: unambiguous edges used to measure the serving stack's noise floor.
- Typed-predicate rewrites, each with a verdict on whether it preserves the condition's meaning and the reasoning behind it.

The corpus is hashed and versioned before any run, and does not change once runs start.
