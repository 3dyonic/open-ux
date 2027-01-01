"""Check each rationale passage and license against the live paper (Europe PMC)."""

from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RECORDS = Path(__file__).resolve().parents[1] / "catalog" / "rationale"
API = "https://www.ebi.ac.uk/europepmc/webservices/rest/{}/fullTextXML"
CROSSREF = "https://api.crossref.org/works/{}"


def squash(text: str) -> str:
    return re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", "", text)))


def fetch(url: str, tries: int = 4) -> str:
    """The service returns occasional 500s, so retry before reporting."""
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=20) as response:
                return response.read().decode("utf-8")
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(1 + attempt)
    raise AssertionError("unreachable")


def states_license(xml: str, work: dict) -> bool:
    """Older papers name CC BY without a version, so ask the publisher's Crossref record."""
    wanted = f"creativecommons.org/licenses/by/{work['license'].removeprefix('CC BY ')}"
    if wanted in xml:
        return True
    try:
        record = json.loads(fetch(CROSSREF.format(work["url"].removeprefix("https://doi.org/"))))
    except OSError:
        return False
    return any(wanted in row.get("URL", "") for row in record["message"].get("license", []))


def check(job: tuple[str, dict]) -> list[str]:
    rid, work = job
    pmcid = work["full_text"].rstrip("/").rsplit("/", 1)[-1]
    try:
        xml = fetch(API.format(pmcid))
    except OSError as error:
        return [f"{rid}: could not open {pmcid}: {error}"]
    problems = []
    if not states_license(xml, work):
        problems.append(f"{rid}: {pmcid} does not state {work['license']}")
    if work["url"].removeprefix("https://doi.org/") not in xml:
        problems.append(f"{rid}: {pmcid} does not carry {work['url']}")
    text = squash(xml)
    for passage in work["passages"]:
        if squash(passage) not in text:
            problems.append(f"{rid}: passage not found: {passage[:70]}")
    return problems


def main() -> int:
    jobs = [
        (path.stem, work)
        for path in sorted(RECORDS.glob("*.json"))
        for work in json.loads(path.read_text(encoding="utf-8"))["explainer"]["work"]
    ]
    with ThreadPoolExecutor(4) as pool:
        problems = [line for lines in pool.map(check, jobs) for line in lines]
    print("\n".join(problems) or f"{len(jobs)} sources: passages and licenses match.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
