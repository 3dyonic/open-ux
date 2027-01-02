"""The local trial: worries become tests, only useful decisions, and a note nobody can fake."""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from fastmcp import Client

from open_ux.catalog_error import CatalogError
from open_ux.server import create_mcp
from open_ux.trial import (
    MAX_ASKED,
    MAX_DECISIONS,
    TrialCatalog,
    _lines,
    _sources,
    component,
    create_trial_mcp,
    example,
    load_trial,
    look,
    note,
    start,
)

ALL = list(range(1, MAX_ASKED + 1))
GIFT = "Checkout for a plant shop. Gifts with a message, and delivery is added too late."
PAGE = """<!doctype html><html lang=en><meta name=viewport content="width=device-width"><title>t</title>
<body style="font:16px sans-serif"><h1>Order</h1><p>Total €39.90</p>
<form onsubmit="return false"><label>Name <input id=n style="height:30px;font-size:16px"></label></form>
<button style="height:40px" onclick="o.textContent='Thanks '+n.value">Pay</button> EXTRA
<p id=o></p></body></html>"""
DEAD = '<button style="height:40px">Help</button>'
COST = [{"see": "€39.90", "without_scroll": True}]
ORDER = [{"type": "Sam", "in": "Name"}, {"press": "Pay"}, {"see": "Thanks Sam"}]
TESTS = {
    "screen": "phone",
    "first": ["€39.90"],
    "together": [{"when": "€39.90", "also": "Total"}],
    "ask": [
        {"ask": "Is that the whole price?", "page_says": "€39.90"},
        {"ask": "Is it free?", "page_says": "Total €39.90"},
    ],
    "tests": [
        {"who": who, "when": when, "say": f"{who} {when}", "steps": steps}
        for who, when, steps in (
            ("buyer", "before", COST),
            ("buyer", "during", ORDER),
            ("buyer", "wrong", ORDER),
            ("buyer", "after", ORDER),
            ("friend", "after", ORDER),
            ("owner", "before", COST),
        )
    ],
}


@pytest.fixture
def trial(live_catalog: Path) -> TrialCatalog:
    return load_trial()


def _has_browser() -> bool:
    if not shutil.which("node"):
        return False
    run = subprocess.run(["node", "-e", "require('playwright')"], capture_output=True, check=False)
    return run.returncode == 0


needs_browser = pytest.mark.skipif(not _has_browser(), reason="needs node and playwright")


def _files(folder: Path, extra: str = "", tests: dict[str, Any] = TESTS) -> tuple[str, str]:
    page, file = folder / "index.html", folder / "tests.json"
    page.write_text(PAGE.replace("EXTRA", extra), encoding="utf-8")
    file.write_text(json.dumps(tests), encoding="utf-8")
    return str(page), str(file)


def test_start_sends_only_what_an_llm_gets_wrong(trial: TrialCatalog) -> None:
    rows = start(trial, parts=["checkout"], request=GIFT, come_up=ALL)["3_decisions"]["list"]
    assert 0 < len(rows) <= MAX_DECISIONS
    for row in rows:
        gap = trial.gaps[row["id"]]
        assert gap["got"] != "same" and gap["weight"] > 1
    assert "pay_for_an_order.gift_message_asks" in [row["id"] for row in rows]


def test_start_works_for_every_part_and_hands_out_no_links(trial: TrialCatalog) -> None:
    for part in trial.parts:
        read = start(trial, parts=[part], request="Make it clear")
        assert [*read] == ["0_read_first"] and len(json.dumps(read)) < 4000, part
        pack = start(trial, parts=[part], request="Make it clear", come_up=ALL)
        assert not re.search(r"https?://|www\.", json.dumps(pack)), part
        # Examples have their own room: one short page per rule, the rest only as hints.
        for row in pack["3_decisions"]["list"] + pack["4_layout"]["rules"]:
            page = {key: row.pop(key) for key in ("example", "more", "why") if key in row}
            assert len(json.dumps(page)) < 1000, row["id"]
        assert len(json.dumps(pack.pop("4_layout"))) < 3800, part
        assert len(json.dumps(pack.pop("5_components", []))) < 2500, part
        assert len(json.dumps(pack)) < 9000, part


def test_start_names_the_parts_when_one_is_unknown(trial: TrialCatalog) -> None:
    assert len(start(trial, parts=["nowhere"], request="x")["parts"]) == len(trial.parts)
    assert set(start(trial, parts=["overview"], request="x")["parts"]) > {"finance.overview"}


def test_every_answered_question_has_a_gap(trial: TrialCatalog) -> None:
    assert set(trial.gaps) <= set(trial.questions)


def test_look_says_when_a_file_is_missing(tmp_path: Path) -> None:
    seen = asyncio.run(look(str(tmp_path / "no.html"), "no.json"))
    assert seen["ok"] is False and "no.html" in seen["note"]


@needs_browser
def test_look_passes_a_page_that_works_and_fails_one_that_does_not(tmp_path: Path) -> None:
    good = asyncio.run(look(*_files(tmp_path)))
    assert good["ok"], good
    bad = asyncio.run(look(*_files(tmp_path, DEAD)))
    assert [row["problem"] for row in bad["problems"]] == ["nothing_happens"]
    rows = "".join(f"<p>Line {n}<br><small>Sorted from payee name</small></p>" for n in range(8))
    empty = asyncio.run(look(*_files(tmp_path, rows.replace("<small>", "<small style='font-size:14px'>"))))
    assert [row["problem"] for row in empty["problems"]] == ["same_on_every_row"], empty
    lonely = [{"who": "buyer", "when": "before", "say": "Cheap?", "steps": [{"see": "€1"}]}]
    far = {
        "screen": "phone",
        "tests": lonely,
        "first": ["Free"],
        "together": [{"when": "€39.90", "also": "delivery"}],
    }
    seen = asyncio.run(look(*_files(tmp_path, tests=far)))
    assert seen["not_in_first_view"] == ['"Free" is not on the screen']
    assert seen["failed_tests"][0]["test"] == "Cheap?"
    assert len(seen["nobody_asks"]) == 6
    assert "delivery" in seen["torn_apart"][0]


@needs_browser
def test_note_takes_sources_from_the_catalog_only(trial: TrialCatalog, tmp_path: Path) -> None:
    page, tests = _files(tmp_path)
    qid = "pay_for_an_order.gift_message_asks"
    decided = [{"what": "The message is optional.", "id": qid}, {"what": "One page."}]
    done = asyncio.run(note(trial, page=page, tests=tests, decided=decided))
    assert done["ready"], done
    assert _sources(_lines(trial.questions[qid])[0]) in done["note"]
    assert "- One page.\n" in done["note"] and "- Is it free? *For now" in done["note"]
    made_up = [{"what": "x", "id": "made.up"}]
    assert not asyncio.run(note(trial, page=page, tests=tests, decided=made_up))["ready"]


@needs_browser
def test_note_waits_for_a_page_that_works(trial: TrialCatalog, tmp_path: Path) -> None:
    page, tests = _files(tmp_path, DEAD)
    ask = {"page": page, "tests": tests, "decided": [{"what": "One page."}]}
    assert asyncio.run(note(trial, **ask))["open"] == ["nothing_happens"]
    why = {"nothing_happens": "Help needs your phone number."}
    done = asyncio.run(note(trial, **ask, explained=why))
    assert done["ready"] and why["nothing_happens"] in done["note"]
    long = [{"what": "word " * 160}]
    assert not asyncio.run(note(trial, **{**ask, "decided": long}, explained=why))["ready"]


def test_trial_is_a_separate_local_server(live_catalog: Path) -> None:
    async def names(server: Any) -> set[str]:
        async with Client(server) as client:
            return {tool.name for tool in await client.list_tools()}

    assert asyncio.run(names(create_trial_mcp())) == {"start", "example", "component", "look", "note"}
    for hosted in (False, True):
        assert not {"start", "look", "note"} & asyncio.run(names(create_mcp(hosted=hosted)))


def test_trial_needs_the_drafts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("OPEN_UX_CATALOG", str(tmp_path))
    with pytest.raises(CatalogError, match="draft catalog"):
        load_trial()


PRICE = "trust_the_price.charges_belong_price_see"
DELIVERY = {
    "parts": ["e_commerce.product_page"],
    "request": "A plant costs 34 euro and delivery is 5.90 on every order. Delivery shows up too late.",
    "come_up": ALL,
}


def test_a_rule_comes_with_its_first_page_and_hints_for_the_rest(trial: TrialCatalog) -> None:
    told = {row["id"]: row for row in start(trial, **DELIVERY)["3_decisions"]["list"]}[PRICE]
    assert told["example"]["page"] == 1 and told["example"]["right"] and told["example"]["wrong"]
    assert [row["page"] for row in told["more"]] == [2, 3] and all(set(r) == {"page", "hint"} for r in told["more"])
    assert example(trial, id=PRICE, page=2)["hint"] == told["more"][0]["hint"]
    assert len(example(trial, id=PRICE, page=9)["pages"]) == 3
    assert "note" in example(trial, id="nope", page=1)


def test_the_person_sees_the_pack_as_a_card_or_as_a_file() -> None:
    async def call() -> tuple[Any, Any, Any]:
        async with Client(create_trial_mcp()) as client:
            tool = next(t for t in await client.list_tools() if t.name == "start")
            page = await client.read_resource(tool.meta["ui"]["resourceUri"])
            return tool, page[0], await client.call_tool("start", DELIVERY)

    tool, page, result = asyncio.run(call())
    assert "profile=mcp-app" in page.mime_type
    assert not re.search(r"https?://|www\.", page.text)
    assert result.meta["open-ux/asked"] == DELIVERY["request"]
    shown = result.meta["open-ux/pack"]
    told = result.structured_content["3_decisions"]["list"] + result.structured_content["4_layout"]["rules"]
    told += result.structured_content["4_layout"]["look_reads"]["list"]
    rules = shown["rules"] + shown["layout"]
    assert shown["look_for"] and shown["components"]
    assert [r["question"] for r in rules] == [r["question"] for r in told]
    assert not re.search(r"https?://|www\.", json.dumps(shown))
    # This client never said it can show cards, so the agent is asked to send it as a file.
    file = Path(result.structured_content["8_show"]["card"]).read_text(encoding="utf-8")
    own = re.search(r'id="own">(.*?)</script>', file, re.S)
    assert own and json.loads(own[1]) == {"open-ux/asked": DELIVERY["request"], "open-ux/pack": shown}


@needs_browser
def test_every_rule_gets_an_answer_the_page_can_back(trial: TrialCatalog, tmp_path: Path) -> None:
    other = "judge_a_product.say_about_shipping_order_taken"
    ask = {"decided": [{"what": "One page."}], "given": [PRICE, other]}

    def hand_over(rules: dict[str, Any]) -> dict[str, Any]:
        page, tests = _files(tmp_path, tests={**TESTS, "rules": rules})
        return asyncio.run(note(trial, page=page, tests=tests, **ask))

    assert hand_over({PRICE: {"shows": ["Total", "€39.90"]}})["open"] == [other]
    assert hand_over({PRICE: {"shows": ["€39.90"]}, other: {"skip": ""}})["open"] == [other]
    missing = hand_over({PRICE: {"shows": ["€39.90", "€5.90"]}, other: {"skip": "Ships now."}})
    assert not missing["ready"] and PRICE in missing["open"][0] and "€5.90" in missing["open"][0]
    done = hand_over({PRICE: {"shows": ["Total", "€39.90"]}, other: {"skip": "Ships now."}})
    assert done["ready"], done
    assert [(r["status"], r["text"]) for r in done["results"]["rules"]] [:2] == [
        ("page", "“Total €39.90”"),
        ("skip", "Ships now."),
    ]


@needs_browser
def test_advice_is_read_first_then_followed(trial: TrialCatalog, tmp_path: Path) -> None:
    color, grouping = "set_type_and_color.strong_contrast_text", "text_contrast"

    def hand_over(answer: dict[str, str] | None, extra: str = "") -> dict[str, Any]:
        rules = {color: answer, grouping: {"looks": "Black on white."}} if answer else {}
        page, tests = _files(tmp_path, extra, {**TESTS, "rules": rules})
        return asyncio.run(note(trial, page=page, tests=tests, decided=[{"what": "One."}], given=[color, grouping]))

    faint = '<p style="color:#bbb">Ships soon</p>'
    assert hand_over(None)["open"] == [color, grouping]  # not read
    assert "Ships soon" in hand_over({"looks": "Black on white."}, faint)["open"][0]  # read, not followed
    left = hand_over({"skip": "It is a hint."}, faint)
    assert left["ready"] and left["results"]["rules"][0]["status"] == "skip"
    done = hand_over({"looks": "Black on white."})["results"]["rules"]
    assert [(r["area"], r["status"], r["answer"]) for r in done] == [
        ("Color", "page", "Black on white."),
        ("Rationale", "page", "Black on white."),
    ]


@needs_browser
def test_the_server_remembers_which_rules_it_gave(tmp_path: Path) -> None:
    async def call() -> Any:
        page, tests = _files(tmp_path)
        async with Client(create_trial_mcp()) as client:
            before = await client.call_tool("look", {"page": page, "tests": tests})
            pack = (await client.call_tool("start", DELIVERY)).structured_content
            layout = pack["4_layout"]
            told = [
                *pack["3_decisions"]["list"],
                *layout["rules"],
                *layout["look_reads"]["list"],
                *layout["look_for"],
            ]
            after = await client.call_tool("look", {"page": page, "tests": tests})
            return before.structured_content, [r["id"] for r in told], after.structured_content

    before, told, after = asyncio.run(call())
    assert before["ok"] and not after["ok"]
    assert after["rules_not_answered"] == told


def test_the_pack_covers_layout_components_and_why(trial: TrialCatalog) -> None:
    pack = start(trial, **DELIVERY)
    assert all(row["ask"].endswith("?") and "(" in row["why"] for row in pack["4_layout"]["look_for"])
    assert len(pack["4_layout"]["rules"]) == 2
    components = [row["id"] for row in pack["5_components"]["list"]]
    assert components[0] == "button"
    assert component(trial, "button")["accessibility"] and "ids" in component(trial, "nope")
    for part in trial.parts.values():
        assert set(part.get("components", [])) <= set(trial.components), part["id"]


def test_what_they_say_no_to_comes_later(trial: TrialCatalog) -> None:
    def place(request: str) -> int:
        read = start(trial, parts=["e_commerce.product_page", "e_commerce.checkout"], request=request)["0_read_first"]
        return next((n for n, text in read["questions"].items() if "pickup" in text.lower()), MAX_ASKED + 1)

    assert place("Plants, pickup at our places.") < place("Plants, no pickup.")


def test_the_agent_reads_the_questions_and_gets_answers_for_those_that_come_up(trial: TrialCatalog) -> None:
    ask = {
        "parts": ["booking_and_services.manage_a_booking"],
        "request": "Move or cancel a dentist appointment. Free to change until 24 hours before, then it costs €25.",
    }
    questions = start(trial, **ask)["0_read_first"]["questions"]
    number = {trial_id: n for n, text in questions.items() for trial_id, q in trial.questions.items() if q["question"] == text}
    # Also from jobs that are not tied to the part; none about AI, which this work does not have.
    assert "follow_or_return_an_order.cancel" in number
    assert not any(re.search(r"\bAI\b", text) for text in questions.values())
    come_up = [PRICE, "work_on_a_record.ask_before_changing_record_offer"]
    pack = start(trial, **ask, come_up=[number[id] for id in come_up])
    assert {row["id"] for row in pack["3_decisions"]["list"]} == set(come_up)  # nothing added to fill up
    assert start(trial, **ask, come_up=[])["3_decisions"]["list"] == []
