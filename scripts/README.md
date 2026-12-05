# Scripts

Operational scripts for the serving machine, described in [docs/usage.md](../docs/usage.md). Every script here is standalone: it imports nothing from the `cgee` package and can be copied to another machine and run there. Code that uses the package, such as the log-probability probe (`cgee.probe`) and the replay runner (`cgee.replay`), lives in `src/cgee/` and runs with `uv run python -m`.

- `serve.sh` runs on the VM and starts the model server with the pinned settings. It is the only place those settings are written, and the manifest in `configs/` points to it.

A change to `serve.sh` changes the serving configuration, so it is recorded in a new environment manifest.
