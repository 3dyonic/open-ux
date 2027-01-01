"""The questions every topic starts from are answered for each of its draft jobs."""

from __future__ import annotations

import json
from pathlib import Path

ANSWERS = {
    "trying_to",
    "stuck_when",
    "business_wants",
    "mistake_costs",
    "how_often",
    "who_else",
    "need_to_know",
    "where_they_are",
}
TOPICS = {
    "e_commerce": "shopping",
    "saas_and_internal_tools": "saas",
    "mobile_apps": "mobile",
    "ai_products": "ai",
    "marketing_sites": "marketing",
}


def _read(live_catalog: Path, name: str) -> dict:
    return json.loads((live_catalog / "drafts" / name).read_text(encoding="utf-8"))


def _drafts(live_catalog: Path, folder: str) -> list[dict]:
    paths = (live_catalog / "drafts" / "rules" / folder).rglob("*.json")
    return [json.loads(path.read_text(encoding="utf-8")) for path in paths]


def test_every_job_answers_every_question(live_catalog: Path) -> None:
    questions = _read(live_catalog, "questions.json")
    assert {row["id"] for row in questions["ask"]} == ANSWERS
    containers = {row["id"] for row in _read(live_catalog, "places.json")["containers"]}
    assert {topic["container"] for topic in questions["topics"]} == set(TOPICS) <= containers
    for topic in questions["topics"]:
        for job in topic["jobs"]:
            assert all(job[key].strip() for key in ANSWERS | {"hard_part"}), job["card"]


def test_every_topic_job_has_its_questions(live_catalog: Path) -> None:
    for topic in _read(live_catalog, "questions.json")["topics"]:
        used = {draft["card"] for draft in _drafts(live_catalog, TOPICS[topic["container"]])}
        assert {job["card"] for job in topic["jobs"]} == used


def test_a_touch_point_links_rules_and_never_repeats_them(live_catalog: Path) -> None:
    others = {d["card"] for name in ("shopping", "saas") for d in _drafts(live_catalog, name)}
    for point in _read(live_catalog, "touch_points.json")["touch_points"]:
        drafts = _drafts(live_catalog, TOPICS[point["container"]])
        assert sorted(row["id"] for row in point["rules"]) == sorted(d["id"] for d in drafts)
        linked = {card for row in point["rules"] for card in row["also_for"]}
        assert linked <= others
