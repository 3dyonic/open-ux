"""Every draft source has a free license and its own words, or the rule is listed as waiting."""

from __future__ import annotations

import json
from pathlib import Path


def _read(live_catalog: Path, name: str) -> dict:
    return json.loads((live_catalog / "drafts" / name).read_text(encoding="utf-8"))


def _rules(live_catalog: Path) -> dict[str, dict]:
    paths = (live_catalog / "drafts" / "rules").rglob("*.json")
    return {r["id"]: r for r in (json.loads(p.read_text(encoding="utf-8")) for p in paths)}


def test_every_source_has_its_words_and_license(live_catalog: Path) -> None:
    proof, rules = _read(live_catalog, "proof.json"), _rules(live_catalog)
    assert set(proof["rules"]) | set(proof["no_free_source"]) == set(rules)
    assert not set(proof["rules"]) & set(proof["no_free_source"])
    assert set(proof["needs_source"]) <= set(rules)
    for rid, sources in proof["rules"].items():
        cited = {(row["source"], row["url"]) for row in rules[rid]["citation"]}
        assert cited == {(row["source"], row["url"]) for row in sources}, rid
        for row in sources:
            assert 8 <= len(row["text"].split()) <= 100, rid
            assert row["license"].strip(), rid
            assert "http" not in row["text"], rid


def test_the_rule_names_only_the_sources_it_keeps(live_catalog: Path) -> None:
    rules = _rules(live_catalog)
    for rid in _read(live_catalog, "proof.json")["rules"]:
        named = rules[rid]["name"].split(" — ", 1)[1]
        kept = dict.fromkeys(row["source"].split(" — ")[0] for row in rules[rid]["citation"])
        assert named == ", ".join(kept), rid


def test_every_job_has_the_questions_people_ask(live_catalog: Path) -> None:
    asks = _read(live_catalog, "user_questions.json")
    cards = {card["id"] for card in _read(live_catalog, "jobs.json")["cards"]}
    assert {job["card"] for job in asks["jobs"]} == cards
    for job in asks["jobs"]:
        for question in [job["came_with"], *job["then_asks"]]:
            assert question.endswith((".", "?")) and len(question) < 80, job["card"]
    visual = set(_read(live_catalog, "reasons.json")["every_job"]["rationales"])
    assert {row["rationale"] for row in asks["every_job"]} <= visual
