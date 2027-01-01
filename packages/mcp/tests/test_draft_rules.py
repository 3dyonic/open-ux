"""Draft rules are complete enough to publish, and never reach an agent."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from open_ux.catalog import load_catalog
from open_ux.settings import Settings

PLACEMENT = {"card", "facet"}


@pytest.fixture
def drafts(live_catalog: Path) -> dict[str, dict]:
    paths = sorted((live_catalog / "drafts" / "rules").rglob("*.json"))
    records = {path: json.loads(path.read_text(encoding="utf-8")) for path in paths}
    for path, record in records.items():
        assert record["id"] == f"{path.parent.name}.{path.stem}"
    return {record["id"]: record for record in records.values()}


def test_drafts_never_reach_the_catalog(drafts: dict[str, dict]) -> None:
    assert drafts
    assert not set(drafts) & set(load_catalog(Settings.load(hosted=True)).by_id)


def test_drafts_match_the_schema_except_placement(
    live_catalog: Path, drafts: dict[str, dict]
) -> None:
    schema = json.loads((live_catalog / "schema.json").read_text(encoding="utf-8"))
    schema["required"] = [key for key in schema["required"] if key not in PLACEMENT]
    validator = Draft202012Validator(schema)
    for rid, record in drafts.items():
        assert not [error.message for error in validator.iter_errors(record)], rid


def test_drafts_do_not_cite_nielsen_norman(drafts: dict[str, dict]) -> None:
    text = json.dumps(drafts).lower()
    assert "nngroup" not in text
    assert "nn/g" not in text
