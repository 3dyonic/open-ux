"""Draft jobs point at real rationales, through one of their own rules."""

from __future__ import annotations

import json
from pathlib import Path


def _read(live_catalog: Path, name: str) -> dict:
    return json.loads((live_catalog / name).read_text(encoding="utf-8"))


def test_reasons_cover_every_draft_job_or_say_none_fits(live_catalog: Path) -> None:
    reasons = _read(live_catalog, "drafts/reasons.json")
    cards = {card["id"] for card in _read(live_catalog, "drafts/jobs.json")["cards"]}
    linked = [job["card"] for job in reasons["jobs"]]
    assert sorted(linked + reasons["no_fit"]) == sorted(cards)


def test_reasons_point_at_real_rationales_and_rules(live_catalog: Path) -> None:
    known = {row["id"] for row in _read(live_catalog, "rationale.json")["rationale"]}
    rules = {
        card["id"]: {
            gid for f in card["facets"] for leaf in f["leaves"] for gid in leaf["guideline_ids"]
        }
        for card in _read(live_catalog, "drafts/jobs.json")["cards"]
    }
    for job in _read(live_catalog, "drafts/reasons.json")["jobs"]:
        ids = [link["rationale"] for link in job["links"]]
        assert 1 <= len(ids) == len(set(ids)) <= 3, job["card"]
        assert set(ids) <= known, job["card"]
        assert {link["rule"] for link in job["links"]} <= rules[job["card"]], job["card"]
        assert all(link["why"].strip() for link in job["links"]), job["card"]
