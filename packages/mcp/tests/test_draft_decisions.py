"""Draft decisions: a question people face on a screen, answered only with what a source says."""

from __future__ import annotations

import json
import re
from pathlib import Path


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _file(catalog: Path) -> dict:
    return _read(catalog / "drafts/decisions.json")


def _rules(catalog: Path, *folders: str) -> dict[str, dict]:
    files = [f for folder in folders for f in catalog.glob(f"{folder}/**/*.json")]
    return {rule["id"]: rule for rule in map(_read, files)}


def _lines(row: dict) -> list[dict]:
    own = [row["do"]] if "do" in row else []
    return own + row.get("options", []) + row.get("unless", []) + row.get("avoid", [])


def test_every_rule_and_every_job_is_covered(live_catalog: Path) -> None:
    rules = _rules(live_catalog, "rules", "drafts/rules")
    data = _file(live_catalog)
    rows = [*data["decisions"], *data["no_answer_yet"]]
    assert {r for row in rows for r in row["rules"]} == set(rules)
    assert {row["job"] for row in rows} == {rule["card"] for rule in rules.values()}
    assert len({row["id"] for row in rows}) == len({row["question"] for row in rows}) == len(rows)
    for row in rows:
        assert row["question"].endswith("?"), row["id"]
        assert row["job"] in {rules[r]["card"] for r in row["rules"]}, row["id"]


def test_shape_has_no_room_for_our_own_reasons(live_catalog: Path) -> None:
    for row in _file(live_catalog)["decisions"]:
        if row["kind"] == "choice":
            assert len(row["options"]) >= 2 and "do" not in row, row["id"]
        else:
            assert row["kind"] == "rule" and row["do"] and "options" not in row, row["id"]
        for line in _lines(row):
            assert set(line) <= {"text", "when", "rule", "sources"}, row["id"]
            assert line["text"] and line["rule"] in row["rules"], row["id"]
        assert all(line["when"] for line in row.get("unless", [])), row["id"]


def test_every_line_rests_on_its_source(live_catalog: Path) -> None:
    proof = _read(live_catalog / "drafts/proof.json")["rules"]
    live = _rules(live_catalog, "rules")
    for row in _file(live_catalog)["decisions"]:
        saved = [p for rule in row["rules"] for p in proof.get(rule, [])]
        for line in _lines(row):
            assert line["sources"], line
            for src in line["sources"]:
                if "words" in src:
                    same = [p["text"] for p in saved if p["source"] == src["source"]]
                    assert any(src["words"] in text for text in same), line
                else:
                    # One live source name carries a link; decisions never do.
                    names = [c["source"] for c in live[line["rule"]]["citation"]]
                    assert src["source"] in {re.sub(r"\s*https?://\S+", "", n) for n in names}, line


def test_rules_without_saved_words_give_no_answer(live_catalog: Path) -> None:
    missing = set(_read(live_catalog / "drafts/proof.json")["no_free_source"])
    for row in _file(live_catalog)["decisions"]:
        assert not missing & {line["rule"] for line in _lines(row)}, row["id"]


def test_texts_are_short_and_carry_no_links(live_catalog: Path) -> None:
    for row in _file(live_catalog)["decisions"]:
        for line in _lines(row):
            names = [src["source"] for src in line["sources"]]
            for text in (row["question"], line["text"], line.get("when", ""), *names):
                assert len(text.split()) <= 34, text
                assert not re.search(r"https?:|www\.|nielsen|nn/g", text, re.I), text


def test_examples_are_pages_backed_by_the_source(live_catalog: Path) -> None:
    proof = _read(live_catalog / "drafts/proof.json")["rules"]
    for row in _file(live_catalog)["decisions"]:
        pages = row.get("examples", [])
        assert [p["page"] for p in pages] == list(range(1, len(pages) + 1)), row["id"]
        assert len({p["hint"] for p in pages}) == len(pages), row["id"]
        names = {src["source"] for line in _lines(row) for src in line["sources"]}
        saved = [p["text"] for r in row["rules"] for p in proof.get(r, []) if p["source"] in names]
        for page in pages:
            assert set(page) == {"page", "hint", "do", "words", "right", "wrong"}, row["id"]
            quoted = [page["words"], *(e["words"] for e in page["right"] + page["wrong"] if "words" in e)]
            for words in quoted:
                assert any(words in text for text in saved), words
            assert all(e["why"] for e in page["wrong"]), row["id"]
        assert not pages or pages[0]["right"], row["id"]
