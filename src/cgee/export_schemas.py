"""Export the Pydantic models in cgee.schemas as JSON Schema files under schemas/.

Run from the repository root:

    uv run python -m cgee.export_schemas

The exported files are never edited by hand. A test fails when they no longer match the models,
so a model change and its exported schema always land in the same commit.
"""

import json
from pathlib import Path

from cgee.schemas import BranchRecord, CorpusEdge, DecisionRecord, GateConfig, PilotRecord, RunLogEntry

# Repository root: this file is src/cgee/export_schemas.py.
REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_DIRECTORY = REPOSITORY_ROOT / "schemas"

# Exported file name -> the model it is generated from.
SCHEMA_FILES = {
    "decision_record.schema.json": DecisionRecord,
    "gate_config.schema.json": GateConfig,
    "run_log_entry.schema.json": RunLogEntry,
    "pilot_record.schema.json": PilotRecord,
    "corpus_edge.schema.json": CorpusEdge,
    "branch_record.schema.json": BranchRecord,
}


def render_schema(model: type) -> str:
    """Return a model's JSON Schema as stable, readable text: sorted keys, two-space indent, final newline."""
    schema = model.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    return json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> None:
    """Write every exported schema file into schemas/ and list what was written."""
    for file_name, model in SCHEMA_FILES.items():
        path = SCHEMA_DIRECTORY / file_name
        path.write_text(render_schema(model), encoding="utf-8")
        print(f"wrote {path.relative_to(REPOSITORY_ROOT)}")


if __name__ == "__main__":
    main()
