"""Every rule, live and draft, has a rationale that explains it or says why none fits."""

from __future__ import annotations

import json
from pathlib import Path


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _ids(live_catalog: Path, *folders: str) -> set[str]:
    return {_read(p)["id"] for f in folders for p in (live_catalog / f).rglob("*.json")}


def test_every_rule_is_judged_once(live_catalog: Path) -> None:
    data = _read(live_catalog / "drafts" / "rule_reasons.json")
    judged = [*data["rules"], *(rid for row in data["none"] for rid in row["rules"])]
    assert sorted(judged) == sorted(_ids(live_catalog, "rules", "drafts/rules"))


def test_reasons_are_real_and_add_no_words_of_ours(live_catalog: Path) -> None:
    data = _read(live_catalog / "drafts" / "rule_reasons.json")
    known = _ids(live_catalog, "rationale", "drafts/rationale")
    for rid, links in data["rules"].items():
        names = [link["rationale"] for link in links]
        assert 1 <= len(names) == len(set(names)) <= 3, rid
        assert set(names) <= known, rid
        assert all(set(link) == {"rationale"} for link in links), rid
    for row in data["none"]:
        assert row["kind"] in {"missing", "not_about_people"}
        assert row["because"].strip() and row["rules"]
