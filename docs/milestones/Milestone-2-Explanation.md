# Milestone 2: Frozen Edge Corpus

## Goal

The fixed inputs of every later run: real edge conditions harvested from public Attractor-style pipelines, each paired with a frozen pipeline state, plus control edges whose answers are known, all hashed before any study call. Alongside them, the decisions on what the study gates and how it serves the model, and the protocol that says how the data will be collected and analyzed. The milestone is met when the edges, their snapshots and the controls are hashed and committed, with every source documented.

## Outline

- [What Was](#what-was)
- [Overview](#overview)
- [Components](#components)
    - [Decisions First](#decisions-first)
    - [Selection Criteria](#selection-criteria)
    - [Sources](#sources)
    - [Harvest](#harvest)
    - [Inventory](#inventory)
    - [Snapshots and Controls](#snapshots-and-controls)
    - [Evaluation Protocol](#evaluation-protocol)
- [Learnings](#learnings)
- [Try It Out](#try-it-out)
- [What's Next?](#whats-next)

## What Was

At the end of [Milestone 1.5](Milestone-1.5-Explanation.md) the project had:

- A pinned model server, and a temporary one that batches up to 16 requests.
- Six experiments, with outcome B: decisions flip on a busy server, and the first answer's confidence does not predict which ones.
- A finding about where flips come from: tokens in the middle of a reasoning answer whose two most likely choices are tied or nearly tied, which batching noise tips one way or the other.
- A second kind of nondeterminism: the answer format changes the verdict.

The proposal's gate, which reads the confidence of the deciding token, could not be built as written. The proposal's serving condition, a pinned server, produced no flips to gate. Both had to be decided before a corpus could be chosen and a protocol written.

## Overview

Milestone 2 settles the study's design and fixes its inputs:

- Two decision records choose the gated policies and the serving condition.
- Selection criteria, committed before the inventory, say where conditions are looked for, how each is classified, and how the corpus is drawn.
- Copies of 15 openly licensed sources are kept, pinned to commits.
- A harvester parses every pipeline graph in them, finds 286 routing points, and checks a hand classification of the 179 that a model decides.
- The corpus, 12 real judgment conditions, is drawn by a seeded rule. Six negative controls are drawn the same way from the predicate-like conditions.
- Each edge is given a frozen snapshot, and every snapshot and edge file is hashed in a manifest, tagged `corpus-v1`.
- Evaluation protocol v1 sets the procedure, replay counts, metrics and draft analysis rules.

The harvest also measured a claim the proposal assumed: of the 144 conditions a model decides in these pipelines, 101 (70%) are predicate-like checks, such as tests passing or an exit code of 0, and 35 (24%) are natural-language judgments.

The part of the architecture this milestone builds is outlined in red:

![Milestone 2 in the architecture: the edge corpus](../assets/milestone-2.svg)

## Components

| Component | Role |
|---|---|
| [Decisions First](#decisions-first) | The gated policies and the serving condition, decided from the experiments |
| [Selection Criteria](#selection-criteria) | Where conditions come from, how they are classified, and how the corpus is drawn |
| [Sources](#sources) | Pinned copies of the public pipelines, and what was left out |
| [Harvest](#harvest) | Finds every routing point, checks the classification, draws the corpus |
| [Inventory](#inventory) | The counts, every model-decided condition, and the 12 drawn |
| [Snapshots and Controls](#snapshots-and-controls) | The frozen states, the controls, the schema and the manifest |
| [Evaluation Protocol](#evaluation-protocol) | How the data will be collected and analyzed |

### Decisions First

#### Gate Mechanism ([ADR 0006](../decisions/0006-gate-mechanism.md))

The study runs both gated policies beside single-shot evaluation (P1) and the predicate-hardened policy (P3):

- P2, instability-gated: an edge that flipped often in calibration gets k more answers and a majority vote, and escalates when the vote does not settle. This is the fallback the proposal planned for outcome B.
- P4, fragility-gated: from one answer, the gate branches at each near-tie before the verdict and asks whether the other token leads to the opposite verdict. It is developed on the pilot edges and judged on the corpus.

Each policy needs something of the serving stack, and the record states it as a precondition:

- P2 re-asks at temperature 0, so its votes differ only when the stack adds noise.
- P4 needs the most likely tokens at each step and a way to continue an answer from a given prefix.
- P4's near-tie gap is fitted for each model and stack.

#### Serving Condition ([ADR 0007](../decisions/0007-evaluation-serving-condition.md))

Every policy runs on the busy server under the constant load, 15 background requests always on it, in the reasoning format, with the 5 most likely tokens kept at every answer token. The pinned server runs beside it as a reference arm. The noise floor is the flip rate of the negative controls under the same load. Pinning and batch-invariant kernels are reference points for this stack, not the condition the gate is judged on, because the gate is meant for stacks outside the operator's control.

### Selection Criteria

#### Written First (`corpus/selection-criteria.md`)

The [criteria](../../corpus/selection-criteria.md) were committed before the inventory, so the corpus could be checked against them rather than chosen around them. Two clarifications followed before the inventory was committed, each in its own commit with its reason: which route counts as yes, when several routing points are one condition, what is not a pipeline, and that a README can place a repository in the frame.

#### Frame and Sources

The frame is the Attractor specification, the benchmark's copy of it, the example edges on the Attractor product page, the community implementations the product page lists, and repositories a search found that state they implement or were built on the specification. A repository is kept only under an open-source license, because its files are copied and quoted.

#### Routing Points and Classes

A routing point is a node with two or more outgoing edges that carry a condition or a label. In these pipelines an edge's `condition` is an expression such as `outcome=success`. The judgment lives in the prompt of the node whose output that expression tests, so each routing point is recorded with its deciding node:

- Person: a human gate.
- Tool: a tool or another non-model handler decides.
- State: the engine evaluates values the deciding node does not set.
- Model: a model's output decides.

Each model-decided condition is then classed by hand:

- Judgment: deciding requires weighing the state against a criterion no command settles, such as "if everything looks good".
- Predicate-like: the decision rests on a fact a typed check could test.
- Out of scope: a judgment over content that is not software work, such as an image.
- Unstated: the prompt states no condition for its routes.

#### Drawing the Corpus

A judgment in scope is a candidate. With more than 12, the draw takes one candidate from each source, sources in alphabetical order ignoring case, then fills the remaining places from the rest, with Python's `random.Random(0)` throughout. Nothing in the draw depends on any model output, so the corpus cannot be chosen for how the model behaves on it.

> A seeded random draw is random in the sense that matters, because nobody picks which edges go
> in, and exactly repeatable, because the generator produces the same sequence for the same seed.
> Taking one candidate from each source first stops the largest source from filling the corpus.
>
> Further reading: [Python's `random` module](https://docs.python.org/3/library/random.html).

### Sources

#### Pinned Copies (`corpus/sources/`)

Each kept repository is copied under its owner and name, at the paths it has in the repository, with its license file, pinned to the commit in `sources.json`. The [sources README](../../corpus/sources/README.md) lists what was kept and every repository and file left out, with the reason:

- Five repositories with no license.
- Four with no pipeline graph.
- One listed on the product page that is not public.
- Two drawings in DOT that are not pipelines, and one template whose nodes have no prompts.

The product page has no license, so `product-page.json` keeps only its two example edges, quoted.

### Harvest

#### Parsing DOT (`src/cgee/harvest.py`)

Attractor pipelines are written in DOT, the language of the Graphviz graph tools. The harvester reads it with a small tokenizer and parser of its own:

- Comments are skipped.
- A chain `a -> b -> c [attributes]` gives one edge per arrow.
- Quoted strings lose their escapes and line continuations.
- A prompt given as `@path` is read from the file it names.
- In the specification's Markdown, every fenced block that holds a `digraph` is a graph, with its line numbers kept.

> DOT describes a graph as statements: `name [key="value"]` gives a node its attributes, and
> `from -> to [key="value"]` an edge. Attractor reads attributes such as `prompt`, `shape` and
> `condition` from it. A diamond with no prompt routes on the outcome of the node before it, so
> the harvester records that node as the deciding node.
>
> Further reading: [the DOT language](https://graphviz.org/doc/info/lang.html).

#### Checking the Classification (`check_classification`)

The hand classification lives in `corpus/classification.json`, one entry per condition, grouping the routing points it covers. The harvester refuses it unless:

- Every model-decided routing point is in exactly one entry.
- Every quoted decisive text appears word for word in the prompt of each of its points, white space aside.
- Every judgment names a yes route that is an edge of its first point.

#### The Draw (`select_corpus`, `alphabetical`)

The draw follows the criteria step by step, and `alphabetical` sorts with `key=str.lower`. A test runs the draw on candidates whose two orders give different corpora, so a return to a plain sort fails it.

### Inventory

#### Counts (`corpus/inventory.md`)

The [inventory](../../corpus/inventory.md) is generated, never edited by hand:

| How the route is chosen | Routing points |
|---|---|
| Person | 55 |
| Tool | 44 |
| State | 8 |
| Model | 179 |

| Class of model-decided condition | Conditions | Routing points |
|---|---|---|
| Judgment | 35 | 51 |
| Predicate-like | 101 | 118 |
| Out of scope | 5 | 7 |
| Unstated | 3 | 3 |

Of the 231 routing points not chosen by a person, 170 (74%) are decided by a tool, by earlier state or by a predicate-like condition. Edges in Attractor-style pipelines are mostly checks on state, not judgments, which bears on how much a gate can catch and on how much the predicate-hardened policy gives up.

#### The Corpus

The 12 drawn conditions come from all seven sources with judgments, among them a review consensus over critical checks, drift between documentation and code, "if everything looks good" after a review checklist, a semantic fidelity review of a port, and the product page's "copywriting standards have been met".

### Snapshots and Controls

#### Snapshot Rules (`corpus/snapshot-rules.md`)

The [rules](../../corpus/snapshot-rules.md) were committed before any snapshot:

- A snapshot is what the deciding node would read: the files and command outputs its prompt names, from a seeded project, at most 3,000 characters.
- A corpus snapshot leaves its condition in question, with real evidence for both answers. A snapshot that settled it would measure only serving noise, which the controls already measure.
- Each condition is the declarative form of its decisive text, in the source's words, with the decisive text kept beside it.

#### Controls

- Negative controls: six real predicate-like conditions, drawn with the same seeded rule from the 87 whose decisive text is quoted, each with a snapshot that settles it, three for yes and three for no.
- Positive control: the pilot edge build-warnings, unchanged, which flips at a known rate under the constant load. It stays outside the corpus.

#### Edge Schema and Manifest (`CorpusEdge`, `src/cgee/corpus.py`)

Each edge file follows the `CorpusEdge` schema: identifier, role, source routing point and link, decisive text, yes route, condition asked, snapshot, the author's answer and the evidence behind it. A corpus edge must be in question, and a control must settle its condition.

`cgee.corpus` checks that the edge files are exactly what the harvest drew, then writes [`corpus/manifest.json`](../../corpus/manifest.json): the SHA-256 of every snapshot and of every whole edge file, and one hash over all of them. `--check` and a test fail if any edge file changes, so a reworded question is caught as surely as a changed snapshot.

> A hash such as SHA-256 turns a file into a 64-character fingerprint. Any change to the file,
> one character or a reordered field, gives a different fingerprint, and two different files
> practically never share one. Recording the fingerprints is what lets a later run prove it used
> exactly the frozen inputs.
>
> Further reading: [cryptographic hash functions](https://en.wikipedia.org/wiki/Cryptographic_hash_function).

### Evaluation Protocol

[Protocol v1](../protocol_v1.md) applies the two decision records to the frozen corpus:

- What one transition is under each of the four policies, and that an escalation with no typed rule takes a route of its own, review, so a policy cannot look consistent by escalating.
- The procedure, each step with the task that owns it.
- Replay counts:
    - Calibration in two stages: 50, then 200 when a minority answer appears.
    - 50 per policy in the final runs.
    - The pinned arm's three reasoning answers and one verdict-first answer per edge.
- Every metric and ten draft analysis rules, which the pilot of the policies exercises and the study freeze fixes.

## Learnings

Eight problems surfaced while building this milestone. Each one changed the code, the data or a document.

1. The draw sorted sources by code point, which puts every capitalized name first, while the criteria say alphabetical order. Because a seeded generator's call order decides the draw, following the written rule changed 6 of the 12 conditions. The draw now sorts ignoring case, and a test fails on the old order.
2. The redraw changed the negative controls too, through the same order. Two controls had first been written from a preview of the draw taken before the pool's last change, and `cgee.corpus` refused them. Writing edge files from the check's own draw, not a preview, would have avoided both rewrites.
3. The manifest first hashed only the snapshots, so a reworded question would have passed the freeze check. It now hashes every whole edge file.
4. Only a few predicate-like conditions had their decisive text quoted, so the pool the controls are drawn from depended on which ones happened to be quoted. Every predicate-like condition that states its decisive text is now quoted, 87 of 101, before the draw.
5. Whether a condition is a judgment rests on what its route depends on, not on its wording. The criteria settle two cases in advance:
    - A review that merges other reviews by a stated rule is predicate-like.
    - The same review told only to reach a verdict is a judgment.
6. The documentation site is built from the repository root, so it tried to render the copied specification, whose links point to files not copied. The copies are excluded from the site.
7. The protocol first described the positive control as flipping 21.5% to 25.5% of the time. Those are minority shares; the protocol's flip rate counts pairs of replays that differ and would be higher. The figures are now labeled as what they are.
8. ADR 0007 first said that batch-invariant kernels on this stack would weaken the run-to-run claim. They remove flips on this stack only. The gate is meant for stacks outside the operator's control, so the kernels are a reference point.

## Try It Out

Run these from the repository root, with [uv](https://docs.astral.sh/uv/) installed. None needs the server.

1. Run the corpus tests:

    ```bash
    uv run pytest tests/test_harvest.py tests/test_corpus.py
    ```

    All pass. They cover DOT parsing, the deciding node, how each route is chosen, the classification check, the draw, the edge schema, the freeze check and the manifest.

2. Rerun the harvest and confirm nothing changes:

    ```bash
    uv run python -m cgee.harvest > /dev/null
    git diff --exit-code corpus/
    ```

    No diff: the inventory and the routing points come from the pinned sources and the classification.

3. Check the frozen corpus against its manifest:

    ```bash
    uv run python -m cgee.corpus --check
    ```

    `corpus/manifest.json matches all 19 edges; set 972e7105800aadff0633b5c8ce96f0734fe2bb7dbe8d5f2b0272bd11006469c9`.

4. Read the harvest's main finding:

    ```bash
    grep "model-decided conditions" corpus/inventory.md
    ```

    `- Of the 144 model-decided conditions, 101 are predicate-like (70%) and 35 are judgments (24%).`

5. Compare one corpus edge's question with its source's words:

    ```bash
    uv run python -c "
    import json
    edge = json.load(open('corpus/edges/corpus-drift-detected.json'))
    print(edge['decisive_text'])
    print(edge['condition'])
    print(edge['yes_route'])
    "
    ```

    The prompt's `Set context.drift_found to true if any drift detected, false otherwise.`, the question asked, `Drift is detected between the product docs, the architecture docs and the source code.`, and the yes route `context.drift_found=true`.

## What's Next?

Milestone 3 calibrates the gates on this corpus, under the serving condition of ADR 0007:

- A study runner for the busy and pinned arms, writing decision records that keep every model call in full.
- Calibration: every corpus edge and control under single-shot evaluation on the busy server, and the pinned reference arm. It answers whether the corpus edges flip at all above the noise floor.
- A prototype of the fragility gate on the pilot edges, which must reproduce build-warnings' known lock-in points.
- The gate configuration, fitted by rules committed before any calibration result and tagged before the final runs.
