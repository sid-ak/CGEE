# Experiment 9: What Makes a Condition Flip

- Task: confidence gate, before T13 (#20)
- Plan: registered in this page's commit, before any call on its edges.
- Results: not yet run. Records go to `data/raw/boundary/`.

## Results

Not yet run.

## Plan

### Context

Two edges flip on the busy server: build-warnings, about 20% of the time, and boundary-drift-detected from [Experiment 8](08-boundary-set.md), 14%. Every other edge tested held one verdict. Both flipping edges share one shape:

- The snapshot holds a single borderline item: warnings in a successful build, one undocumented field.
- The condition's key word does not settle whether that item counts: "clean", "drift".

In Experiment 8, two nudges crossed their condition's boundary outright, from no to yes in every replay. The boundary is narrow, so a nudge has to land close to it.

### Hypothesis

A condition flips when its snapshot holds exactly one borderline item that the condition's key word leaves unsettled. If so, CGEE's gate is needed where a pipeline's condition uses an undefined word, such as "clean", "good" or "drift", over evidence with a single marginal item. A condition whose evidence has several items, or none, is settled.

### Decision

Three edges, made by `scripts/boundary_edges.py` into `corpus/boundary/`:

| Edge | The snapshot |
|---|---|
| boundary-copywriting-standards-claim-removed | Halfway between Experiment 8's two copywriting snapshots: only the unshown claim removed |
| boundary-game-logic-coverage-win-check-35 | Halfway between Experiment 8's two coverage snapshots: the win check 35% covered |
| boundary-drift-detected-xlsx-only | A sibling of the flipping drift edge, whose single item is a different one: an XLSX format behind a flag that is off by default |

Runs: the busy arm as in Experiment 8, 10 reasoning replays per edge under the constant load, then 40 more for each edge whose first 10 hold a minority answer. No pinned arm.

Readings:

1. The hypothesis is supported when the drift sibling flips, since its evidence has the same shape as the flipping edge with a different item.
2. The halfway edges show whether a narrower nudge lands on the boundary. A halfway edge that flips counts toward the 3 flipping edges Experiment 7's tests need.
3. If 3 or more of the 27 edges flip, the 18 calibrated edges, the 6 of Experiment 8 and these 3, Experiment 7's tests and Experiment 8's held-out check are run on all 27, with the split drawn over the 27 identifiers.

### Consequences

- If the hypothesis holds, the study can say which conditions need a gate, a finding for pipeline authors as much as for CGEE.
- If the sibling does not flip, the flip depends on the particular item, not the shape, and the hypothesis is dropped.
