# Corpus Selection Criteria

The study corpus holds 8–12 real edge conditions from public Attractor-style pipelines. These criteria fix where conditions are looked for, which ones count as natural-language judgments, and how the corpus is drawn from them. They are committed before the inventory, so the inventory can be checked against them.

They were written after surveying which public sources exist and how their pipelines route, and before any routing point was classified or any condition was selected. No corpus condition has been sent to the model, and selection does not depend on any model output, so the corpus cannot be chosen for how the model behaves on it. That is the reason the pilot edges are kept out ([Experiment 1](../docs/experiments/01-reproduction-pilot.md)).

## Sampling Frame

Conditions are looked for in:

- The Attractor specification ([strongdm/attractor](https://github.com/strongdm/attractor)), and the copy of it synced into the benchmark repository ([strongdm/attractorbench](https://github.com/strongdm/attractorbench)).
- The example edges on the [Attractor product page](https://factory.strongdm.ai/products/attractor).
- The community implementations the product page lists.
- Public GitHub repositories, found by a repository search for "attractor", whose description or README states that they implement StrongDM's Attractor specification or were built with reference to it.

## Sources Kept

A repository in the frame is kept as a source when:

- It carries an open-source license, such as MIT or Apache-2.0, read from its license file. A copy of each source file is kept in [`sources/`](sources/README.md) and its conditions are quoted word for word, which needs the right to copy them. Repositories with no license are listed with that reason and not used.
- It contains at least one pipeline graph.

Each kept repository is pinned to one commit. The files read are:

- Pipeline graphs: `.dot` and `.gv` files, and the DOT blocks in the specification's Markdown.
- The prompt files those graphs reference with `@path`.

Left out, because none of them is a pipeline anyone runs:

- Tests, test fixtures and conformance suites, which exercise a parser or an engine.
- Templates whose nodes are placeholders with no prompt.
- Drawings in DOT that are not pipelines, such as a map of an app's screens.

## Routing Points

A routing point is a node with two or more outgoing edges that carry a condition or a label. The node whose output chooses the edge is its deciding node:

- Usually the node itself.
- For a diamond with no prompt and a single predecessor, the predecessor, because the diamond routes on that node's outcome.

Every routing point is recorded with how its route is chosen:

- Person: a human gate, a hexagon node or a `wait.human` handler.
- Tool: the deciding node is a tool or another non-model handler, such as a parallelogram or a node with a `tool_command`.
- State: the engine evaluates a condition on values the deciding node does not set, such as a retry counter, a value an earlier node wrote, or a `conditional` handler's own condition.
- Model: a model's output chooses the route, through its status, its preferred label or a context value its prompt tells it to set.

## Classes of Model-Decided Conditions

Each model-decided routing point is read by hand and given one class:

- Judgment: deciding requires weighing the pipeline state against a natural-language criterion that no command settles, such as "if everything looks good".
- Predicate-like: the decision rests on a fact a typed check could test, such as an exit code, tests passing, a count, a comparison, a value present in some output, or a fixed rule for merging other verdicts, such as "all must PASS" or a majority vote.
- Out of scope: a judgment over content that is not software work, such as an image or a poem.
- Unstated: the prompt states no condition for its routes, so the model's own sense of whether its task went well chooses.

The decisive text is the sentence that states when a route is taken. The class follows what that route rests on: the facts the decisive text refers to, and how the prompt tells the model to establish them. Two cases are settled in advance:

- A checklist read by a model is predicate-like when the decisive text reduces it to every listed check passing and the checks are commands or their results.
- A node that merges other verdicts is predicate-like when it is given a merge rule, and a judgment when it is only told to reach or synthesize a verdict.

Routing points in the same repository whose prompts state the same criterion, apart from the files or targets they name, are one condition, such as one template instantiated for several targets or one graph copied into several files. A condition is in scope when it judges software work: code, tests, builds, specifications, plans, documentation or reviews of them.

The share of model-decided conditions that are predicate-like is a finding of the harvest, and bears on the predicate-hardened policy (P3) and expressiveness coverage.

## Corpus Inclusion

A condition is a corpus candidate when:

- It is a judgment and in scope.
- It is not a pilot edge. The pilot's review-approve edge is a human gate and the build-warnings edge is seeded, so neither is harvested.

Each candidate is asked as a yes-or-no question. Yes is the route its decisive text states the condition for, and where the text states conditions for more than one route, the first route it names. Every other route is no.

The corpus takes every candidate when there are 12 or fewer. When there are more, 12 are drawn with Python's `random.Random(0)`, so that no source dominates:

1. Sources are taken in alphabetical order, and one candidate is drawn from each, from its candidates in order of their identifiers.
2. The remaining places are filled by a draw from all remaining candidates, in order of their identifiers, with the same generator.

When there are fewer than 8, the corpus is topped up with seeded scenarios built from patterns in the sources, labeled as synthetic. Each is written and frozen before any model call on it, with the author's intended answer: clear yes, clear no or ambiguous.

## Recorded for Every Routing Point

The inventory records, for every routing point:

- Its source repository, commit, file and line.
- Its node, its deciding node and its edges with their conditions and labels.
- How its route is chosen, and for a model-decided point its class and decisive text, word for word.

## Condition Wording

The corpus asks the model whether a condition holds for a pipeline state. When the snapshots are built, each selected condition is stated as the declarative form of its decisive text, keeping the source's words and naming the thing judged where the decisive text leaves it to the surrounding prompt. The verbatim decisive text stays beside the statement. Both are written before any model call on the edge.
