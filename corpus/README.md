# Edge corpus

The frozen inputs to every run:

- 8–12 real edge conditions taken from public Attractor-style specifications, each with its source (T07, #14).
- For each edge, a serialized snapshot of the upstream pipeline state and a content hash of that snapshot (T08, #15).
- The control edges: unambiguous edges used to measure the serving stack's noise floor (T08, #15).
- Typed-predicate rewrites, each with a verdict on whether it preserves the condition's meaning and the reasoning behind it (T18, #25).

The corpus is hashed and versioned before any run, and does not change once runs start.
