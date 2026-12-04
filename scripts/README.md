# Scripts

Operational scripts for the serving machine, described in [docs/usage.md](../docs/usage.md):

- `serve.sh` runs on the VM and starts the model server with the pinned settings. It is the only place those settings are written, and the manifest in `configs/` points to it.
- `probe_logprobs.py` runs from the repository, through an SSH tunnel, and checks that the server returns the deciding token's probability and that repeated identical requests agree.

A change to `serve.sh` changes the serving configuration, so it is recorded in a new environment manifest.
