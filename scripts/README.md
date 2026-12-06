# Scripts

Operational scripts for the serving machine, described in [docs/usage.md](../docs/usage.md), and a generator for the documentation's diagrams. Every script here is standalone: it imports nothing from the `cgee` package and can be copied to another machine and run there. Code that uses the package, such as the log-probability probe (`cgee.probe`), the replay runner (`cgee.replay`) and the pilot runner (`cgee.pilot`), lives in `src/cgee/` and runs with `uv run python -m`.

- `milestone_diagrams.py` writes `docs/assets/milestone-N.svg`: the architecture diagram, `docs/assets/architecture.svg`, with each milestone's parts outlined in red. Run it with `uv run python scripts/milestone_diagrams.py` after changing the architecture diagram. With `--check` it fails when a committed milestone diagram is out of date, which the docs workflow runs on every pull request.
- `serve.sh` runs on the VM and starts the model server with the pinned settings. It is the only place those settings are written, and the manifest in `configs/` points to it. Extra arguments are passed on to vLLM after the pinned flags, which is how the pilot's temporary server is started.

A change to the flags `serve.sh` passes changes the serving configuration, so it is recorded in a new environment manifest. Passing extra arguments on, with none given by default, left the pinned server's flags unchanged.
