"""Write the run log: one started entry before a run's first model call, one finished entry at its end.

The run log, data/run_log.jsonl, is append-only like every file in data/. It records every run that
was attempted, including runs that failed and so wrote no records file, with the code version each
one ran under. A started entry with no finished entry marks a run that crashed.
"""

import subprocess
from pathlib import Path

from cgee.schemas import RunFinished, RunStarted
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
