"""The questions every topic starts from are answered for each draft shopping job."""

from __future__ import annotations

import json
from pathlib import Path

ANSWERS = {"trying_to", "stuck_when", "business_wants", "mistake_costs"}


def _read(live_catalog: Path, name: str) -> dict:
    return json.loads((live_catalog / "drafts" / name).read_text(encoding="utf-8"))


def test_every_job_answers_every_question(live_catalog: Path) -> None:
    questions = _read(live_catalog, "questions.json")
    assert {row["id"] for row in questions["ask"]} == ANSWERS
    containers = {row["id"] for row in _read(live_catalog, "places.json")["containers"]}
    for topic in questions["topics"]:
        assert topic["container"] in containers
        for job in topic["jobs"]:
            assert all(job[key].strip() for key in ANSWERS | {"hard_part"}), job["card"]


def test_every_shopping_job_has_its_questions(live_catalog: Path) -> None:
    drafts = (live_catalog / "drafts" / "rules" / "shopping").rglob("*.json")
    used = {json.loads(path.read_text(encoding="utf-8"))["card"] for path in drafts}
    topics = _read(live_catalog, "questions.json")["topics"]
    asked = {
        job["card"]
        for t in topics
        if t["container"] == "e_commerce"
        for job in t["jobs"]
    }
    assert asked == used
