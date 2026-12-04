# Scripts

Operational scripts run on the serving machine, copied there with `scp` as described in [docs/usage.md](../docs/usage.md):

- `serve.sh` starts the model server with the pinned settings. It is the only place those settings are written, and the manifest in `configs/` points to it.
- `probe_logprobs.py` checks that the server returns the deciding token's probability and that repeated identical requests agree.

A change to `serve.sh` changes the serving configuration, so it is recorded in a new environment manifest.
