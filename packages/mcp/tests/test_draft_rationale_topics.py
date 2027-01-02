"""Ten main rationale topics hold thirty sub-topics, live and draft, each with its own source."""

from __future__ import annotations

import json
from pathlib import Path

from open_ux.components import load_components
from open_ux.rationale import load_rationale, validate_record
from open_ux.settings import Settings


def _read(live_catalog: Path, name: str) -> dict:
    return json.loads((live_catalog / name).read_text(encoding="utf-8"))


def _drafts(live_catalog: Path) -> dict[str, dict]:
    paths = (live_catalog / "drafts" / "rationale").glob("*.json")
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in paths}


def test_ten_topics_hold_every_rationale_once(live_catalog: Path) -> None:
    topics = _read(live_catalog, "drafts/rationale_topics.json")["topics"]
    placed = [rid for topic in topics for rid in topic["rationales"]]
    live = load_rationale(Settings.load(hosted=True)).ids
    drafts = set(_drafts(live_catalog))
    assert not live & drafts
    assert sorted(placed) == sorted(live | drafts)
    assert (len(topics), len(placed)) == (10, 30)
    assert all(topic["ask"].endswith("?") and len(topic["rationales"]) >= 2 for topic in topics)


def test_draft_rationales_meet_the_live_record_rules(live_catalog: Path) -> None:
    for rid, record in _drafts(live_catalog).items():
        validate_record(record, rid)


def test_draft_rationales_link_to_real_jobs_and_components(live_catalog: Path) -> None:
    leaves = {
        (card["id"], leaf["id"])
        for name in ("jobs.json", "drafts/jobs.json")
        for card in _read(live_catalog, name)["cards"]
        for facet in card.get("facets", [])
        for leaf in facet["leaves"]
    }
    components = load_components(Settings.load(hosted=True)).ids
    for rid, record in _drafts(live_catalog).items():
        links = record["links"]
        assert {(job["card"], job["leaf"]) for job in links["job"]} <= leaves, rid
        assert set(links["applies_to"]) <= set(components), rid
