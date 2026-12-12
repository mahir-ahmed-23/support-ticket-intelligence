"""Fit on 2021–2022, select settings on 2023, evaluate once on 2024."""

from __future__ import annotations

import hashlib
import json
import platform
import re
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from scipy.sparse import save_npz
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from audit_data import prepare

KEYWORDS = {
    "Layout": "layout css flex grid margin padding inline block overflow width height column align scroll text float position".split(),
    "Graphics": "graphics gpu canvas webgl compositor rendering paint raster texture render color acceleration".split(),
    "Networking": "network networking http https proxy connection dns socket tcp tls ssl request download websocket cache".split(),
    "JavaScript Engine": "javascript js engine jit wasm promise gc regexp array interpreter ion parser script crash".split(),
    "Audio/Video: Playback": "audio video playback mp4 sound codec h264 opus mute autoplay media streaming decode decoder".split(),
}


def baseline(texts, fallback):
    result = []
    for text in texts:
        tokens = set(re.findall(r"[a-z]+", text.lower()))
        scores = {c: len(tokens.intersection(words)) for c, words in KEYWORDS.items()}
        result.append(max(scores, key=scores.get) if max(scores.values()) else fallback)
    return np.array(result)


def metrics(y, p):
    return {
        "accuracy": float(accuracy_score(y, p)),
        "macro_f1": float(f1_score(y, p, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y, p, average="weighted", zero_division=0)),
    }


def main():
    df, audit = prepare()
    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)
    (artifacts / "data_audit.json").write_text(json.dumps(audit, indent=2))
    train, val, test = [df[df.split == s].copy() for s in ["train", "validation", "test"]]
    candidates = []
    models = []
    for c in [0.5, 2.0]:
        pipe = Pipeline(
            [
                (
                    "tfidf",
                    TfidfVectorizer(
                        strip_accents="unicode",
                        sublinear_tf=True,
                        ngram_range=(1, 2),
                        min_df=2,
                        max_features=20000,
                    ),
                ),
                ("classifier", LogisticRegression(C=c, max_iter=1200, random_state=42)),
            ]
        )
        pipe.fit(train.title, train.category)
        pred = pipe.predict(val.title)
        score = metrics(val.category, pred)
        candidates.append({"C": c, **score})
        models.append(pipe)
    index = max(range(len(candidates)), key=lambda i: candidates[i]["macro_f1"])
    model = models[index]
    val_prob = model.predict_proba(val.title)
    val_pred = model.classes_[val_prob.argmax(axis=1)]
    val_conf = val_prob.max(axis=1)
    val_known = np.asarray((model["tfidf"].transform(val.title) != 0).sum(axis=1)).reshape(-1)
    val_words = val.title.map(lambda t: len(re.findall(r"\w+", t))).to_numpy()
    threshold_trials = []
    for threshold in [0.4, 0.5, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9]:
        mask = (val_conf >= threshold) & (val_known >= 2) & (val_words >= 3)
        threshold_trials.append(
            {
                "threshold": threshold,
                "count": int(mask.sum()),
                "coverage": float(mask.mean()),
                "precision": float((val_pred[mask] == val.category.to_numpy()[mask]).mean())
                if mask.any()
                else None,
            }
        )
    eligible = [t for t in threshold_trials if t["count"] >= 50 and t["precision"] >= 0.8]
    if eligible:
        chosen = max(eligible, key=lambda x: x["coverage"])
        threshold_reason = "Highest validation coverage with at least 50 suggestions and at least 80% validation correctness. This is a selection policy, not a guarantee."
    else:
        eligible = [t for t in threshold_trials if t["count"] >= 50]
        if not eligible:
            raise ValueError(
                "No tested threshold has 50 validation suggestions. Revise the data or explicitly revise the review policy before training a release."
            )
        chosen = max(eligible, key=lambda x: (x["precision"], x["coverage"]))
        threshold_reason = "No threshold met the validation correctness policy; best supported validation precision selected. Human review remains mandatory."
    threshold = chosen["threshold"]
    # Final evaluation begins here; no test-dependent parameter selection.
    probs = model.predict_proba(test.title)
    predictions = model.classes_[probs.argmax(axis=1)]
    confidence = probs.max(axis=1)
    known = np.asarray((model["tfidf"].transform(test.title) != 0).sum(axis=1)).reshape(-1)
    words = test.title.map(lambda t: len(re.findall(r"\w+", t))).to_numpy()
    accepted = (confidence >= threshold) & (known >= 2) & (words >= 3)
    scores = metrics(test.category, predictions)
    scores.update(
        {
            "review_coverage": float(accepted.mean()),
            "recommendation_precision": float(
                (predictions[accepted] == test.category.to_numpy()[accepted]).mean()
            )
            if accepted.any()
            else None,
            "human_review_rate": float((~accepted).mean()),
            "suggestions_count": int(accepted.sum()),
        }
    )
    fallback = train.category.value_counts().index[0]
    base = metrics(test.category, baseline(test.title, fallback))
    majority = metrics(test.category, np.repeat(fallback, len(test)))
    report = classification_report(test.category, predictions, output_dict=True, zero_division=0)
    per_class = [
        {
            "category": c,
            "precision": float(report[c]["precision"]),
            "recall": float(report[c]["recall"]),
            "f1": float(report[c]["f1-score"]),
            "support": int(report[c]["support"]),
        }
        for c in model.classes_
    ]
    version = "title-tfidf-v1-" + audit["input_sha256"][:10]
    limitations = audit["limitations"] + [
        "Model scores are not calibrated guarantees. Predictions only assist a human reviewer.",
        "Vocabulary and confidence checks are basic safeguards, not proven detection of every unfamiliar domain.",
        "Category-to-team routing is a configured demonstration rule, not a learned fact about Mozilla teams.",
        "Synthetic application histories do not enter this evaluation or substantiate operational savings.",
        "Final-label retrospective benchmark evaluates a restricted component task; deployment quality requires new in-domain monitoring.",
    ]
    error_examples = []
    for row, predicted, conf in zip(test.itertuples(), predictions, confidence):
        if row.category != predicted and len(error_examples) < 8:
            error_examples.append(
                {
                    "issue_id": int(row.id),
                    "source_url": f"https://bugzilla.mozilla.org/show_bug.cgi?id={row.id}",
                    "actual": row.category,
                    "predicted": str(predicted),
                    "confidence": float(conf),
                }
            )
    meta = json.loads((ROOT / "data" / "download_metadata.json").read_text(encoding="utf-8"))
    final = {
        "status": "ready",
        "model_version": version,
        "task": "Suggest one of five software component categories from an original submitted title",
        "data_summary": {
            "source": "Mozilla Bugzilla public API; curated original-title cohort",
            "source_url": "https://bugzilla.mozilla.org/rest/bug",
            "training_rows": len(train),
            "validation_rows": len(val),
            "test_rows": len(test),
            "categories": list(model.classes_),
            "feature_scope": "Original submitted title only; description is retained by the application but is not a model input.",
            "downloaded_at_utc": meta["downloaded_at_utc"],
        },
        "metrics": scores,
        "baseline": {"name": "Fixed keyword rules", **base},
        "majority_baseline": {"name": "Training majority class", **majority},
        "per_class": per_class,
        "threshold": threshold,
        "evaluation": {
            "split_method": "Calendar-chronological, globally deduplicated before split",
            "train_period": "2021–2022",
            "validation_period": "2023",
            "test_period": "2024",
            "feature_selection": "Original summaries reconstructed using public change history; no later comments, current summary edits, labels, assignees or resolution fields as features",
            "hyperparameter_trials": candidates,
            "selected_C": candidates[index]["C"],
            "threshold_policy": threshold_reason,
            "threshold_trials": threshold_trials,
        },
        "confusion_matrix": {
            "labels": list(model.classes_),
            "values": confusion_matrix(test.category, predictions, labels=model.classes_).tolist(),
        },
        "limitations": limitations,
        "error_examples": error_examples,
        "provenance_note": "Real public issue-title benchmark. Operational charts use separately labelled synthetic demonstration records.",
        "software": {"python": platform.python_version(), "scikit_learn": sklearn.__version__},
        "input_sha256": audit["input_sha256"],
    }
    joblib.dump(
        {
            "pipeline": model,
            "threshold": threshold,
            "model_version": version,
            "feature_scope": "title_only",
            "classes": list(model.classes_),
        },
        artifacts / "classifier.joblib",
        compress=3,
    )
    (artifacts / "model_report.json").write_text(json.dumps(final, indent=2))
    # Frozen numeric features make the classifier evaluation reproducible offline
    # without redistributing whole source titles. The vectorizer was fit on train only.
    for name, subset in [("train", train), ("validation", val), ("test", test)]:
        save_npz(
            artifacts / f"benchmark_features_{name}.npz", model["tfidf"].transform(subset.title)
        )
    manifest = df[["id", "category", "created_at", "split"]].copy()
    manifest["title_word_count"] = df.title.map(lambda t: len(re.findall(r"\w+", t)))
    manifest["original_title_sha256"] = df.title.map(
        lambda s: hashlib.sha256(s.encode()).hexdigest()
    )
    manifest.to_csv(artifacts / "cohort_manifest.csv", index=False)
    # IDs, labels and predictions enable audit without redistributing issue text.
    pd.DataFrame(
        {
            "issue_id": test.id,
            "actual": test.category,
            "predicted": predictions,
            "score": confidence,
            "suggested": accepted,
        }
    ).to_csv(artifacts / "test_predictions.csv", index=False)
    print(
        json.dumps(
            {
                "version": version,
                "rows": final["data_summary"],
                "metrics": scores,
                "baseline": base,
                "threshold": threshold,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
