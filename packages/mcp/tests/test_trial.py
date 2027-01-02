"""The local trial: one pack per request, and nothing in it we can't back."""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path

import pytest
from fastmcp import Client

from open_ux.catalog_error import CatalogError
from open_ux.server import create_mcp
from open_ux.trial import (
    MAX_STUCK,
    TrialCatalog,
    check,
    create_trial_mcp,
    load_trial,
    plan,
)

PART = "e_commerce.checkout"
COST = "trust_the_price.cost_higher_than_expected"
WHO = "People buying gifts on their phone"


@pytest.fixture
def trial(live_catalog: Path) -> TrialCatalog:
    return load_trial()


def _ids(trial: TrialCatalog, part: str) -> list[str]:
    return list(plan(trial, part=part).get("stuck_points", {}))


def test_plan_asks_before_it_answers(trial: TrialCatalog) -> None:
    assert plan(trial)["missing"] == ["part"]
    assert PART in plan(trial, part="e_commerce.nowhere")["parts"]
    assert plan(trial, part="checkout")["part"] == PART
    assert len(plan(trial, part="e_commerce")["parts"]) < len(plan(trial)["parts"])
    first = plan(trial, part=PART)
    assert first["ready"] is False and first["missing"] == ["who", "stuck", "on_screen"]
    assert first["stuck_points"][COST] and "date field" in first["things"]
    assert plan(trial, part=PART, stuck=[COST], on_screen=[])["missing"] == ["who"]
    wrong = plan(trial, part=PART, who=WHO, stuck=["made_up"], on_screen=[])
    assert wrong["ready"] is False and "made_up" in wrong["note"]
    many = first["stuck_points"]
    assert not plan(trial, part=PART, who=WHO, stuck=list(many)[: MAX_STUCK + 1], on_screen=[])[
        "ready"
    ]


def test_pack_holds_only_what_was_asked(trial: TrialCatalog) -> None:
    pack = plan(trial, part=PART, who=WHO, stuck=[COST], on_screen=["form"])
    assert pack["ready"] and pack["who"] == WHO
    decide = pack["stages"]["2_decide"]
    assert [row["stuck"] for row in decide] == [COST]
    assert [d["id"] for d in decide[0]["decisions"]] == trial.stuck[COST]["questions"]
    near = pack["stages"]["1_understand"]["maybe_also_stuck"]
    assert near and COST not in near
    assert not any("discount" in text for text in near.values())


def test_every_part_gives_sourced_packs_without_links(trial: TrialCatalog) -> None:
    for container in trial.containers:
        for row in container["parts"]:
            part = f"{container['id']}.{row['id']}"
            for sid in _ids(trial, part):
                pack = plan(trial, part=part, who=WHO, stuck=[sid], on_screen=[])
                assert pack["ready"], sid
                assert not re.search(r"https?:|www\.|nielsen|nn/g", json.dumps(pack), re.I), sid
                for stage in pack["stages"]["2_decide"]:
                    for decision in stage["decisions"]:
                        if decision.get("no_source"):
                            assert set(decision) == {"id", "question", "no_source"}
                            continue
                        lines = [decision["answer"]] if "answer" in decision else []
                        for key in ("options", "unless", "avoid"):
                            lines += decision.get(key, [])
                        assert lines and all(line["sources"] for line in lines), decision["id"]


def test_check_names_what_was_skipped(trial: TrialCatalog) -> None:
    questions = trial.stuck[COST]["questions"]
    base = {"part": PART, "stuck": [COST], "on_screen": []}
    first = check(trial, **base, decided={questions[0]: "Total with delivery", "stray": "x"})
    assert first["ready"] is False
    assert set(first["undecided"]) == set(questions[1:])
    assert first["compare"][0]["you_decided"] == "Total with delivery"
    assert first["not_in_this_pack"] == ["stray"]
    still = first["left_open_without_a_reason"]
    assert still and not any("file" in text or "date" in text for text in still.values())
    done = check(
        trial,
        **base,
        decided={q: "Decided" for q in questions},
        left_open={sid: "Not part of this change" for sid in still},
    )
    assert done["ready"] and "undecided" not in done and "look_everywhere" not in first
    assert list(still) == list(
        plan(trial, part=PART, who=WHO, stuck=[COST], on_screen=[])["stages"]["1_understand"][
            "maybe_also_stuck"
        ]
    )
    assert done["look_everywhere"]
    assert check(trial, part=PART, stuck=[], on_screen=[], decided={})["missing"] == ["stuck"]


def test_trial_tools_stay_out_of_the_live_server(live_catalog: Path) -> None:
    async def names(mcp: object) -> set[str]:
        async with Client(mcp) as client:
            return {tool.name for tool in await client.list_tools()}

    assert asyncio.run(names(create_trial_mcp())) == {"plan", "check"}
    for hosted in (False, True):
        assert not {"plan", "check"} & asyncio.run(names(create_mcp(hosted=hosted)))


def test_trial_says_what_it_needs_without_drafts(catalog_dir: Path) -> None:
    with pytest.raises(CatalogError, match="draft catalog"):
        load_trial()
