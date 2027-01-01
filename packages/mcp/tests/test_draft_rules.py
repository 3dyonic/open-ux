"""Draft rules and their draft job are complete enough to publish, and never reach an agent."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from open_ux.catalog import load_catalog
from open_ux.jobs import CARD_IDS, CONTAINER_IDS, LEAF_IDS, load_job_tree
from open_ux.settings import Settings


@pytest.fixture
def draft_cards(live_catalog: Path) -> list[dict]:
    return json.loads((live_catalog / "drafts" / "jobs.json").read_text(encoding="utf-8"))["cards"]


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


def test_drafts_match_the_schema(
    live_catalog: Path, drafts: dict[str, dict], draft_cards: list[dict]
) -> None:
    schema = json.loads((live_catalog / "schema.json").read_text(encoding="utf-8"))
    leaves = [leaf["id"] for c in draft_cards for f in c["facets"] for leaf in f["leaves"]]
    schema["properties"]["card"]["enum"] += [card["id"] for card in draft_cards]
    schema["properties"]["leaf"]["enum"] += leaves
    validator = Draft202012Validator(schema)
    for rid, record in drafts.items():
        assert not [error.message for error in validator.iter_errors(record)], rid


def test_draft_job_is_new_and_not_live(draft_cards: list[dict]) -> None:
    for card in draft_cards:
        assert card["id"] not in CARD_IDS
        assert card["container"] in CONTAINER_IDS
        assert {row["id"] for row in card["reject"]} <= set(CARD_IDS)
        for facet in card["facets"]:
            assert not {leaf["id"] for leaf in facet["leaves"]} & set(LEAF_IDS)


def test_every_draft_sits_on_one_real_leaf(
    live_catalog: Path, drafts: dict[str, dict], draft_cards: list[dict]
) -> None:
    listed = {
        gid: (card["container"], card["id"], facet["id"], leaf["id"])
        for card in draft_cards
        for facet in card["facets"]
        for leaf in facet["leaves"]
        for gid in leaf["guideline_ids"]
    }
    assert set(listed) <= set(drafts)
    live = {
        (card.container, card.id, facet.id, leaf.id)
        for card in load_job_tree(Settings.load(hosted=True)).cards
        for facet in card.facets
        for leaf in facet.leaves
    }
    for rid, record in drafts.items():
        home = tuple(record.get(key) for key in ("container", "card", "facet", "leaf"))
        assert home == listed[rid] if rid in listed else home in live, rid


def test_drafts_do_not_cite_nielsen_norman(drafts: dict[str, dict]) -> None:
    text = json.dumps(drafts).lower()
    assert "nngroup" not in text
    assert "nn/g" not in text
