# CGEE: Confidence-Gated Edge Evaluation

Measuring and reducing run-to-run routing divergence in Attractor-style coding pipelines.

The documentation is published at [sid-ak.github.io/CGEE](https://sid-ak.github.io/CGEE/).

## Overview

In an Attractor-style pipeline, a language model chooses the next stage by judging edge conditions written in natural language. The same condition, given the same input, can be judged differently from one run to the next, and the divergence goes unrecorded.

The study measures how often such decisions change from one run to the next on a busy model server, and tests three ways of gating them ([ADR 0006](docs/decisions/0006-gate-mechanism.md), [ADR 0008](docs/decisions/0008-confidence-gated-policy.md)). It compares five routing policies on a frozen corpus of 12 real edge conditions harvested from public Attractor-style pipelines ([Corpus Inventory](corpus/inventory.md)), under the serving condition of [ADR 0007](docs/decisions/0007-evaluation-serving-condition.md):

- P1: single-shot evaluation.
- P2: instability-gated evaluation, which resamples the edges whose decisions changed in calibration.
- P3: predicate-hardened evaluation, with each condition rewritten as a typed predicate.
- P4: fragility-gated evaluation, which checks whether a near-tie in an answer leads to the opposite verdict.
- P5: confidence-gated evaluation, which resamples an answer whose verdict is less than 99.75% likely.

The procedure, replay counts and metrics are in the [evaluation protocol](docs/protocol_v1.md). The measured constructs are repeatability, cost and expressiveness. Decision correctness is out of scope.

## Planning

The plan lives in this repository's [GitHub issues](https://github.com/sid-ak/CGEE/issues), as a milestone → task hierarchy:

- Milestones M1–M7 are parent issues, and each GitHub milestone carries the due date.
- Tasks T01–T31 are sub-issues of the milestone they gate and use GitHub's Task issue type.
- Weekly records W01–W13 are standalone Task issues. T30 (weekly records) is marked as blocked by all thirteen.
- Each task has one `component:` label naming the part of the system it builds.
- Risks, completion criteria and expected contributions are not separate issues:
  - Each milestone issue lists the risks that trigger in its window, the completion criteria it satisfies, and the contributions it provides evidence for.
  - Each task issue lists the risks that threaten it.
  - A risk that fires gets the `risk triggered` label.

## Repository layout

| Path | Contents |
| --- | --- |
| [`src/cgee/`](https://github.com/sid-ak/CGEE/tree/main/src/cgee) | The Python package: the schema models, the server client, the log-probability probe and the replay runner, the runtime gate and calibration harness, and the exporter that turns factories into the UI's data |
| [`tests/`](https://github.com/sid-ak/CGEE/tree/main/tests) | Tests for the Python package |
| [`schemas/`](schemas/) | JSON Schema exported from the models, and example records |
| [`configs/`](configs/) | Serving environment manifest and fitted gate configurations |
| [`corpus/`](corpus/) | Frozen edge conditions, state snapshots, hashes, control edges and predicate rewrites |
| [`data/`](data/) | Append-only raw records from calibration, pilot and final runs |
| [`analysis/`](analysis/) | Scripts that compute every metric from the raw records, and their outputs |
| [`scripts/`](scripts/) | Standalone scripts: starting the model server on the serving machine, and generating the milestone diagrams |
| [`ui/`](https://github.com/sid-ak/CGEE/tree/main/ui) | A browser prototype that draws the pipeline as a node graph and shows it running with and without the confidence gate, on the build-warnings policy-pilot records and on sample data |
| [`docs/requirements.md`](docs/requirements.md) | Functional requirements FR1–FR9 |
| [`docs/decisions/`](docs/decisions/) | Architecture decision records |
| [`docs/experiments/`](docs/experiments/README.md) | Experiments on the serving stack, each with its pre-registered plan and its results |
| [`docs/milestones/`](docs/milestones/index.md) | One explanation per completed milestone: what it built, how each part works, and how to try it |
| [`docs/weekly/`](docs/weekly/) | Weekly records W01–W13 |
| [`docs/usage.md`](docs/usage.md) | How to reach the GPU machine and run the model server |
| [`docs/ai_use_log.md`](docs/ai_use_log.md) | AI-assisted work, one entry per task |
| [`mkdocs.yml`](mkdocs.yml) | Configuration of the documentation site |

Each folder in the table, other than the Python package and its tests, has a README stating its rules, such as which files are immutable.

## Development

The project uses [uv](https://docs.astral.sh/uv/) and Python 3.12. The documentation site is built with [Zensical](https://zensical.org/) from [`mkdocs.yml`](mkdocs.yml), with the repository root as its source folder, so every Markdown file is published at its own path.

1. `uv sync`: create the environment and install the package with its development tools.
2. `uv run pytest`: run the tests.
3. `uv run ruff check`: lint the package and tests, including the rule that every module, class and function has a docstring.
4. `uv run python -m cgee.export_schemas`: regenerate the JSON Schema files after changing a model.
5. `uv run --group docs zensical serve`: preview the documentation site at http://localhost:8000, rebuilding on every change.
6. `uv run --group docs zensical build --strict`: build the site into `site/`, failing on a link to a page that does not exist.

## Status

Repository initialized November 19, 2026. Installation and reproduction steps are added as the components are built.
