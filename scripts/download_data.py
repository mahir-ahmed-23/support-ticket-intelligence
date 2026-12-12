"""Fetch public Bugzilla issues and reconstruct their original titles.

The local search cache includes unredacted summaries. The modelling file
replaces email addresses and URLs in reconstructed titles.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = [
    {"name": "Layout", "team": "Rendering"},
    {"name": "Graphics", "team": "Rendering"},
    {"name": "Networking", "team": "Connectivity"},
    {"name": "JavaScript Engine", "team": "Runtime"},
    {"name": "Audio/Video: Playback", "team": "Media"},
]
YEARS = (2021, 2022, 2023, 2024)
BASE = "https://bugzilla.mozilla.org/rest/bug"


def fetch(url: str) -> dict:
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "SupportDeskEducationalBenchmark/1.0"}
            )
            with urllib.request.urlopen(req, timeout=60) as response:
                return json.load(response)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))
    raise RuntimeError("Unreachable")


def clean_title(value: str) -> str:
    value = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", " EMAIL ", value)
    value = re.sub(r"https?://\S+", " URL ", value)
    return re.sub(r"\s+", " ", value).strip()


def cohort(category: str, year: int, limit: int) -> list[dict]:
    params = {
        "product": "Core",
        "component": category,
        "creation_time": f"{year}-01-01T00:00:00Z",
        "f1": "creation_ts",
        "o1": "lessthan",
        "v1": f"{year + 1}-01-01",
        "include_fields": "id,summary,component,creation_time,dupe_of",
        "limit": limit,
        "order": "bug_id",
    }
    bugs = fetch(BASE + "?" + urllib.parse.urlencode(params)).get("bugs", [])
    return [
        b
        for b in bugs
        if str(b["creation_time"]).startswith(str(year)) and b["component"] == category
    ]


def original_titles(batch: list[dict]) -> list[dict]:
    ids = [b["id"] for b in batch]
    url = f"{BASE}/{ids[0]}/history?" + urllib.parse.urlencode({"ids": ids[1:]}, doseq=True)
    histories = {b["id"]: b["history"] for b in fetch(url).get("bugs", [])}
    result = []
    for bug in batch:
        if bug["id"] not in histories:
            continue  # Missing history is excluded, never silently treated as original.
        title = bug["summary"]
        edits = 0
        for event in sorted(histories[bug["id"]], key=lambda x: x.get("when", ""), reverse=True):
            for change in reversed(event.get("changes", [])):
                if change.get("field_name") in {"summary", "short_desc"}:
                    title = change.get("removed", "")
                    edits += 1
        result.append(
            {
                "id": bug["id"],
                "title": clean_title(title),
                "category": bug["component"],
                "created_at": bug["creation_time"],
                "dupe_of": bug.get("dupe_of"),
                "summary_edits_reversed": edits,
            }
        )
    return result


def history_cache_key(batch: list[dict]) -> str:
    """Invalidate reconstructed rows when labels or the search snapshot change.

    An ID-only key would combine a new search with old cached category labels.
    The version prefix also keeps older ID-only caches out of this workflow.
    """
    snapshot = [
        {key: bug.get(key) for key in ("id", "summary", "component", "creation_time", "dupe_of")}
        for bug in batch
    ]
    encoded = json.dumps(snapshot, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return "v2_" + hashlib.sha256(encoded).hexdigest()[:20]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-category-year", type=int, default=250)
    args = parser.parse_args()
    if not 1 <= args.per_category_year <= 250:
        parser.error("Choose 1–250 issues per component per year.")
    cache = ROOT / "data" / "raw" / "api_cache"
    cache.mkdir(parents=True, exist_ok=True)
    bugs = []
    jobs = [(c["name"], y, args.per_category_year) for c in CATEGORIES for y in YEARS]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for (cat, year, _), rows in zip(jobs, pool.map(lambda j: cohort(*j), jobs)):
            bugs.extend(rows)
            print(f"Cohort {year} {cat}: {len(rows)}", flush=True)
    bugs = sorted({b["id"]: b for b in bugs}.values(), key=lambda b: b["id"])
    # Keep unredacted search results outside the release.
    (cache / "search.json").write_text(json.dumps(bugs), encoding="utf-8")
    batches = [bugs[i : i + 75] for i in range(0, len(bugs), 75)]
    clean = []

    def work(batch):
        key = history_cache_key(batch)
        file = cache / f"original_{key}.json"
        if file.exists():
            return json.loads(file.read_text(encoding="utf-8"))
        rows = original_titles(batch)
        file.write_text(json.dumps(rows), encoding="utf-8")
        return rows

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for index, rows in enumerate(pool.map(work, batches), 1):
            clean.extend(rows)
            print(f"Original-title batch {index}/{len(batches)}: {len(rows)}", flush=True)
    clean.sort(key=lambda b: (b["created_at"], b["id"]))
    output = ROOT / "data" / "bugzilla_titles.jsonl"
    output.write_text("".join(json.dumps(row) + "\n" for row in clean), encoding="utf-8")
    metadata = {
        "source": "Mozilla Bugzilla public API",
        "source_url": BASE,
        "selection": f"First up to {args.per_category_year} issues by ID in each component and calendar year 2021–2024; balanced bounded benchmark, not a random production sample",
        "downloaded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "rows_searched": len(bugs),
        "rows_with_history": len(clean),
        "missing_history_excluded": len(bugs) - len(clean),
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "fields_retained": list(clean[0]) if clean else [],
        "title_edits_reversed": sum(r["summary_edits_reversed"] for r in clean),
    }
    (ROOT / "data" / "download_metadata.json").write_text(json.dumps(metadata, indent=2))
    (ROOT / "artifacts").mkdir(exist_ok=True)
    (ROOT / "artifacts" / "taxonomy.json").write_text(json.dumps(CATEGORIES, indent=2))
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
