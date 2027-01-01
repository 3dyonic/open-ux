"""Draft sales effects cover every shopping draft once and never claim more than was found."""

from __future__ import annotations

import json
from pathlib import Path

import pytest


@pytest.fixture
def effects(live_catalog: Path) -> list[dict]:
    path = live_catalog / "drafts" / "effects.json"
    return json.loads(path.read_text(encoding="utf-8"))["effects"]


def test_every_shopping_draft_has_one_effect(live_catalog: Path, effects: list[dict]) -> None:
    folder = live_catalog / "drafts" / "rules" / "shopping"
    drafts = [json.loads(p.read_text(encoding="utf-8"))["id"] for p in folder.rglob("*.json")]
    assert sorted(row["id"] for row in effects) == sorted(drafts)


def test_evidence_matches_the_findings(effects: list[dict]) -> None:
    for row in effects:
        assert row["evidence"] in {"tested", "related", "none"}, row["id"]
        assert row["summary"].strip(), row["id"]
        assert bool(row["findings"]) == (row["evidence"] != "none"), row["id"]


def test_every_finding_can_be_traced(effects: list[dict]) -> None:
    for row in effects:
        for finding in row["findings"]:
            assert finding["url"].startswith("https://"), row["id"]
            assert finding["read"] in {"full", "abstract"}, row["id"]
            assert all(finding[key].strip() for key in ("result", "quote", "setting", "source"))


def test_effects_do_not_cite_excluded_sources(effects: list[dict]) -> None:
    text = json.dumps(effects).lower()
    assert not [name for name in ("nngroup", "nn/g", "baymard") if name in text]
