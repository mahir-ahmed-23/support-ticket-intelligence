"""Verify the frozen-feature benchmark offline, optionally refitting its classifier.

This verifies the classifier stage, not acquisition, original-title reconstruction,
vectorizer fitting, or the keyword baseline, which need the source-text pipeline.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.sparse import load_npz
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def close(actual, expected, label):
    if actual is None or expected is None:
        require(actual is None and expected is None, f"{label} does not match.")
    else:
        require(
            bool(np.isclose(actual, expected, rtol=0, atol=1e-9)),
            f"{label} does not reproduce: {actual} vs {expected}",
        )


def metrics(labels, predictions):
    return {
        "accuracy": float(accuracy_score(labels, predictions)),
        "macro_f1": float(f1_score(labels, predictions, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(labels, predictions, average="weighted", zero_division=0)),
    }


def verify(base: Path, retrain=False):
    report = json.loads((base / "model_report.json").read_text(encoding="utf-8"))
    manifest = pd.read_csv(base / "cohort_manifest.csv")
    bundle = joblib.load(base / "classifier.joblib")  # Trusted release artefact only.
    pipeline = bundle["pipeline"]
    require(bundle["model_version"] == report["model_version"], "Model and report versions differ.")
    close(bundle["threshold"], report["threshold"], "Runtime threshold")
    require(manifest.id.is_unique, "Source IDs repeat across the manifest.")
    require(
        manifest.original_title_sha256.is_unique, "Exact title hashes repeat across the manifest."
    )
    expected_splits = manifest.created_at.str[:4].map(
        {"2021": "train", "2022": "train", "2023": "validation", "2024": "test"}
    )
    require(expected_splits.equals(manifest.split), "Dates do not match the stated calendar split.")
    require(manifest.title_word_count.ge(0).all(), "Invalid title word counts.")
    subsets = {
        split: manifest[manifest.split == split].reset_index(drop=True)
        for split in ("train", "validation", "test")
    }
    features = {split: load_npz(base / f"benchmark_features_{split}.npz") for split in subsets}
    for split, subset in subsets.items():
        matrix = features[split]
        require(
            matrix.shape == (len(subset), len(pipeline["tfidf"].vocabulary_)),
            f"{split} feature dimensions do not match manifest/vectorizer.",
        )
        require(
            np.isfinite(matrix.data).all() and (matrix.data >= 0).all(),
            f"Invalid {split} feature values.",
        )
        count_name = "training_rows" if split == "train" else split + "_rows"
        require(
            len(subset) == report["data_summary"][count_name], f"{split} count differs from report."
        )
    train, val, test = [subsets[s] for s in ("train", "validation", "test")]
    model = pipeline["classifier"]
    if retrain:
        candidates = []
        for trial in report["evaluation"]["hyperparameter_trials"]:
            candidate = LogisticRegression(C=trial["C"], max_iter=1200, random_state=42)
            candidate.fit(features["train"], train.category)
            results = metrics(val.category, candidate.predict(features["validation"]))
            for key, value in results.items():
                close(value, trial[key], f"Validation C={trial['C']} {key}")
            candidates.append((results["macro_f1"], candidate))
        model = max(candidates, key=lambda item: item[0])[1]
    close(model.C, report["evaluation"]["selected_C"], "Selected C")
    classes = list(model.classes_)
    require(
        classes == bundle["classes"] == report["data_summary"]["categories"],
        "Category order differs between model and report.",
    )

    # Reselect the review threshold from validation only, using the documented gates.
    vp = model.predict_proba(features["validation"])
    vpred = model.classes_[vp.argmax(axis=1)]
    vknown = np.diff(features["validation"].tocsr().indptr)
    trials = report["evaluation"]["threshold_trials"]
    for trial in trials:
        mask = (
            (vp.max(axis=1) >= trial["threshold"])
            & (vknown >= 2)
            & (val.title_word_count.to_numpy() >= 3)
        )
        require(int(mask.sum()) == trial["count"], "Validation suggestion count differs.")
        close(float(mask.mean()), trial["coverage"], "Validation coverage")
        precision = (
            float((vpred[mask] == val.category.to_numpy()[mask]).mean()) if mask.any() else None
        )
        close(precision, trial["precision"], "Validation suggestion correctness")
    eligible = [t for t in trials if t["count"] >= 50 and t["precision"] >= 0.8]
    if eligible:
        selected = max(eligible, key=lambda t: t["coverage"])
    else:
        eligible = [t for t in trials if t["count"] >= 50]
        require(bool(eligible), "No supported validation threshold.")
        selected = max(eligible, key=lambda t: (t["precision"], t["coverage"]))
    close(selected["threshold"], report["threshold"], "Validation-selected threshold")

    prob = model.predict_proba(features["test"])
    pred = model.classes_[prob.argmax(axis=1)]
    known = np.diff(features["test"].tocsr().indptr)
    accepted = (
        (prob.max(axis=1) >= report["threshold"])
        & (known >= 2)
        & (test.title_word_count.to_numpy() >= 3)
    )
    actual = metrics(test.category, pred)
    actual.update(
        {
            "review_coverage": float(accepted.mean()),
            "recommendation_precision": float(
                (pred[accepted] == test.category.to_numpy()[accepted]).mean()
            )
            if accepted.any()
            else None,
            "human_review_rate": float((~accepted).mean()),
            "suggestions_count": int(accepted.sum()),
        }
    )
    for name, value in actual.items():
        close(value, report["metrics"][name], name)
    class_report = classification_report(test.category, pred, output_dict=True, zero_division=0)
    require(
        [r["category"] for r in report["per_class"]] == classes,
        "Per-class report categories differ.",
    )
    for row in report["per_class"]:
        for field, metric in (
            ("precision", "precision"),
            ("recall", "recall"),
            ("f1", "f1-score"),
            ("support", "support"),
        ):
            close(class_report[row["category"]][metric], row[field], f"{row['category']} {field}")
    require(report["confusion_matrix"]["labels"] == classes, "Confusion-matrix labels differ.")
    require(
        confusion_matrix(test.category, pred, labels=classes).tolist()
        == report["confusion_matrix"]["values"],
        "Confusion matrix differs.",
    )
    majority = train.category.value_counts().index[0]
    for name, value in metrics(test.category, np.repeat(majority, len(test))).items():
        close(value, report["majority_baseline"][name], f"Majority baseline {name}")
    recorded = pd.read_csv(base / "test_predictions.csv")
    require(
        recorded.issue_id.tolist() == test.id.tolist(),
        "Prediction rows are not aligned to manifest IDs.",
    )
    require(recorded.actual.tolist() == test.category.tolist(), "Recorded test labels differ.")
    require(recorded.predicted.tolist() == pred.tolist(), "Recorded predictions differ.")
    require(
        np.allclose(recorded.score, prob.max(axis=1), rtol=0, atol=1e-9),
        "Recorded prediction scores differ.",
    )
    require(recorded.suggested.tolist() == accepted.tolist(), "Recorded suggestion flags differ.")
    return {
        "verified": True,
        "classifier_retrained": retrain,
        "test_rows": len(test),
        "metrics": actual,
        "checks": [
            "calendar splits and unique source IDs/title hashes",
            "feature dimensions and values",
            "model/report agreement",
            "validation threshold selection",
            "all reported model metrics",
            "per-class results and confusion matrix",
            "majority baseline",
            "row-level prediction alignment",
        ],
        "scope": "Frozen-feature classifier stage. Raw acquisition, title reconstruction, vectorizer fitting and keyword baseline require the source-text pipeline.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retrain", action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify(ROOT / "artifacts", retrain=args.retrain), indent=2))


if __name__ == "__main__":
    main()
