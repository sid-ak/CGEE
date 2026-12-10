"""Tests for the UI exporter: factories export from their DOT, edges and records, or are refused clearly."""

import hashlib
import json
from pathlib import Path

import pytest

from cgee import exporter
from cgee.exporter import INDEX_PATH, build_bulk, export_factory

HEXFALL = Path("data/factories/hexfall/factory.json")
SHOP_WEB = Path("data/factories/shop-web/factory.json")


def tally(view: dict, key: str) -> dict:
    """Count one policy's passes: where they ended, their model calls, and the routes of their decisions."""
    counts = {"endings": {}, "calls": 0, "routes": {}}
    for one_pass in view["policies"][key]["passes"]:
        ending = one_pass["path"][-1]
        counts["endings"][ending] = counts["endings"].get(ending, 0) + 1
        for decision in one_pass["decisions"]:
            counts["calls"] += decision["calls"]
            route = str(decision["decision"])
            counts["routes"][route] = counts["routes"].get(route, 0) + 1
    return counts


def test_bulk_holds_every_source_file_with_its_hash() -> None:
    """Every file a factory is built from is one entry, keyed by its path, with its text and SHA-256."""
    entries = build_bulk(INDEX_PATH)
    keys = []
    for entry in entries:
        value = json.loads(entry["value"])
        path = Path(entry["key"])
        assert value["source"] == entry["key"]
        assert value["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        assert value["content"] == path.read_text(encoding="utf-8")
        keys.append(entry["key"])
    assert keys[0] == INDEX_PATH.as_posix()
    p1_records = (
        "data/pilot/policies/policy-pilot-pilot-moderate-build-warnings-single_shot-20261207T210547Z.jsonl"
    )
    assert p1_records in keys
    index = json.loads(entries[0]["value"])
    assert [factory["slug"] for factory in index["factories"]] == ["hexfall", "shop-web"]


def test_shop_web_shows_the_recorded_policy_pilot() -> None:
    """P1 splits 7 yes to 3 no in 10 calls; P5 splits 9 to 1 in 40 calls and sends nothing to review."""
    view, _sources = export_factory(SHOP_WEB)
    off = tally(view, "off")
    on = tally(view, "on")
    assert (off["routes"], off["calls"]) == ({"True": 7, "False": 3}, 10)
    assert (on["routes"], on["calls"], on["endings"]) == ({"True": 9, "False": 1}, 40, {"exit": 10})
    first = view["policies"]["on"]["passes"][0]["decisions"][0]
    assert (first["first_decision"], first["reasks"], first["decision"]) == (False, [True, True, False], True)
    assert view["graph"]["routing"]["ready"]["yes"] == "exit"
    on_policy = view["policies"]["on"]
    assert (on_policy["tag"], on_policy["gate_config"]) == ("confidence_gated", "configs/gate_config.json")


def test_hexfall_passes_loop_and_reach_review() -> None:
    """The sample's passes loop through a fix and back, and the gate sends five to each check's review."""
    view, _sources = export_factory(HEXFALL)
    off = tally(view, "off")
    on = tally(view, "on")
    assert (off["endings"], off["calls"]) == ({"exit": 10}, 24)
    reviews = {"review@check_coverage": 0, "review@check_build": 0}
    for ending, count in on["endings"].items():
        if ending != "exit":
            reviews[ending] += count
    assert (on["endings"]["exit"], sum(reviews.values()), on["calls"]) == (5, 5, 55)
    for one_pass in view["policies"]["on"]["passes"]:
        if one_pass["path"][-1] != "exit":
            assert one_pass["path"][-1] == "review@" + one_pass["path"][-2]
    assert view["graph"]["routing"]["check_build"]["review"] == "review@check_build"
    looped = view["policies"]["on"]["passes"][1]
    assert looped["path"].count("check_build") == 2
    assert [decision["round"] for decision in looped["decisions"]] == [1, 1, 2]
    assert view["graph"]["routing"]["check_build"]["visit_limit"] == 3


def write_factory(tmp_path: Path, dot: str, bindings: dict) -> Path:
    """Write a manifest over Shop Web's edge and records with the given pipeline and bindings."""
    dot_path = tmp_path / "pipeline.dot"
    dot_path.write_text(dot, encoding="utf-8")
    manifest = json.loads(SHOP_WEB.read_text(encoding="utf-8"))
    manifest["pipeline"] = dot_path.as_posix()
    manifest["bindings"] = bindings
    manifest_path = tmp_path / "factory.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return manifest_path


SHOP_WEB_DOT = Path("data/factories/shop-web/pipeline.dot").read_text(encoding="utf-8")
BOUND = {"ready": {"edges": ["pilot-moderate-build-warnings"], "yes_route": "outcome=success"}}


def test_a_missing_file_is_named(tmp_path: Path) -> None:
    """A manifest naming a records file that does not exist is refused, naming the file."""
    manifest_path = write_factory(tmp_path, SHOP_WEB_DOT, BOUND)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["policies"]["on"]["records"] = ["data/pilot/policies/missing.jsonl"]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="missing.jsonl"):
        export_factory(manifest_path)


def test_an_unbound_routing_point_on_a_pass_is_refused(tmp_path: Path) -> None:
    """A pass that reaches a routing point with no binding cannot be followed."""
    manifest_path = write_factory(tmp_path, SHOP_WEB_DOT, {})
    with pytest.raises(ValueError, match="no binding"):
        export_factory(manifest_path)


def test_a_three_way_routing_point_cannot_be_bound(tmp_path: Path) -> None:
    """Only a yes-or-no routing point can be bound to an edge condition."""
    dot = SHOP_WEB_DOT.replace(
        "fix_warnings -> exit", 'fix_warnings -> exit\n    ready -> hold [condition="outcome=retry"]'
    )
    manifest_path = write_factory(tmp_path, dot, BOUND)
    with pytest.raises(ValueError, match="3 routes"):
        export_factory(manifest_path)


def test_a_pass_beyond_max_retries_is_refused(tmp_path: Path) -> None:
    """A pass that reaches a node more often than its max_retries allows contradicts the pipeline."""
    dot_path = tmp_path / "pipeline.dot"
    hexfall_dot = Path("data/factories/hexfall/pipeline.dot").read_text(encoding="utf-8")
    dot_path.write_text(hexfall_dot.replace('label="Ready?", max_retries=2', 'label="Ready?", max_retries=0'))
    manifest = json.loads(HEXFALL.read_text(encoding="utf-8"))
    manifest["pipeline"] = dot_path.as_posix()
    manifest_path = tmp_path / "factory.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="max_retries allows 1"):
        export_factory(manifest_path)


def test_review_steps_come_from_the_policy_that_escalates(tmp_path: Path, monkeypatch) -> None:
    """Without a policy that names a review step, there are none, and an escalated record is refused."""
    catalogue = json.loads(exporter.POLICIES_PATH.read_text(encoding="utf-8"))
    del catalogue["confidence_gated"]["escalates_to"]
    catalogue_path = tmp_path / "policies.json"
    catalogue_path.write_text(json.dumps(catalogue), encoding="utf-8")
    monkeypatch.setattr(exporter, "POLICIES_PATH", catalogue_path)

    view, _sources = export_factory(SHOP_WEB)
    assert view["graph"]["routing"]["ready"]["review"] is None
    with pytest.raises(ValueError, match="names a review step"):
        export_factory(HEXFALL)


def write_shop_web_with_policy(tmp_path: Path, on_policy: dict) -> Path:
    """Write Shop Web's manifest with its gated policy replaced."""
    manifest = json.loads(SHOP_WEB.read_text(encoding="utf-8"))
    manifest["policies"]["on"] = on_policy
    manifest_path = tmp_path / "factory.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return manifest_path


def test_records_made_with_another_gate_config_are_refused(tmp_path: Path) -> None:
    """A gated policy's settings come from the gate config its records name, so the two must agree."""
    on_policy = json.loads(SHOP_WEB.read_text(encoding="utf-8"))["policies"]["on"]
    on_policy["gate_config"] = "data/sample/hexfall/gate_config.json"
    manifest_path = write_shop_web_with_policy(tmp_path, on_policy)
    with pytest.raises(ValueError, match="made with gate config calibration-2"):
        export_factory(manifest_path)


def test_a_gated_policy_needs_its_gate_config(tmp_path: Path) -> None:
    """A policy the catalogue shows gate settings for cannot be exported without a gate config."""
    on_policy = json.loads(SHOP_WEB.read_text(encoding="utf-8"))["policies"]["on"]
    del on_policy["gate_config"]
    manifest_path = write_shop_web_with_policy(tmp_path, on_policy)
    with pytest.raises(ValueError, match="needs a gate_config"):
        export_factory(manifest_path)


def test_the_index_names_the_policy_catalogue() -> None:
    """The index entry says where the policy catalogue is stored, and the catalogue is an entry."""
    entries = build_bulk(INDEX_PATH)
    keys = []
    for entry in entries:
        keys.append(entry["key"])
    index = json.loads(entries[0]["value"])
    assert index["policies"] == "data/factories/policies.json"
    assert index["policies"] in keys
    assert "configs/gate_config.json" in keys


def test_an_ungated_policy_takes_no_gate_config(tmp_path: Path) -> None:
    """A gate config named for a policy that shows no gate settings is refused, not ignored."""
    manifest = json.loads(SHOP_WEB.read_text(encoding="utf-8"))
    manifest["policies"]["off"]["gate_config"] = "configs/gate_config.json"
    manifest_path = tmp_path / "factory.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="takes no gate_config"):
        export_factory(manifest_path)


def test_an_index_with_no_factories_still_stores_the_catalogue(tmp_path: Path) -> None:
    """With no factories listed, the bulk holds the index and the catalogue it names, and nothing else."""
    index_path = tmp_path / "index.json"
    index_path.write_text(json.dumps({"factories": []}), encoding="utf-8")
    entries = build_bulk(index_path)
    keys = []
    for entry in entries:
        keys.append(entry["key"])
    assert keys == [index_path.as_posix(), "data/factories/policies.json"]
    index = json.loads(entries[0]["value"])
    assert (index["factories"], index["policies"]) == ([], "data/factories/policies.json")
