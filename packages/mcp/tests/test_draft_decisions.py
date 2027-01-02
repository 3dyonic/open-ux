"""Draft decisions: a question people face on a screen, answered as a choice or as a rule."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from pathlib import Path


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _decisions(catalog: Path) -> list[dict]:
    return _read(catalog / "drafts/decisions.json")["decisions"]


def _rules(catalog: Path) -> dict[str, dict]:
    files = [*catalog.glob("rules/**/*.json"), *catalog.glob("drafts/rules/**/*.json")]
    return {rule["id"]: rule for rule in map(_read, files)}


def _parts(row: dict) -> list[dict]:
    """Everything in a decision that has to rest on a rule."""
    own = [row] if row["kind"] == "rule" else []
    return own + row.get("options", []) + row.get("unless", []) + row.get("avoid", [])


def _used(row: dict) -> set[str]:
    return {r for part in _parts(row) for r in part.get("rules", []) + part.get("limit_of", [])}


def _texts(node: object) -> Iterator[str]:
    if isinstance(node, dict):
        for key, value in node.items():
            if key not in {"id", "job", "kind", "rules", "limit_of"}:
                yield from _texts(value)
    elif isinstance(node, list):
        for value in node:
            yield from _texts(value)
    elif isinstance(node, str):
        yield node


def test_every_rule_and_every_job_has_a_decision(live_catalog: Path) -> None:
    rules = _rules(live_catalog)
    rows = _decisions(live_catalog)
    assert set().union(*map(_used, rows)) == set(rules)
    assert {row["job"] for row in rows} == {rule["card"] for rule in rules.values()}
    assert len({row["id"] for row in rows}) == len(rows)
    assert len({row["question"] for row in rows}) == len(rows)


def test_a_decision_rests_on_a_rule_of_its_own_job(live_catalog: Path) -> None:
    rules = _rules(live_catalog)
    for row in _decisions(live_catalog):
        assert row["job"] in {rules[r]["card"] for r in _used(row)}, row["id"]
        for part in _parts(row):
            assert bool(part.get("rules")) != bool(part.get("limit_of")), row["id"]


def test_a_choice_has_options_and_a_rule_has_one_answer(live_catalog: Path) -> None:
    for row in _decisions(live_catalog):
        assert row["question"].endswith("?"), row["id"]
        if row["kind"] == "choice":
            options = row["options"]
            assert len(options) >= 2, row["id"]
            assert [bool(o.get("usual")) for o in options].count(True) == 1, row["id"]
            assert options[0]["usual"] and options[0]["rules"], row["id"]
            assert all(o["option"] and o["fits"] and o["for_people"] for o in options), row["id"]
            assert "do" not in row and "unless" not in row, row["id"]
        else:
            assert row["kind"] == "rule" and row["do"] and "options" not in row, row["id"]
            assert all(u["when"] and u["then"] for u in row.get("unless", [])), row["id"]


def test_texts_are_short_and_carry_no_links(live_catalog: Path) -> None:
    for row in _decisions(live_catalog):
        for text in _texts(row):
            assert len(text.split()) <= 34, text
            assert not re.search(r"https?:|www\.|nielsen|nn/g", text, re.I), text
