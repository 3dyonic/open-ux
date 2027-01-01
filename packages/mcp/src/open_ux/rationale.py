"""Rationale catalog: why a design choice works. Never a cited rule, never on a pack."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from open_ux.catalog_error import CatalogError
from open_ux.components import ComponentRegistry
from open_ux.jobs import JobTree
from open_ux.settings import Settings

OPEN_LICENSES = frozenset({"CC BY 3.0", "CC BY 4.0"})

_TEXT_KEYS = ("id", "title", "claim", "ask", "used_for", "not_for")
_LIST_KEYS = ("keywords", "constructs")
_RECORD_KEYS = frozenset({*_TEXT_KEYS, *_LIST_KEYS, "provenance", "explainer", "links"})
_WORK_KEYS = ("source", "url", "full_text", "license")


@dataclass(frozen=True)
class RationaleCatalog:
    records: dict[str, dict[str, Any]]

    @property
    def ids(self) -> frozenset[str]:
        return frozenset(self.records)


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_text_list(value: Any) -> bool:
    return isinstance(value, list) and all(_is_text(item) for item in value)


def _validate_work(rid: str, work: Any) -> None:
    if not isinstance(work, list) or not work:
        raise CatalogError(f"Rationale {rid!r} needs at least one source.")
    for row in work:
        if not isinstance(row, dict) or not all(_is_text(row.get(k)) for k in _WORK_KEYS):
            raise CatalogError(f"Rationale {rid!r} source needs {list(_WORK_KEYS)}.")
        if row["license"] not in OPEN_LICENSES:
            raise CatalogError(
                f"Rationale {rid!r} source license {row['license']!r} is not open."
            )
        if not row.get("passages") or not _is_text_list(row["passages"]):
            raise CatalogError(f"Rationale {rid!r} source needs the exact passage.")


def validate_record(record: Any, expected_id: str) -> dict[str, Any]:
    if not isinstance(record, dict) or record.get("id") != expected_id:
        raise CatalogError(f"Rationale record does not match registry id {expected_id!r}.")
    if set(record) != _RECORD_KEYS:
        odd = sorted(set(record) ^ _RECORD_KEYS)
        raise CatalogError(f"Rationale {expected_id!r} has missing or unknown keys: {odd}.")
    if not all(_is_text(record[key]) for key in _TEXT_KEYS):
        raise CatalogError(f"Rationale {expected_id!r} has an empty text field.")
    if not all(record[key] and _is_text_list(record[key]) for key in _LIST_KEYS):
        raise CatalogError(f"Rationale {expected_id!r} has an empty list field.")
    provenance, explainer, links = (
        record["provenance"],
        record["explainer"],
        record["links"],
    )
    if not isinstance(provenance, dict) or not _is_text(provenance.get("primary")):
        raise CatalogError(f"Rationale {expected_id!r} needs provenance.primary.")
    if not isinstance(explainer, dict) or not _is_text(explainer.get("body")):
        raise CatalogError(f"Rationale {expected_id!r} needs explainer.body.")
    if not _is_text(explainer.get("limits")):
        raise CatalogError(f"Rationale {expected_id!r} needs explainer.limits.")
    _validate_work(expected_id, explainer.get("work"))
    if not isinstance(links, dict) or set(links) != {"job", "rule", "applies_to"}:
        raise CatalogError(f"Rationale {expected_id!r} links need job, rule, applies_to.")
    if not isinstance(links["job"], list) or not links["job"]:
        raise CatalogError(f"Rationale {expected_id!r} needs at least one job link.")
    if not all(isinstance(job, dict) for job in links["job"]):
        raise CatalogError(f"Rationale {expected_id!r} job links must be objects.")
    if not _is_text_list(links["rule"]) or not _is_text_list(links["applies_to"]):
        raise CatalogError(f"Rationale {expected_id!r} links must be lists of ids.")
    return record


def _read(path: Path) -> Any:
    if not path.is_file():
        raise CatalogError(f"Rationale file missing: {path.as_posix()}.")
    return json.loads(path.read_text(encoding="utf-8"))


def load_rationale(settings: Settings | None = None) -> RationaleCatalog:
    settings = settings or Settings.load()
    registry = settings.catalog_path / "rationale.json"
    if not registry.is_file():
        return RationaleCatalog(records={})
    data = _read(registry)
    rows = data.get("rationale") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise CatalogError("catalog/rationale.json must be {rationale: [...]}.")
    records: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"id", "title", "path"}:
            raise CatalogError("Rationale registry rows must be {id, title, path}.")
        if row["id"] in records:
            raise CatalogError(f"Duplicate rationale id {row['id']!r}.")
        record = _read(settings.catalog_path / row["path"])
        records[row["id"]] = validate_record(record, row["id"])
    return RationaleCatalog(records=records)


def validate_rationale_links(
    rationale: RationaleCatalog,
    tree: JobTree,
    guidelines: list[dict[str, Any]],
    components: ComponentRegistry,
) -> None:
    """Every link must resolve, and a rationale id must never double as a rule id."""
    leaves = {
        (card.id, leaf.id)
        for card in tree.cards
        for facet in card.facets
        for leaf in facet.leaves
    }
    rules = {guideline["id"] for guideline in guidelines}
    for rid, record in rationale.records.items():
        if rid in rules:
            raise CatalogError(f"Rationale id {rid!r} is also a rule id.")
        links = record["links"]
        for job in links["job"]:
            if (job.get("card"), job.get("leaf")) not in leaves:
                raise CatalogError(f"Rationale {rid!r} job link {job} does not exist.")
        for gid in links["rule"]:
            if gid not in rules:
                raise CatalogError(f"Rationale {rid!r} rule link {gid!r} does not exist.")
        for cid in links["applies_to"]:
            if cid not in components.ids:
                raise CatalogError(f"Rationale {rid!r} component {cid!r} does not exist.")
