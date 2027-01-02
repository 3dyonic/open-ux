"""Draft decisions: a question people face on a screen, its choices, and the rules behind each."""

from __future__ import annotations

import json
import re
from pathlib import Path


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _decisions(catalog: Path) -> list[dict]:
    return _read(catalog / "drafts/decisions.json")["decisions"]


def _rules(catalog: Path) -> dict[str, dict]:
    files = [*catalog.glob("rules/**/*.json"), *catalog.glob("drafts/rules/**/*.json")]
    return {rule["id"]: rule for rule in map(_read, files)}


def test_every_rule_and_every_job_has_a_decision(live_catalog: Path) -> None:
    rules = _rules(live_catalog)
    rows = _decisions(live_catalog)
    assert {r for d in rows for c in d["choices"] for r in c["rules"]} == set(rules)
    assert {d["job"] for d in rows} == {rule["card"] for rule in rules.values()}


def test_a_decision_rests_on_a_rule_of_its_own_job(live_catalog: Path) -> None:
    rules = _rules(live_catalog)
    for row in _decisions(live_catalog):
        assert all(choice["rules"] for choice in row["choices"]), row["id"]
        cards = {rules[r]["card"] for choice in row["choices"] for r in choice["rules"]}
        assert row["job"] in cards, row["id"]


def test_one_normal_choice_and_a_when_for_the_others(live_catalog: Path) -> None:
    rows = _decisions(live_catalog)
    assert len({d["id"] for d in rows}) == len(rows)
    for row in rows:
        assert row["question"].endswith("?"), row["id"]
        verdicts = [c["verdict"] for c in row["choices"]]
        assert verdicts.count("do") == 1, row["id"]
        assert set(verdicts) <= {"do", "do_when", "avoid"}, row["id"]
        for choice in row["choices"]:
            if choice["verdict"] == "do_when":
                assert choice.get("when"), row["id"]


def test_choices_are_short_and_carry_no_links(live_catalog: Path) -> None:
    for row in _decisions(live_catalog):
        for text in [row["question"], *(c["choice"] for c in row["choices"])]:
            assert len(text.split()) <= 34, text
            assert not re.search(r"https?:|www\.|nielsen|nn/g", text, re.I), text
