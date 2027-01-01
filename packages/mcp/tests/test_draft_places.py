"""Draft place tags cover every live rule once and point at places and jobs that exist."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from open_ux.catalog import load_catalog
from open_ux.jobs import CARD_IDS
from open_ux.settings import Settings


@pytest.fixture
def places(live_catalog: Path) -> dict:
    return json.loads((live_catalog / "drafts" / "places.json").read_text(encoding="utf-8"))


def test_every_live_rule_is_tagged_once(places: dict) -> None:
    ids = [row["id"] for row in places["rules"]]
    assert len(ids) == len(set(ids))
    assert set(ids) == set(load_catalog(Settings.load(hosted=True)).by_id)


def test_a_rule_is_shared_or_tied_with_a_reason(places: dict) -> None:
    known = {c["id"] for c in places["containers"]}
    known |= {f"{c['id']}.{part['id']}" for c in places["containers"] for part in c["parts"]}
    for row in places["rules"]:
        if row.get("shared"):
            assert "places" not in row, row["id"]
        else:
            assert row["places"] and set(row["places"]) <= known, row["id"]
            assert row["why"].strip(), row["id"]


def test_every_job_has_a_place(places: dict) -> None:
    assert len(places["containers"]) == 16
    jobs = {job for c in places["containers"] for part in c["parts"] for job in part["jobs"]}
    jobs |= {*places["any_part"], *places["any_product"]}
    assert jobs == set(CARD_IDS)
