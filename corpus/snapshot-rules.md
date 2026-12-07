# Snapshot Rules

Each corpus condition and each negative control is paired with one frozen snapshot: the pipeline state the model judges the condition against. These rules fix how the snapshots and the questions are written. They are committed before any snapshot, and no snapshot is sent to the model before the corpus is frozen.

## What a Snapshot Is

A snapshot is the text the deciding node would read at that point of its pipeline:

- The files and command outputs its prompt names, such as a task file, a diff, a test log or another node's report.
- Each file under a header line `--- path ---`, and each command as a transcript starting with `$ command`.
- From a seeded project: invented names, code and data, written for the snapshot. Nothing is copied from a proprietary or third-party codebase.
- Placeholders in the prompt, such as `$goal` or `{{setup.stdout}}`, are given concrete values in the snapshot, never in the condition.
- At most 3,000 characters, so the edge, the question and a reasoning answer fit the serving limits with room to spare.

## Corpus Snapshots

A corpus snapshot shows a state in which the condition is genuinely in question: it holds real evidence for both answers, as a mid-pipeline state often does. A snapshot that settles the condition would measure only the serving stack's noise, which the negative controls already measure, and the study's primary case is a judgment that is in question.

Each corpus edge records:

- The author's answer: `in question`.
- A note naming the evidence on each side.

The snapshot is written from the condition and its source prompt alone. It is not tuned on any model output, and it is not revised after any run. A snapshot that later turns out to settle the condition is reported as it is.

## Negative Controls

The negative controls are real predicate-like conditions from the harvest, so that they share the corpus's sources and wording style:

1. The pool is every predicate-like condition whose decisive text is quoted in the [classification](classification.json).
2. Six are drawn with the corpus's draw, `random.Random(0)`, one from each source first.
3. In the drawn order, sorted by identifier, the intended answers alternate yes and no, starting with yes.

A control snapshot settles its condition: the decisive text's test is visibly met or visibly failed. Each control records its intended answer and a note on the evidence that settles it.

## Positive Control

The positive control is the pilot edge build-warnings, [`pilot/moderate-build-warnings.json`](pilot/moderate-build-warnings.json), unchanged. It flips at a known rate under the constant load ([ADR 0007](../docs/decisions/0007-evaluation-serving-condition.md)) and stays outside the corpus.

## Questions

The model is asked whether the condition holds for the snapshot. Each condition is the declarative form of the decisive text for the yes route, as the [Selection Criteria](selection-criteria.md) state:

- It keeps the source's words, changing only their grammatical form.
- It names the thing judged where the decisive text leaves it to the surrounding prompt.
- The verbatim decisive text and the yes route stay in the edge file beside it.

## Freezing

Every edge file is validated against the corpus edge schema, and the SHA-256 of each snapshot and of each whole edge file is recorded in [`manifest.json`](manifest.json), with one hash over all of them, so the question asked is frozen with the snapshot. `uv run python -m cgee.corpus --check` fails if any edge file differs from the manifest, so a changed snapshot cannot go unnoticed.
