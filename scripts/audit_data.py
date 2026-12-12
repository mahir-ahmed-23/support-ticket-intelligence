"""Audit the downloaded cohort and remove duplicate leakage across calendar splits."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors

ROOT = Path(__file__).resolve().parents[1]


def normalize(text: str) -> str:
    text = re.sub(r"\b(?:0x)?[0-9a-f]{8,}\b", " ID ", text.lower())
    text = re.sub(r"\d+", " N ", text)
    return " ".join(re.findall(r"[a-z]+", text.lower()))


def prepare() -> tuple[pd.DataFrame, dict]:
    source = ROOT / "data" / "bugzilla_titles.jsonl"
    df = pd.read_json(source, lines=True)
    original_count = len(df)
    df = df[df.title.fillna("").map(lambda x: len(str(x).split()) >= 3)].copy()
    df.sort_values(["created_at", "id"], inplace=True)
    df.reset_index(drop=True, inplace=True)
    parents = list(range(len(df)))

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    def union(a, b):
        ra, rb = root(a), root(b)
        parents[max(ra, rb)] = min(ra, rb)

    ids = {int(row.id): i for i, row in df.iterrows()}
    seen_norm, seen_external = {}, {}
    for i, row in df.iterrows():
        norm = normalize(row.title)
        if norm in seen_norm:
            union(i, seen_norm[norm])
        else:
            seen_norm[norm] = i
        if pd.notna(row.dupe_of) and row.dupe_of:
            target = int(row.dupe_of)
            if target in ids:
                union(i, ids[target])
            if target in seen_external:
                union(i, seen_external[target])
            else:
                seen_external[target] = i
    # Unsupervised title similarity is used only for deduplication, not model fitting.
    chars = TfidfVectorizer(
        analyzer="char_wb", ngram_range=(3, 5), min_df=2, max_features=40000
    ).fit_transform(df.title.map(normalize))
    neighbors = NearestNeighbors(metric="cosine", n_neighbors=min(6, len(df))).fit(chars)
    distances, indices = neighbors.kneighbors(chars)
    near_edges = 0
    for i, (dist, idx) in enumerate(zip(distances, indices)):
        for d, j in zip(dist, idx):
            if j != i and d <= 0.08:
                union(i, int(j))
                near_edges += 1
    df["group"] = [root(i) for i in range(len(df))]
    conflicts = df.groupby("group").category.nunique()
    conflict_groups = set(conflicts[conflicts > 1].index)
    conflict_rows = int(df.group.isin(conflict_groups).sum())
    df = df[~df.group.isin(conflict_groups)].copy()
    before_group = len(df)
    df = df.drop_duplicates("group", keep="first").copy()
    df["split"] = (
        df.created_at.astype(str)
        .str[:4]
        .map({"2021": "train", "2022": "train", "2023": "validation", "2024": "test"})
    )
    assert df.split.notna().all()
    counts = pd.crosstab(df.category, df.split).to_dict(orient="index")
    if any(
        counts[c].get(split, 0) < 30 for c in counts for split in ["train", "validation", "test"]
    ):
        raise ValueError(
            "Insufficient category support in chronological split. Revise dataset selection."
        )
    audit = {
        "source_rows": original_count,
        "too_short_excluded": original_count - len(parents),
        "conflicting_duplicate_rows_excluded": conflict_rows,
        "duplicate_group_extra_rows_excluded": before_group - len(df),
        "near_duplicate_edges_detected": near_edges,
        "deduplication": "Known duplicate links + normalized exact titles + top-six character n-gram neighbors at cosine similarity >=0.92; conflicting-label groups removed; earliest representative retained globally",
        "remaining_rows": len(df),
        "category_split_counts": counts,
        "split_counts": df.split.value_counts().to_dict(),
        "title_edits_reversed": int(df.summary_edits_reversed.sum()),
        "input_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "limitations": [
            "Bounded first-by-ID sample per component/year is not a random production population.",
            "Five selected component classes; no claim of coverage for every issue type.",
            "Deduplication reduces leakage but cannot guarantee all related issue families are found.",
            "Retrospective current component labels may reflect later triage; original summary text is reconstructed from history.",
            "A title-only model discards useful description detail deliberately to control submission-time leakage.",
        ],
    }
    return df, audit


def main():
    df, audit = prepare()
    out = ROOT / "data" / "prepared_titles.csv"
    df[["id", "title", "category", "created_at", "split"]].to_csv(out, index=False)
    (ROOT / "artifacts" / "data_audit.json").write_text(json.dumps(audit, indent=2))
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
