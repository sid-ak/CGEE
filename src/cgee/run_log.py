"""Write the run log: one started entry before a run's first model call, one finished entry at its end.

The run log, data/run_log.jsonl, is append-only like every file in data/. It records every run that
was attempted, including runs that failed and so wrote no records file, with the code version each
one ran under. A started entry with no finished entry marks a run that crashed.
"""

import subprocess
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel

from cgee.schemas import RunFinished, RunStarted, RunStatus
from cgee.serving import REPOSITORY_ROOT

# Where the replay runner logs its runs, relative to the repository root.
RUN_LOG_PATH = Path("data/run_log.jsonl")


def code_version(root: Path = REPOSITORY_ROOT) -> tuple[str, bool]:
    """Return the checked-out commit and whether any file outside data/ differs from it.

    Files under data/ are left out: every run appends to them, so counting them would mark every
    run after the first as modified. Raises RuntimeError when git cannot be run there, for example
    outside a checkout: a run's code version is required, so the run must not start without it.
    """
    try:
        commit = git(root, "rev-parse", "HEAD").strip()
        changes = git(root, "status", "--porcelain", "--", ".", ":(exclude)data")
    except (OSError, subprocess.CalledProcessError) as error:
        raise RuntimeError(
            f"cannot read the code version with git in {root}: run from a Git checkout of the repository"
        ) from error
    return commit, bool(changes.strip())


def git(root: Path, *arguments: str) -> str:
    """Run one git command in the repository and return its output."""
    result = subprocess.run(["git", *arguments], cwd=root, capture_output=True, text=True, check=True)
    return result.stdout


def repository_path(path: Path, root: Path = REPOSITORY_ROOT) -> str:
    """Return a path relative to the repository root, or the absolute path when it is outside it."""
    absolute = path.resolve()
    if absolute.is_relative_to(root):
        return str(absolute.relative_to(root))
    return str(absolute)


def append_entry(run_log: Path, entry: RunStarted | RunFinished) -> None:
    """Append one validated entry to the run log, creating the file and its folder if needed."""
    run_log.parent.mkdir(parents=True, exist_ok=True)
    with open(run_log, "a", encoding="utf-8") as log:
        log.write(entry.model_dump_json() + "\n")


def record_run(
    run_log: Path, started: RunStarted, output_path: Path, collect: Callable[[list[BaseModel]], None]
) -> Path:
    """Log a run's start, collect its records, write them to a new file, and log how the run ended.

    `collect` makes the run's model calls and appends one validated record to the list it is given
    for each call that succeeds. The records file is created only after `collect` returns, so every
    records file in the data folder is a complete run. If `collect` raises, for example because the
    server cannot be reached, the finished entry records the failure, how many records had been
    collected and the error, and the error is raised again. A run killed outright leaves only its
    started entry.
    """
    append_entry(run_log, started)
    records = []
    try:
        collect(records)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        # Mode "x" creates the file and fails if it already exists, so a run never overwrites another.
        with open(output_path, "x", encoding="utf-8") as output:
            output.write("".join(record.model_dump_json() + "\n" for record in records))
    except BaseException as error:
        # BaseException, so that a run stopped with Ctrl-C is logged as failed too.
        failed = RunFinished(
            run_id=started.run_id,
            recorded_at=datetime.now(timezone.utc),
            status=RunStatus.FAILED,
            replays_collected=len(records),
            output_file=None,
            error=f"{type(error).__name__}: {error}",
        )
        append_entry(run_log, failed)
        raise

    completed = RunFinished(
        run_id=started.run_id,
        recorded_at=datetime.now(timezone.utc),
        status=RunStatus.COMPLETED,
        replays_collected=len(records),
        output_file=repository_path(output_path),
        error=None,
    )
    append_entry(run_log, completed)
    return output_path
