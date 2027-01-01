from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from open_ux.catalog import load_catalog
from open_ux.catalog_error import CatalogError
from open_ux.components import load_components
from open_ux.jobs import load_job_tree
from open_ux.rationale import (
    RationaleCatalog,
    load_rationale,
    validate_rationale_links,
    validate_record,
)
from open_ux.settings import Settings


@pytest.fixture
def fitts(live_catalog: Path) -> dict:
    return copy.deepcopy(load_rationale(Settings.load(hosted=True)).records["fitts"])


def test_registry_matches_files(live_catalog: Path) -> None:
    ids = load_rationale(Settings.load(hosted=True)).ids
    assert ids == {path.stem for path in (live_catalog / "rationale").glob("*.json")}
    assert len(ids) == 15


def test_rationale_is_never_a_rule(live_catalog: Path) -> None:
    catalog = load_catalog(Settings.load(hosted=True))
    assert not load_rationale(Settings.load(hosted=True)).ids & set(catalog.by_id)


def test_no_nielsen_norman_source(live_catalog: Path) -> None:
    text = json.dumps(load_rationale(Settings.load(hosted=True)).records).lower()
    assert "nngroup" not in text
    assert "nn/g" not in text
    assert "nielsen" not in text


def test_closed_license_rejected(fitts: dict) -> None:
    fitts["explainer"]["work"][0]["license"] = "CC BY-NC 4.0"
    with pytest.raises(CatalogError, match="not open"):
        validate_record(fitts, "fitts")


def test_source_without_passage_rejected(fitts: dict) -> None:
    fitts["explainer"]["work"][0]["passages"] = []
    with pytest.raises(CatalogError, match="exact passage"):
        validate_record(fitts, "fitts")


@pytest.mark.parametrize(
    ("kind", "bad"),
    [
        ("job", {"card": "design_a_form", "leaf": "nope"}),
        ("rule", "nope"),
        ("applies_to", "nope"),
    ],
)
def test_broken_link_rejected(fitts: dict, kind: str, bad: object) -> None:
    settings = Settings.load(hosted=True)
    fitts["links"][kind] = [bad]
    with pytest.raises(CatalogError, match="does not exist"):
        validate_rationale_links(
            RationaleCatalog(records={"fitts": fitts}),
            load_job_tree(settings),
            load_catalog(settings).guidelines,
            load_components(settings),
        )
