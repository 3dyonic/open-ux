"""Every draft job says what to do first and what to leave out."""

from __future__ import annotations

import json
from pathlib import Path


def _read(live_catalog: Path, name: str) -> dict:
    return json.loads((live_catalog / "drafts" / name).read_text(encoding="utf-8"))


def _rules_by_card(live_catalog: Path) -> dict[str, list[str]]:
    return {
        card["id"]: [
            gid for f in card["facets"] for leaf in f["leaves"] for gid in leaf["guideline_ids"]
        ]
        for card in _read(live_catalog, "jobs.json")["cards"]
    }


def test_every_draft_job_has_a_focus(live_catalog: Path) -> None:
    focus = _read(live_catalog, "focus.json")
    rules = _rules_by_card(live_catalog)
    shared = [card for card, ids in rules.items() if ids == focus["every_job"]]
    assert shared == ["keep_only_what_helps"]
    assert sorted([job["card"] for job in focus["jobs"]] + shared) == sorted(rules)


def test_focus_stays_short_and_points_at_its_own_rules(live_catalog: Path) -> None:
    rules = _rules_by_card(live_catalog)
    for job in _read(live_catalog, "focus.json")["jobs"]:
        assert 3 <= len(set(job["do_first"])) == len(job["do_first"]) <= 5, job["card"]
        assert set(job["do_first"]) <= set(rules[job["card"]]), job["card"]
        assert 2 <= len(job["leave_out"]) <= 3, job["card"]
        assert all(item.strip() for item in job["leave_out"]), job["card"]
