# CGEE: Confidence-Gated Edge Evaluation

Measuring and reducing run-to-run routing divergence in Attractor-style coding pipelines.

The documentation is published at [sid-ak.github.io/CGEE](https://sid-ak.github.io/CGEE/).

## Overview

In an Attractor-style pipeline, a language model chooses the next stage by judging edge conditions written in natural language. The same condition, given the same input, can be judged differently from one run to the next, and the divergence goes unrecorded.

The Confidence-Gated Edge Evaluator wraps each edge decision:

1. Evaluate the condition once and read the probability of the deciding token.
2. Accept the decision when that probability lies outside a calibrated uncertainty band.
3. Resample a bounded number of times and resolve by majority when it lies inside the band.
4. Escalate to a typed predicate or human review when the vote does not settle.
5. Write every outcome to a trace log.

The study compares three routing policies on a frozen corpus of 8–12 real edge conditions, 30 replays per edge and policy:

- P1: single-shot evaluation.
- P2: confidence-gated evaluation.
- P3: predicate-hardened evaluation.

The measured constructs are repeatability, cost and expressiveness. Decision correctness is out of scope.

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
| [`src/cgee/`](https://github.com/sid-ak/CGEE/tree/main/src/cgee) | The Python package: the schema models, the server client, the log-probability probe and the replay runner, and later the runtime gate and calibration harness |
| [`tests/`](https://github.com/sid-ak/CGEE/tree/main/tests) | Tests for the Python package |
| [`schemas/`](schemas/) | JSON Schema exported from the models, and example records |
| [`configs/`](configs/) | Serving environment manifest and fitted gate configurations |
| [`corpus/`](corpus/) | Frozen edge conditions, state snapshots, hashes, control edges and predicate rewrites |
| [`data/`](data/) | Append-only raw records from calibration, pilot and final runs |
| [`analysis/`](analysis/) | Scripts that compute every metric from the raw records, and their outputs |
| [`scripts/`](scripts/) | Standalone scripts: starting the model server on the serving machine, and generating the milestone diagrams |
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
