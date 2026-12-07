# Corpus Sources

Copies of the public pipeline files the edge corpus is harvested from, kept so that every quoted condition can be checked against its source and the harvest can be rerun. The rules that decide what is kept are in [Selection Criteria](../selection-criteria.md), and the routing points found in these files are in the [Corpus Inventory](../inventory.md).

## Layout

- Each repository is copied under `<owner>/<repository>/`, with its files at their paths in the repository, pinned to the commit in [`sources.json`](sources.json).
- Each copy includes the repository's license file.
- [`product-page.json`](product-page.json) quotes the two example edges on the [Attractor product page](https://factory.strongdm.ai/products/attractor). The page carries no license, so only these quotations are kept.

The files are copies and are never edited. A new commit of a source is a new copy and a new harvest.

## What Was Kept

- The Attractor specification, `attractor-spec.md`, from [strongdm/attractor](https://github.com/strongdm/attractor). Its pipelines are the DOT blocks in the Markdown.
- The copy of the specification in [strongdm/attractorbench](https://github.com/strongdm/attractorbench), `specs/attractor-spec.md`. The benchmark synced it from strongdm/attractor at commit `2f892ef`, which is older than the pinned specification. The benchmark has no other pipeline graph.
- From every other kept repository, its pipeline graphs and the prompt files they reference.

## What Was Left Out

Repositories in the frame that are not used:

| Repository | Reason |
| --- | --- |
| [amolstrongdm/attractor](https://github.com/amolstrongdm/attractor) | No license |
| [anishkny/attractor](https://github.com/anishkny/attractor) | No license |
| [bencivjan/attractor-scala](https://github.com/bencivjan/attractor-scala) | No license |
| [point-labs-dev/arc](https://github.com/point-labs-dev/arc) | No license |
| [samueljklee/attractor](https://github.com/samueljklee/attractor) | No license |
| [aliciapaz/attractor-rb](https://github.com/aliciapaz/attractor-rb) | No pipeline graph |
| [bborn/attractor-ruby](https://github.com/bborn/attractor-ruby) | No pipeline graph |
| [fabro-sh/fabro](https://github.com/fabro-sh/fabro) | No pipeline graph |
| [smartcomputer-ai/forge](https://github.com/smartcomputer-ai/forge) | No pipeline graph |
| DeepCreative/dark-factory | Listed on the product page, but the repository is not public |

Files in kept repositories that are not used:

- Tests, test fixtures and conformance suites, such as `conformance/` in TheFellow/fkyeah and `test/` in tgoodwin/tractor.
- `skills/create-dotfile/reference_template.dot` in danshapiro/kilroy: a template whose nodes are placeholders with no prompt.
- `demo/substack-spec-v01-ui.gv` in danshapiro/kilroy: a drawing of an app's screens, not a pipeline.
- `prompt-flow.dot` in johnnyhchen/soulcaster: a drawing of a prompting process, not a pipeline.

The search for further repositories also found [2389-research/dippin-lang](https://github.com/2389-research/dippin-lang). Neither its description nor its README states that it implements the Attractor specification, so it is outside the frame.

## Regenerating

From the repository root, `uv run python -m cgee.harvest` reads these copies and [`../classification.json`](../classification.json), and rewrites [`../routing_points.json`](../routing_points.json) and [`../inventory.md`](../inventory.md). It stops with a list of problems if a model-decided routing point is not classified, or if a quoted decisive text is not in its source.
