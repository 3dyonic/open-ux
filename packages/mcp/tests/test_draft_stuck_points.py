"""Draft stuck points: where people get stuck at a job, and the questions that help."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path


def _read(live_catalog: Path, name: str) -> dict:
    return json.loads((live_catalog / "drafts" / name).read_text(encoding="utf-8"))


def test_every_question_belongs_to_one_stuck_point_of_its_job(live_catalog: Path) -> None:
    data = _read(live_catalog, "decisions.json")
    jobs = {row["id"]: row["job"] for row in [*data["decisions"], *data["no_answer_yet"]]}
    points = _read(live_catalog, "stuck_points.json")["stuck_points"]
    used = Counter(q for point in points for q in point["questions"])
    assert set(used) == set(jobs) and set(used.values()) == {1}
    for point in points:
        assert {jobs[q] for q in point["questions"]} == {point["job"]}, point["id"]


def test_stuck_points_are_short_plain_and_few_enough_to_read(live_catalog: Path) -> None:
    points = _read(live_catalog, "stuck_points.json")["stuck_points"]
    assert len({p["id"] for p in points}) == len({p["text"] for p in points}) == len(points)
    per_job = Counter(p["job"] for p in points)
    for point in points:
        assert 1 <= len(point["questions"]) <= 7, point["id"]
        assert len(point["text"].split()) <= 12 and "_" not in point["text"], point["id"]
    for container in _read(live_catalog, "places.json")["containers"]:
        for part in container["parts"]:
            assert sum(per_job[job] for job in part["jobs"]) <= 30, part["id"]
            assert not re.search(r"\s", part["id"])
