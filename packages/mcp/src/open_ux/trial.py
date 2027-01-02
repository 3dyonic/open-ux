"""Local trial: worries become tests, tests shape the screen, the screen gets looked at.

`start` gives the worry grid and only the sourced decisions an LLM tends to get wrong.
`component` gives a component's whole record.
`example` gives the other pages of a rule: one situation each, with right and wrong.
`look` opens the finished page, walks the tests and measures what gets in the way.
`note` writes what the person gets to read, from checked data. Nothing is stored or hosted.
"""

import asyncio
import json
import math
import re
import tempfile
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

from fastmcp import Context, FastMCP
from fastmcp.apps import UI_EXTENSION_ID, AppConfig
from fastmcp.tools.base import ToolResult
from pydantic import Field

from open_ux import __version__
from open_ux.catalog_error import CatalogError
from open_ux.settings import Settings

MAX_PARTS = 3
MAX_DECISIONS = 8
MAX_ASKED = 40  # questions the agent reads before it gets answers
MAX_NEARBY = 12  # of those, from jobs that are not tied to the part
MAX_NOTE_WORDS = 150
MIN_LINES = 2  # the note is cut from the end of each list, never below this
LOOK = Path(__file__).with_name("look.mjs")
LOOK_TIMEOUT = 120
CARD = Path(__file__).with_name("pack_card.html")
OWN = 'id="own">null<'
CARD_URI = "ui://open-ux/pack.html"
# How likely an LLM without us gets it wrong, from drafts/llm_gaps.json.
MISS = {"same": 0.0, "part": 0.5, "miss": 1.0, "against": 1.0}
ANY = 2.0  # what a question is worth when the request shares no word with it
MAX_QUESTIONS = 6
LAYOUT = "compose_the_layout"  # fits every screen, so no part lists it
MAX_LAYOUT = 2
MAX_COMPONENTS = 5
# The topics about how a screen looks. The pack asks the first question of each.
LOOKS = ("gestalt", "hierarchy", "spacing", "reading", "color")
# Advice that look reads off the page itself (readAdvice in look.mjs), by the area it is shown under.
MEASURED = {
    "compose_the_layout.much_space_goes_around_heading": "Layout",
    "set_type_and_color.wide_block_text": "Layout",
    "set_type_and_color.much_space_goes_between_lines": "Layout",
    "compose_the_layout.headings_divide_page": "Hierarchy",
    "compose_the_layout.headings_look_same_everywhere": "Hierarchy",
    "compose_the_layout.page_start_its_main_task": "Hierarchy",
    "set_type_and_color.strong_contrast_text": "Color",
}
# The looks that show in something look can read: the page backs the agent's answer.
MEASURED_LOOKS = {
    "gestalt_grouping": "compose_the_layout.much_space_goes_around_heading",
    "visual_hierarchy": "visual_hierarchy",
    "text_contrast": "set_type_and_color.strong_contrast_text",
}
EMPTY = frozenset(
    "home page screen shop about after also because been before being both could does doing don't down each every from give gives "
    "have having here into just keep keeps know like made make makes many more most much must need needs "
    "never next nothing once only other over people person same should show shows some something still "
    "such take takes than that their them then there these they thing things this those three time times "
    "under until very want wants were what when where which while will with without would your".split()
)
SAME_POINT = 0.5  # a second decision on the same stuck point is worth half

SEND = (
    "send the person this file so that it opens in the chat, with your tool for sending files. "
    "It shows what you were given and what came of it. If you can't send files, say it in a few lines, with the sources."
)
COMPONENTS = (
    "Our own guide, not a source. Use the ones that fit. Before you build one, call component: it has "
    "its states, keyboard and accessibility."
)
COME_UP = (
    "Questions LLMs often answer wrong. Picture the screens this needs, also the ones for a change of mind, "
    "a failure and afterwards. Which of these questions does someone really face there? Take those up to eight, "
    "also when you think you know the answer, and leave out what this work won't have. Then call start again "
    "with the same parts and request, and their numbers as come_up: you get the sourced answers."
)
WORRIES = (
    "Before you draw: who does this screen touch, also those who never see it (who receives it, "
    "answers for it, gets told)? For each, write what they would worry about or ask (1) before "
    "they start, (2) while they do it, (3) when it goes wrong or they change their mind, "
    "(4) after they are done. Keep the six to eight that would hurt most if the screen stayed "
    "silent, from at least two people and all four moments. Answer each one at the spot where it "
    "comes up, in the fewest words. If only the client knows the answer, the page "
    "still answers: show the one that serves people best, and list it under ask. Silence is the "
    "worst answer. people_also_ask is from our catalog: take what fits."
)
TESTS = {
    "do": "Write this to a file before you build the page. Words are matched as they show.",
    "screen": "phone or desktop: what people mostly use",
    "first": (
        "Two to six words, numbers or buttons they must see without scrolling: where they stand, "
        "everything that waits for them (nearest deadline first), and what they act with."
    ),
    "together": (
        '[{"when": words, "also": [words, or other wording]}]. Go through the facts one by one: '
        "which mislead on their own (a number that may change, a price without its fee, a "
        "verdict, a choice or a failure without its reason)? Wherever 'when' shows, drafts of messages too, 'also' has to be in "
        "the same block."
    ),
    "rules": (
        'First read, then follow: answer every id under 3_decisions and 4_layout, once, before you build. '
        '{id: {"shows": [words the page shows close together that do what the rule says]}}, or {"looks": how your '
        'page does it, for what is seen and not said: all of look_reads and look_for}, or {"unseen": '
        "what you did, when a page can't show it}, or {\"skip\": why it does not fit this request}. "
        "The person gets to see these."
    ),
    "ask": (
        'Two to four: [{"ask": what only the client can settle, short, "page_says": words}]. '
        "What people would worry about and the facts don't say. page_says is the answer the page "
        "gives for now: one that helps them go on, never 'not confirmed yet'. A test has to see it. The note lists these by itself."
    ),
    "tests": (
        '[{"who": person, "when": "before" | "during" | "wrong" | "after", "say": the worry in '
        'their words, "steps": [...]}]. One does the whole task, then waits or reloads, and sees '
        "that the problem is gone for good. One enters something wrong and recovers. One reads on "
        "the last screen what happens next. Twelve steps at most in each."
    ),
    "steps": (
        '{"see": words, "near": words}, {"not_see": words}, {"press": words on it}, {"type": text, '
        '"in": its label}, {"key": "Escape"}, {"reload": true}, {"wait": ms}'
    ),
}
HABITS = [
    "Every field costs people. Leave it out, never ask twice, or say beside it why you need it.",
    "After an action, say what happened, who was told and what comes next. Asked is not done.",
    "Put this case's own reason beside the verdict, and the doubt beside the number.",
    "What people typed, chose or did survives a reload and a second action. Never card details. Any "
    "change can be undone, not only the last one.",
    "Where something waits for people, give them the means to do it (a message ready to send, who "
    "to ask), not only a box to tick. It can also be asked and waiting.",
    "Every list of choices has a way out for what fits none of them. Preselect the usual "
    "choice where it shows, never a place, person or category.",
    "Examples sit beside an empty field. Inside, they look filled in.",
    "What is urgent comes before what is big. Nothing that waits for them hides under 'fine'.",
    "Short beats complete: cut each block the tests don't need.",
]
BUILD = (
    "Build it, then call look with the page, the tests and a folder for pictures. Fix and look "
    "again until ok is true. Then open one picture, states.png: it has both sizes, the whole page "
    "and the screens your tests reached. As the client with ten seconds: what would they send back? Does a "
    "heading, count or button still say the old thing? Did errors break the layout? Fix what you "
    "find, look once more, and call note."
)
INSTRUCTIONS = (
    "Open UX (local trial). In this order: start (first the questions that may come up, then, called again with the ones that do, the worries to answer, and the sourced "
    "decisions an LLM tends to get wrong; when a hint under more fits your case better, get that "
    "page with example; component gives a whole component), look (opens your finished page and tests it), note "
    "(writes what you hand to the person). Never present your own judgment as a source's."
)


@dataclass(frozen=True)
class TrialCatalog:
    parts: dict[str, dict[str, Any]]
    stuck: list[dict[str, Any]]
    questions: dict[str, dict[str, Any]]
    gaps: dict[str, dict[str, Any]]
    rationales: dict[str, dict[str, Any]]
    reasons: dict[str, str]  # rule id -> the rationale that explains it
    looks: list[str]
    components: dict[str, dict[str, Any]]


def _read(path: Path) -> Any:
    if not path.is_file():
        raise CatalogError(f"The trial needs the draft catalog. Missing: {path.as_posix()}.")
    return json.loads(path.read_text(encoding="utf-8"))


def load_trial(settings: Settings | None = None) -> TrialCatalog:
    catalog = (settings or Settings.load(hosted=False)).catalog_path
    drafts = catalog / "drafts"
    topics = {row["id"]: row for row in _read(drafts / "rationale_topics.json")["topics"]}
    return TrialCatalog(
        parts={
            f"{c['id']}.{row['id']}": row
            for c in _read(drafts / "places.json")["containers"]
            for row in c["parts"]
        },
        stuck=_read(drafts / "stuck_points.json")["stuck_points"],
        questions={row["id"]: row for row in _read(drafts / "decisions.json")["decisions"]},
        gaps=_read(drafts / "llm_gaps.json")["answers"],
        rationales={f.stem: _read(f) for d in (catalog, drafts) for f in sorted((d / "rationale").glob("*.json"))},
        reasons={id: links[0]["rationale"] for id, links in _read(drafts / "rule_reasons.json")["rules"].items()},
        looks=[topics[topic]["rationales"][0] for topic in LOOKS],
        components={f.stem: _read(f) for f in sorted((catalog / "components").glob("*.json"))},
    )


def _lines(question: dict[str, Any]) -> list[dict[str, Any]]:
    head = [question["do"]] if "do" in question else []
    return head + [line for key in ("options", "unless", "avoid") for line in question.get(key, [])]


def _words(text: str) -> set[str]:
    """Word stems that carry a subject: 'gifts' and 'gift' count as one, 'their' not at all."""
    return {w.rstrip("s")[:5] for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in EMPTY}


def _closeness(trial: TrialCatalog, request: str) -> dict[str, float]:
    """How much each question is about what was asked. Rare words count more, the question's own twice."""
    seen_in = Counter(
        w for q in trial.questions.values() for w in _words(" ".join([q["question"], *(x["text"] for x in _lines(q))]))
    )
    rare = {w: math.log(1 + len(trial.questions) / n) for w, n in seen_in.items()}
    asked = _words(re.sub(r"\b(?:no|not|without)\s+\w+", " ", request.lower()))  # "no pickup" is not about pickup
    close = {}
    for qid, question in trial.questions.items():
        title = _words(question["question"]) & asked
        body = _words(" ".join(x["text"] for x in _lines(question))) & asked
        close[qid] = sum(rare[w] for w in title) * 2 + sum(rare[w] for w in body - title)
    return close


def _might_come_up(
    trial: TrialCatalog, names: Sequence[str], jobs: set[str], close: dict[str, float]
) -> list[dict[str, Any]]:
    """Questions LLMs tend to get wrong: those of this part's jobs, and near ones from any other job.

    Greedy: likely missed x how much it hurts x how close to the ask, and less for a second on one stuck point.
    Words can't tell whether a question fits the screen, so the agent says which do.
    """
    kinds = {name.split(".")[0] for name in names}
    at = {qid: p["id"] for p in trial.stuck for qid in p["questions"]}
    worth = {
        q["id"]: MISS[gap["got"]] * gap["weight"] * (ANY + close[q["id"]])
        for q in trial.questions.values()
        if q["job"] != LAYOUT and (gap := trial.gaps.get(q["id"])) and gap["weight"] > 1 and MISS[gap["got"]]
    }
    mine = {id for id in worth if trial.questions[id]["job"] in jobs}
    others = {id for id in worth if id not in mine and close[id]}
    if "ai_products" not in kinds:
        others = {id for id in others if not re.search(r"\bAI\b", trial.questions[id]["question"])}
    near = sorted(others, key=lambda id: (-worth[id], id))[:MAX_NEARBY]
    left = mine | set(near)
    picked: list[dict[str, Any]] = []
    used: Counter[str | None] = Counter()
    while left and len(picked) < MAX_ASKED:
        id = max(left, key=lambda q: (worth[q] * SAME_POINT ** used[at.get(q, q)], q))
        left.remove(id)
        used[at.get(id, id)] += 1
        picked.append(trial.questions[id])
    return picked


def _sources(line: dict[str, Any]) -> str:
    return ", ".join(dict.fromkeys(row["source"] for row in line["sources"]))


def _say(line: dict[str, Any]) -> str:
    when = f" (when: {line['when']})" if "when" in line else ""
    return f"{line['text']}{when} [{_sources(line)}]"


def _paper(rationale: dict[str, Any]) -> dict[str, str]:
    """Why it works, in the paper's own words."""
    quotes = [(words, work["source"]) for work in rationale["explainer"]["work"] for words in work["passages"]]
    # A passage cut inside brackets reads broken: take the first whole one.
    words, source = next((q for q in quotes if q[0].count("(") == q[0].count(")")), quotes[0])
    return {"words": words, "source": source}


def _why(trial: TrialCatalog, question: dict[str, Any]) -> dict[str, str] | None:
    found = next((trial.reasons[rule] for rule in question["rules"] if rule in trial.reasons), None)
    return _paper(trial.rationales[found]) if found else None


def _in_short(paper: dict[str, str]) -> str:
    return f"“{paper['words']}” ({paper['source'].split(', ')[0]})"


def _told(trial: TrialCatalog, question: dict[str, Any]) -> dict[str, Any]:
    why = _why(trial, question)
    return {**_decision(question), **({"why": _in_short(why)} if why else {})}


def _in_line(trial: TrialCatalog, question: dict[str, Any]) -> dict[str, str]:
    """The rule alone, with its reason unless look_for already gives that one."""
    given = {_in_short(_paper(trial.rationales[id])) for id in trial.looks}
    why = _told(trial, question).get("why")
    row = {"id": question["id"], "question": question["question"], "answer": _say(_lines(question)[0])}
    return {**row, **({"why": why} if why and why not in given else {})}


def _layout(trial: TrialCatalog) -> list[dict[str, Any]]:
    """The layout decisions LLMs miss and that hurt most. They fit every screen."""
    rows = [q for q in trial.questions.values() if q["job"] == LAYOUT and q["id"] in trial.gaps]
    worth = {q["id"]: MISS[trial.gaps[q["id"]]["got"]] * trial.gaps[q["id"]]["weight"] for q in rows}
    return sorted(rows, key=lambda q: -worth[q["id"]])[:MAX_LAYOUT]


def _components(trial: TrialCatalog, names: Sequence[str | None]) -> list[dict[str, Any]]:
    ids = dict.fromkeys(id for name in names if name for id in trial.parts[name].get("components", []))
    return [
        {
            "id": id,
            "use_when": row["apply_when"],
            "not_when": row["not_when"],
            "mixed_up_with": {other["id"]: other["why"] for other in row["vs"]},
        }
        for id in list(ids)[:MAX_COMPONENTS]
        for row in [trial.components[id]]
    ]


def component(trial: TrialCatalog, id: str) -> dict[str, Any]:
    return trial.components.get(id) or {"note": "No such component.", "ids": [*trial.components]}


def _decision(question: dict[str, Any]) -> dict[str, Any]:
    row: dict[str, Any] = {"id": question["id"], "question": question["question"]}
    if "do" in question:
        row["answer"] = _say(question["do"])
    for key in ("options", "unless", "avoid"):
        if key in question:
            row[key] = [_say(line) for line in question[key]]
    if pages := question.get("examples"):
        row["example"] = _page(pages[0])
        row["more"] = [{"page": p["page"], "hint": p["hint"]} for p in pages[1:]]
    return row


def _page(page: dict[str, Any]) -> dict[str, Any]:
    """One situation as the LLM gets it: no empty lists, and the quotes stay on the card."""
    shown = {key: [{k: v for k, v in e.items() if k not in ("source", "words")} for e in page[key]] for key in ("right", "wrong") if page[key]}
    return {"page": page["page"], "hint": page["hint"], "do": page["do"], "source": page["source"], **shown}


def example(trial: TrialCatalog, *, id: str, page: int) -> dict[str, Any]:
    question = trial.questions.get(id)
    if question is None:
        return {"note": f"No decision with the id {id}. Use an id from start."}
    pages = question.get("examples", [])
    for row in pages:
        if row["page"] == page:
            return {"id": id, "question": question["question"], **_page(row)}
    return {"note": "No such page.", "pages": [{"page": p["page"], "hint": p["hint"]} for p in pages]}


def card(trial: TrialCatalog, started: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """What the person sees: the same pack, with the sources' words and every page."""

    def line(row: dict[str, Any]) -> dict[str, Any]:
        quotes = [{"source": src["source"], **({"words": src["words"]} if "words" in src else {})} for src in row["sources"]]
        return {"text": row["text"], **({"when": row["when"]} if "when" in row else {}), "sources": quotes}

    def rule_of(told: dict[str, Any]) -> dict[str, Any]:
        question = trial.questions[told["id"]]
        rule: dict[str, Any] = {"question": question["question"], "examples": question.get("examples", [])}
        if "do" in question:
            rule["do"] = line(question["do"])
        rule |= {key: [line(x) for x in question[key]] for key in ("options", "unless", "avoid") if key in question}
        if why := _why(trial, question):
            rule["why"] = why
        return rule

    if "3_decisions" not in started:
        return {"rules": [], "layout": [], "look_for": [], "components": []}
    layout = started["4_layout"]
    return {
        "rules": [rule_of(told) for told in started["3_decisions"]["list"]],
        "layout": [rule_of(told) for told in [*layout["rules"], *layout["look_reads"]["list"]]],
        "look_for": [{"ask": row["ask"], "why": _paper(trial.rationales[row["id"]])} for row in layout["look_for"]],
        "components": [trial.components[row["id"]] for row in started.get("5_components", {}).get("list", [])],
    }


def _as_file(name: str, meta: dict[str, Any]) -> dict[str, str]:
    """The card as one HTML file, for chats that don't draw cards but do draw files."""
    data = json.dumps(meta, ensure_ascii=False).replace("<", "\\u003c")
    path = Path(tempfile.mkdtemp(prefix="open-ux-")) / name
    path.write_text(CARD.read_text(encoding="utf-8").replace(OWN, OWN.replace("null", data)), encoding="utf-8")
    return {"card": str(path)}


def _part(trial: TrialCatalog, name: str) -> str | None:
    same = [full for full in trial.parts if name in (full, full.split(".")[1])]
    return same[0] if len(same) == 1 else None


def start(
    trial: TrialCatalog, *, parts: list[str], request: str, come_up: Sequence[int] | None = None
) -> dict[str, Any]:
    names = [_part(trial, name) for name in parts]
    if not parts or len(parts) > MAX_PARTS or None in names:
        bad = [p for p, full in zip(parts, names, strict=True) if full is None]
        near = [n for n in trial.parts if any(b in n.split(".") for b in bad)]
        return {"note": f"Send one to {MAX_PARTS} of these names.", "parts": near or [*trial.parts]}
    jobs = {job for name in names if name for job in trial.parts[name]["jobs"]}
    close = _closeness(trial, request)
    might = _might_come_up(trial, [name for name in names if name], jobs, close)
    if come_up is None:
        return {"0_read_first": {"do": COME_UP, "questions": {n: q["question"] for n, q in enumerate(might, 1)}}}
    decisions = [q for n, q in enumerate(might, 1) if n in come_up][:MAX_DECISIONS]
    components = _components(trial, names)
    told = {q["id"] for q in decisions}
    of_jobs = [id for id, q in trial.questions.items() if q["job"] in jobs]
    asked = [id for id in sorted(of_jobs, key=lambda id: -close[id]) if close[id] and id not in told]
    return {
        "1_worries": {
            "do": WORRIES,
            "people_also_ask": [trial.questions[q]["question"] for q in asked[:MAX_QUESTIONS]],
        },
        "2_tests": TESTS,
        "3_decisions": {
            "about": "You said these come up, and LLMs often get them wrong. Follow each one. If an answer turns out to be about something else, such as a law for other goods, skip it and say so. Answer for all of them under rules.",
            "list": [_told(trial, q) for q in decisions],
        },
        "4_layout": {
            "rules": [_told(trial, q) for q in _layout(trial)],
            "look_for": [
                {"id": id, "ask": row["ask"], "why": _in_short(_paper(row))}
                for id in trial.looks
                for row in [trial.rationales[id]]
            ],
            "look_reads": {
                "about": "Design with these too. look reads off the page, at both sizes, whether you used them. Use each, or skip it with your reason.",
                "list": [
                    _in_line(trial, trial.questions[id])
                    for id in MEASURED
                    if id not in {q["id"] for q in _layout(trial)}
                ],
            },
        },
        **({"5_components": {"about": COMPONENTS, "list": components}} if components else {}),
        "6_habits": HABITS,
        "7_build": BUILD,
    }


def _answers(tests: str) -> dict[str, dict[str, Any]]:
    """What the LLM says it did with each rule: exactly one of shows, unseen, looks or skip."""
    rows = json.loads(Path(tests).read_text(encoding="utf-8")).get("rules") or {}
    return {
        id: row
        for id, row in rows.items()
        if isinstance(row, dict) and len(row) == 1 and any(row.get(key) for key in ("shows", "unseen", "looks", "skip"))
    }


async def look(
    page: str, tests: str, pictures: str | None = None, *, given: Sequence[str] = ()
) -> dict[str, Any]:
    command = ["node", str(LOOK), page, tests, *(["--shots", pictures] if pictures else [])]
    for path in (page, tests):
        if not Path(path).is_file():
            return {"ok": False, "note": f"No file at {path}. Send full paths."}
    process = await asyncio.create_subprocess_exec(
        *command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    try:
        out, err = await asyncio.wait_for(process.communicate(), LOOK_TIMEOUT)
    except TimeoutError:
        process.kill()
        return {"ok": False, "note": f"The page did not settle within {LOOK_TIMEOUT} seconds."}
    if process.returncode not in (0, 1):
        return {"ok": False, "note": f"Could not look at it: {err.decode()[:300]}"}
    seen = json.loads(out)
    answers = _answers(tests)
    read = seen["advice"]
    silent = [id for id in given if id not in answers]
    skipped = {id for id, answer in answers.items() if "skip" in answer}
    unused = [
        f"{id}: {read[id]['saw']}" for id in given if id in read and not read[id]["used"] and id not in skipped
    ]
    if silent or unused:
        found = {"rules_not_answered": silent, "advice_not_used": unused}
        seen = {"ok": False, **{k: v for k, v in found.items() if v}, **{k: v for k, v in seen.items() if k != "ok"}}
    return seen


def _outcome(id: str, seen: dict[str, Any], answer: dict[str, Any]) -> tuple[str, str] | None:
    """Was it followed? page: the page shows it. said: the agent says so. skip: left out, and why."""
    read = seen["advice"].get(MEASURED_LOOKS.get(id, id))
    if read and read["used"]:
        return "page", read["saw"]
    if "skip" in answer:
        return "skip", answer["skip"]
    if id in seen.get("rules_found", {}):
        return "page", f"“{seen['rules_found'][id]}”"
    return next((("said", answer[key]) for key in ("looks", "unseen") if key in answer), None)


def _read_as(answer: dict[str, Any] | None) -> dict[str, str]:
    """The agent's own answer for it: the sign that it read this one."""
    if not answer:
        return {}
    [said] = answer.values()
    return {"answer": " · ".join(said) if isinstance(said, list) else said}


def _area(id: str) -> str:
    return MEASURED.get(id, "Hierarchy" if id.startswith(LAYOUT) else "Content")


def _results(
    trial: TrialCatalog, tests: str, seen: dict[str, Any], explained: dict[str, str], given: Sequence[str]
) -> dict[str, Any]:
    """What the agent read (it answered for it), and followed (with what shows it). For the person."""
    answers = _answers(tests)
    citations: list[dict[str, Any]] = []
    carried: dict[str, list[dict[str, Any]]] = {}  # rationale id -> the citations it came with
    outcomes = {id: _outcome(id, seen, answers.get(id, {})) for id in dict.fromkeys([*given, *answers])}
    for id, outcome in outcomes.items():
        if not outcome or id not in trial.questions:
            continue
        question = trial.questions[id]
        first = _lines(question)[0]
        row = {"area": _area(id), "question": question["question"], "rule": first["text"], "source": _sources(first)}
        citations.append({**row, **_read_as(answers.get(id)), "status": outcome[0], "text": outcome[1]})
        if reason := next((trial.reasons[rule] for rule in question["rules"] if rule in trial.reasons), None):
            carried.setdefault(reason, []).append(citations[-1])
    rationales = []
    for id in dict.fromkeys([*(id for id in outcomes if id in trial.rationales), *carried]):
        status, text = outcomes.get(id) or (None, "")
        if not status:  # it came with a citation: used when that one was
            rows = carried.get(id, [])
            status = next((s for s in ("page", "said", "skip") if any(r["status"] == s for r in rows)), None)
            text = "With: " + " ".join(r["question"] for r in rows if r["status"] == status)
        if status:
            paper = _paper(trial.rationales[id])
            title = {"question": trial.rationales[id]["title"], "rule": f"“{paper['words']}”", "source": paper["source"]}
            rationales.append({"area": "Rationale", **title, **_read_as(answers.get(id)), "status": status, "text": text})
    return {"rules": [*citations, *rationales], "tried": seen["passed"], "known": list(explained.values())}


def _open_problems(seen: dict[str, Any], explained: dict[str, str]) -> list[str]:
    names = [
        *(row for key in ("nobody_asks", "not_in_first_view", "torn_apart") for row in seen.get(key, [])),
        *(row["test"] for row in seen.get("failed_tests", [])),
        *(row["problem"] for row in seen.get("problems", [])),
    ]
    return [name for name in names if not explained.get(name, "").strip()]


def _asks(tests: str) -> list[str]:
    rows = json.loads(Path(tests).read_text(encoding="utf-8")).get("ask", [])
    return [f"- {row['ask'].strip()} *For now the page says: “{row['page_says'].strip()}”*" for row in rows]


async def note(
    trial: TrialCatalog,
    *,
    page: str,
    tests: str,
    decided: list[dict[str, str]],
    explained: dict[str, str] | None = None,
    given: Sequence[str] = (),
) -> dict[str, Any]:
    """The note for the person. Sources come from the catalog by id, never from the caller."""
    explained = explained or {}
    unknown = [row["id"] for row in decided if row.get("id") and row["id"] not in trial.questions]
    if unknown or not decided:
        return {"ready": False, "fix": f"Send decided. Ids not in the catalog: {unknown}."}
    seen = await look(page, tests, given=given)
    if "note" in seen:
        return {"ready": False, "fix": seen["note"]}
    if rules := [*seen.get("rules_not_answered", []), *seen.get("rules_not_shown", []), *seen.get("advice_not_used", [])]:
        return {"ready": False, "fix": "Follow these rules on the page, or say under rules why you skip them.", "open": rules}
    if still := _open_problems(seen, explained):
        return {"ready": False, "fix": "Still failing. Fix it, or say why in explained.", "open": still}
    lines = []
    compare = {}
    for row in decided:
        source = ""
        if row.get("id"):
            question = trial.questions[row["id"]]
            source = f" *({_sources(_lines(question)[0])})*"
            compare[row["what"]] = [line["text"] for line in _lines(question)]
        lines.append(f"- {row['what'].strip()}{source}")
    asks = _asks(tests)
    known = [f"- Known problem: {why.strip()}" for why in explained.values()]
    tried = f"I opened the page and tried {len(seen['passed'])} things people will do or ask. They work."
    left_out: list[str] = []
    while True:
        text = "\n".join(
            ["**What I decided for the people using it**", *lines, "", "**Yours to decide**", *asks, *known, "", tried]
        )
        count = len(re.sub(r"[*-]", " ", text).split())
        if count <= MAX_NOTE_WORDS:
            break
        if len(asks) <= MIN_LINES and len(lines) <= MIN_LINES:
            return {"ready": False, "fix": f"{count} words, {MAX_NOTE_WORDS} at most. Keep what matters."}
        left_out.append((asks if len(asks) >= len(lines) else lines).pop())
    return {
        "ready": True,
        "note": text,
        "results": _results(trial, tests, seen, explained, given),
        **({"left_out": left_out} if left_out else {}),
        "before_you_send": {
            "do": "A line with a source may say no more than the source does. If one does, reword it or drop its id, and call note again.",
            "sources_say": compare,
        },
    }


def create_trial_mcp(settings: Settings | None = None) -> FastMCP:
    trial = load_trial(settings)
    mcp = FastMCP(name="Open UX trial", instructions=INSTRUCTIONS, version=__version__)
    given: list[str] = []  # the rules the last start handed out: look and note want an answer for each
    groups: dict[str, list[str]] = {}
    for name in trial.parts:
        groups.setdefault(name.split(".")[0], []).append(name.split(".")[1])
    names = "; ".join(f"{c}: {', '.join(rows)}" for c, rows in groups.items())
    page_field = Field(description="Full path of the finished HTML page.")
    tests_field = Field(description="Full path of your tests file.")

    @mcp.resource(CARD_URI, name="Pack card", app=AppConfig(prefers_border=False))
    def pack_card() -> str:
        """Shows the person the rules their agent was given, and later what became of each."""
        return CARD.read_text(encoding="utf-8")

    @mcp.tool(name="start", app=AppConfig(resource_uri=CARD_URI))
    def start_tool(
        ctx: Context,
        parts: Annotated[
            list[str],
            Field(description=f"One to {MAX_PARTS}, as container.part, closest first. {names}"),
        ],
        request: Annotated[str, Field(description="What was asked, with the facts, in short.")],
        come_up: Annotated[
            list[int] | None,
            Field(description="Leave out the first time. Then: the numbers of the questions that come up in this work."),
        ] = None,
    ) -> ToolResult:
        """Before you design: whose worries to answer, how to test for them, and what LLMs get wrong here."""
        pack = start(trial, parts=parts, request=request, come_up=come_up)
        if "3_decisions" not in pack:
            return ToolResult(structured_content=pack)
        layout = pack.get("4_layout", {"rules": [], "look_reads": {"list": []}, "look_for": []})
        given[:] = [
            row["id"]
            for row in [
                *pack.get("3_decisions", {}).get("list", []),
                *layout["rules"],
                *layout["look_reads"]["list"],
                *layout["look_for"],
            ]
        ]
        shown = card(trial, pack)
        meta = {"open-ux/asked": request.strip(), "open-ux/pack": shown}
        if shown["rules"] and not ctx.client_supports_extension(UI_EXTENSION_ID):
            pack["8_show"] = {"do": f"Now, before you design: {SEND}", **_as_file("the-pack.html", meta)}
        return ToolResult(structured_content=pack, meta=meta)

    @mcp.tool(name="example")
    def example_tool(
        id: Annotated[str, Field(description="The decision's id, from start.")],
        page: Annotated[int, Field(description="The page whose hint fits your case.")],
    ) -> dict[str, Any]:
        """Another situation for a decision from start: what to do there, with right and wrong."""
        return example(trial, id=id, page=page)

    @mcp.tool(name="component")
    def component_tool(
        id: Annotated[str, Field(description="The component's id, from start, or any other you consider.")],
    ) -> dict[str, Any]:
        """A component's whole record: when to use it, variants, states, accessibility and keyboard."""
        return component(trial, id)

    @mcp.tool(name="look")
    async def look_tool(
        page: Annotated[str, page_field],
        tests: Annotated[str, tests_field],
        pictures: Annotated[
            str | None, Field(description="Folder for states.png (the one to open) and both final screenshots.")
        ] = None,
    ) -> dict[str, Any]:
        """Opens the page, walks your tests, presses every button and measures. Repeat until ok."""
        return await look(page, tests, pictures, given=given)

    @mcp.tool(name="note", app=AppConfig(resource_uri=CARD_URI))
    async def note_tool(
        ctx: Context,
        page: Annotated[str, page_field],
        tests: Annotated[str, tests_field],
        decided: Annotated[
            list[dict[str, str]],
            Field(description="Three to five, most important first: {what: under ten plain words, id: decision id if sourced}."),
        ],
        explained: Annotated[
            dict[str, str] | None,
            Field(description="A test or problem you leave failing, to why."),
        ] = None,
    ) -> ToolResult:
        """The short note you hand over with the page. Looks once more, and adds the sources itself."""
        done = await note(trial, page=page, tests=tests, decided=decided, explained=explained, given=given)
        results = done.pop("results", None)
        meta = {"open-ux/results": results}
        if results and results["rules"] and not ctx.client_supports_extension(UI_EXTENSION_ID):
            done["show"] = {"do": f"With the page: {SEND}", **_as_file("harness-verdict.html", meta)}
        return ToolResult(structured_content=done, meta=meta)

    return mcp
