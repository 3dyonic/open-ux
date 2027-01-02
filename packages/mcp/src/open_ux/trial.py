"""Local trial: one pack per request, built from the draft catalog. Never hosted.

`plan` turns a part, a person and the places they get stuck into one pack.
`check` compares what was decided with that pack. Nothing here passes or fails
a design, and nothing is stored: every call carries what it needs.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

from fastmcp import FastMCP
from pydantic import Field

from open_ux import __version__
from open_ux.catalog_error import CatalogError
from open_ux.settings import Settings

MAX_STUCK = 4
MAX_REASONS = 3
NO_SOURCE = "No source yet. Decide yourself, and tell the person it is your own judgment."
OUR_SUMMARY = "Our summary of the source. Name the source, but do not quote it."
INSTRUCTIONS = (
    "Open UX (local trial): cited UX decisions for the screen you are building or reviewing. "
    "Use it in this order. (1) plan() lists the parts; plan(part=…) returns what is still missing: who it is for, where "
    "they get stuck, what is on the screen. Ask the person what you don't know; do not guess. "
    "(2) plan(part, who, stuck, on_screen) returns one pack with the decisions, their sources and "
    "what to look at. (3) Sketch two or three truly different directions, choose one, say why in "
    "terms of the people, then build it. (4) check(…) with what you decided, before you hand over. "
    "Words in `words` are exact quotes. Never add a reason and present it as coming from a source."
)


@dataclass(frozen=True)
class TrialCatalog:
    containers: list[dict[str, Any]]
    everywhere: list[str]
    stuck: dict[str, dict[str, Any]]
    questions: dict[str, dict[str, Any]]
    looks: list[str]
    links: dict[str, list[str]]
    rationale: dict[str, dict[str, Any]]


def _read(path: Path) -> Any:
    if not path.is_file():
        raise CatalogError(f"The trial needs the draft catalog. Missing: {path.as_posix()}.")
    return json.loads(path.read_text(encoding="utf-8"))


def load_trial(settings: Settings | None = None) -> TrialCatalog:
    root = (settings or Settings.load(hosted=False)).catalog_path
    drafts = root / "drafts"
    places = _read(drafts / "places.json")
    decisions = _read(drafts / "decisions.json")
    rationale = [
        _read(path)
        for folder in (root / "rationale", drafts / "rationale")
        for path in sorted(folder.glob("*.json"))
    ]
    return TrialCatalog(
        containers=places["containers"],
        everywhere=[*places["any_part"], *places["any_product"]],
        stuck={row["id"]: row for row in _read(drafts / "stuck_points.json")["stuck_points"]},
        questions={
            row["id"]: row for row in [*decisions["decisions"], *decisions["no_answer_yet"]]
        },
        looks=[row["question"] for row in _read(drafts / "user_questions.json")["every_job"]],
        links={
            rule: [link["rationale"] for link in links]
            for rule, links in _read(drafts / "rule_reasons.json")["rules"].items()
        },
        rationale={row["id"]: row for row in rationale},
    )


def _parts(trial: TrialCatalog) -> dict[str, dict[str, Any]]:
    return {f"{c['id']}.{row['id']}": row for c in trial.containers for row in c["parts"]}


def _part(trial: TrialCatalog, part: str | None) -> tuple[str, dict[str, Any]] | None:
    """The full name, or the short one when only one part has it."""
    parts = _parts(trial)
    if part in parts:
        return part, parts[part]
    same = [name for name in parts if name.split(".")[1] == part]
    return (same[0], parts[same[0]]) if len(same) == 1 else None


def _points(trial: TrialCatalog, jobs: list[str]) -> list[dict[str, Any]]:
    return [point for job in jobs for point in trial.stuck.values() if point["job"] == job]


def _on_screen(points: list[dict[str, Any]], on_screen: list[str]) -> list[dict[str, Any]]:
    seen = {item.strip().lower() for item in on_screen}
    return [
        p
        for p in points
        if "needs_on_screen" not in p or p["needs_on_screen"].lower() in seen
    ]


def _texts(points: list[dict[str, Any]]) -> dict[str, str]:
    return {point["id"]: point["text"] for point in points}


def _things(points: list[dict[str, Any]]) -> list[str]:
    return list(dict.fromkeys(p["needs_on_screen"] for p in points if "needs_on_screen" in p))


def _line(line: dict[str, Any]) -> dict[str, Any]:
    row: dict[str, Any] = {"text": line["text"]}
    if "when" in line:
        row["when"] = line["when"]
    row["sources"] = line["sources"]
    return row


def _decision(question: dict[str, Any]) -> dict[str, Any]:
    row: dict[str, Any] = {"id": question["id"], "question": question["question"]}
    if "kind" not in question:
        return {**row, "no_source": True}
    if "do" in question:
        row["answer"] = _line(question["do"])
    for key in ("options", "unless", "avoid"):
        if key in question:
            row[key] = [_line(line) for line in question[key]]
    return row


def _short(question: dict[str, Any]) -> dict[str, Any]:
    """What the sources say, without the quotes the pack already gave."""
    row: dict[str, Any] = {"id": question["id"]}
    if "kind" not in question:
        return {**row, "no_source": True}
    if "do" in question:
        row["answer"] = question["do"]["text"]
    for key in ("options", "unless", "avoid"):
        if key in question:
            row[key] = [line["text"] for line in question[key]]
    return row


def _reasons(trial: TrialCatalog, questions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Papers linked to the picked questions, most shared first. The links are ours."""
    counts = Counter(
        rid
        for question in questions
        for rid in {r for rule in question["rules"] for r in trial.links.get(rule, [])}
    )
    rows = []
    for rid, _ in counts.most_common(MAX_REASONS):
        record = trial.rationale[rid]
        work = record["explainer"]["work"][0]
        rows.append(
            {
                "title": record["title"],
                "ask": record["ask"],
                "source": work["source"],
                "words": work["passages"][0],
                "not_for": record["not_for"],
            }
        )
    return rows


def _unknown(trial: TrialCatalog, part: str | None) -> dict[str, Any]:
    names = list(_parts(trial))
    near = [name for name in names if part and part in name.split(".")]
    note = "Which part is this? Send one of these names."
    if part:
        note = f"More than one part fits {part!r}." if near else f"No part called {part!r}."
    return {"ready": False, "missing": ["part"], "note": note, "parts": near or names}


def _left(points: list[dict[str, Any]], on_screen: list[str], done: set[str]) -> dict[str, str]:
    return _texts([p for p in _on_screen(points, on_screen) if p["id"] not in done])


def _bad_stuck(points: list[dict[str, Any]], stuck: list[str]) -> list[str]:
    known = {point["id"] for point in points}
    return [sid for sid in stuck if sid not in known]


def plan(
    trial: TrialCatalog,
    *,
    part: str | None = None,
    who: str | None = None,
    stuck: list[str] | None = None,
    on_screen: list[str] | None = None,
) -> dict[str, Any]:
    found = _part(trial, part)
    if found is None:
        return _unknown(trial, part)
    part, row = found
    points = _points(trial, row["jobs"])
    allowed = [*points, *_points(trial, trial.everywhere)]
    stuck = list(dict.fromkeys(stuck or []))
    bad = _bad_stuck(allowed, stuck)
    missing = [
        name
        for name, absent in (
            ("who", not (who or "").strip()),
            ("stuck", not stuck or bool(bad) or len(stuck) > MAX_STUCK),
            ("on_screen", on_screen is None),
        )
        if absent
    ]
    if missing:
        ask = {
            "who": "Who is this for, and what are they trying to get done?",
            "stuck": f"Where do they get stuck or give up? Pick one to {MAX_STUCK} ids.",
            "on_screen": "Which of these things are on the screen? Send [] if none are.",
        }
        reply: dict[str, Any] = {
            "ready": False,
            "part": part,
            "missing": missing,
            "ask": {name: ask[name] for name in missing},
        }
        if bad:
            reply["note"] = f"Not a stuck point of this part: {', '.join(bad)}."
        if "stuck" in missing:
            reply["stuck_points"] = _texts(points)
        if "on_screen" in missing:
            reply["things"] = _things(points)
        return reply
    picked = [point for point in allowed if point["id"] in stuck]
    questions = [trial.questions[qid] for point in picked for qid in point["questions"]]
    return {
        "ready": True,
        "part": part,
        "title": row["title"],
        "who": who,
        "on_screen": on_screen,
        "stages": {
            "1_understand": {
                "ask": ["What does a mistake cost them?", "Where are they, and on what screen?"],
                "maybe_also_stuck": _left(points, on_screen or [], set(stuck)),
            },
            "2_decide": [
                {
                    "stuck": point["id"],
                    "text": point["text"],
                    "decisions": [_decision(trial.questions[q]) for q in point["questions"]],
                }
                for point in picked
            ],
            "3_build": {
                "do": "Sketch two or three truly different directions. Choose one, and say why.",
                "look": trial.looks,
                "reasons": _reasons(trial, questions),
            },
            "4_check": (
                "Call check with this part, stuck and on_screen. In decided, send each decision id "
                "with what you decided. In left_open, send each id from maybe_also_stuck that you "
                "did not handle, with why."
            ),
        },
        "notes": {"no_source": NO_SOURCE, "source_without_words": OUR_SUMMARY},
    }


def check(
    trial: TrialCatalog,
    *,
    part: str,
    stuck: list[str],
    on_screen: list[str],
    decided: dict[str, str],
    left_open: dict[str, str] | None = None,
) -> dict[str, Any]:
    found = _part(trial, part)
    if found is None:
        return _unknown(trial, part)
    part, row = found
    points = _points(trial, row["jobs"])
    everywhere = _points(trial, trial.everywhere)
    bad = _bad_stuck([*points, *everywhere], stuck)
    if bad or not stuck:
        what = ", ".join(bad) or "nothing was sent"
        note = f"Send the stuck points from your pack. Not found: {what}."
        return {"ready": False, "missing": ["stuck"], "note": note}
    wanted = [qid for sid in stuck for qid in trial.stuck[sid]["questions"]]
    told = {qid: text.strip() for qid, text in decided.items() if text.strip()}
    reasons = {sid for sid, why in (left_open or {}).items() if why.strip()}
    open_points = _left(points, on_screen, {*stuck, *reasons})
    compare = []
    for qid in wanted:
        if qid in told:
            compare.append({"you_decided": told[qid], **_short(trial.questions[qid])})
    undecided = {q: trial.questions[q]["question"] for q in wanted if q not in told}
    skipped = bool(undecided or open_points)
    reply: dict[str, Any] = {"ready": not skipped, "compare": compare}
    if skipped:
        reply["undecided"] = undecided
        reply["left_open_without_a_reason"] = open_points
        reply["do"] = (
            "Not a failure: these were skipped. Decide them and add them to decided, or add them "
            "to left_open with why. Then call check again."
        )
    else:
        reply["look_everywhere"] = _texts([p for p in everywhere if p["id"] not in stuck])
        reply["do"] = (
            "Open the finished screen. For each row in compare, look whether the screen does what "
            "you decided. If you went against a source, tell the person and say why. Then look for "
            "the points in look_everywhere; plan(stuck=[id]) gives the decisions for one."
        )
        reply["note"] = "ready means nothing was skipped. It does not mean the design is good."
    stray = [qid for qid in told if qid not in wanted]
    if stray:
        reply["not_in_this_pack"] = stray
    return reply


def create_trial_mcp(settings: Settings | None = None) -> FastMCP:
    trial = load_trial(settings)
    mcp = FastMCP(name="Open UX trial", instructions=INSTRUCTIONS, version=__version__)

    @mcp.tool(name="plan")
    def plan_tool(
        part: Annotated[
            str | None,
            Field(description="container.part, such as e_commerce.checkout. Omit to see all."),
        ] = None,
        who: Annotated[
            str | None,
            Field(description="Who it is for and what they are trying to get done."),
        ] = None,
        stuck: Annotated[
            list[str] | None,
            Field(description=f"One to {MAX_STUCK} stuck point ids. Omit to see them."),
        ] = None,
        on_screen: Annotated[
            list[str] | None,
            Field(description="Things on the screen, from the list you got. [] if none."),
        ] = None,
    ) -> dict[str, Any]:
        """Start here. Returns what is still missing, then one pack for this request.

        The pack has four stages: understand, decide, build, check. Ask the person
        what you don't know. Don't add a stuck point without telling them.
        """
        return plan(trial, part=part, who=who, stuck=stuck, on_screen=on_screen)

    @mcp.tool(name="check")
    def check_tool(
        part: Annotated[str, Field(description="The part of your pack.")],
        stuck: Annotated[list[str], Field(description="The stuck points of your pack.")],
        on_screen: Annotated[list[str], Field(description="The things on your screen.")],
        decided: Annotated[
            dict[str, str],
            Field(description="Decision id to what you decided, in a few words."),
        ],
        left_open: Annotated[
            dict[str, str] | None,
            Field(description="Stuck point id to why you left it out."),
        ] = None,
    ) -> dict[str, Any]:
        """Before you hand over: what you decided next to what the sources say, and what you skipped."""
        return check(
            trial,
            part=part,
            stuck=stuck,
            on_screen=on_screen,
            decided=decided,
            left_open=left_open,
        )

    return mcp
