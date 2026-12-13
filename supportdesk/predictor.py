"""Small local inference adapter. A missing model never prevents ticket creation."""

from __future__ import annotations
import json
import logging
import math
import os
import re
from functools import lru_cache
from pathlib import Path
import joblib
import numpy as np

LOGGER = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]


def artifact_dir() -> Path:
    return Path(os.environ.get("SUPPORTDESK_ARTIFACTS", ROOT / "artifacts"))


@lru_cache(maxsize=2)
def _load_model(path: str, modified: int):
    # joblib can execute code: load only the trusted artifact shipped with this project.
    bundle = joblib.load(path)
    if not isinstance(bundle, dict) or bundle.get("feature_scope") != "title_only":
        raise ValueError("Unrecognised classifier bundle.")
    if not isinstance(bundle.get("model_version"), str) or not bundle["model_version"]:
        raise ValueError("Missing model version.")
    threshold = bundle.get("threshold")
    if (
        isinstance(threshold, bool)
        or not isinstance(threshold, (int, float))
        or not 0 <= threshold <= 1
    ):
        raise ValueError("Invalid suggestion threshold.")
    pipe = bundle["pipeline"]
    classes = list(pipe.classes_)
    if len(classes) < 2 or classes != bundle.get("classes") or len(set(classes)) != len(classes):
        raise ValueError("Classifier labels do not match its metadata.")
    # This small probe catches broken/unfitted pipelines before claiming runtime readiness.
    probabilities = np.asarray(pipe.predict_proba(["software browser layout"]), dtype=float)
    if (
        probabilities.shape != (1, len(classes))
        or not np.isfinite(probabilities).all()
        or not ((0 <= probabilities) & (probabilities <= 1)).all()
        or not np.isclose(probabilities.sum(), 1.0)
    ):
        raise ValueError("Classifier produced invalid probabilities.")
    return bundle


def clear_model_cache():
    _load_model.cache_clear()


def clean_title(title: str) -> str:
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", " EMAIL ", str(title))
    text = re.sub(r"https?://\S+", " URL ", text)
    return re.sub(r"\s+", " ", text).strip()


def predict_ticket(title: str, description: str = "") -> dict:
    path = artifact_dir() / "classifier.joblib"
    unavailable = {
        "status": "unavailable",
        "category": None,
        "confidence": None,
        "model_version": None,
        "reason": "Category suggestions are unavailable. A support agent will review this ticket.",
    }
    if not path.exists():
        return unavailable
    try:
        bundle = _load_model(str(path), path.stat().st_mtime_ns)
        pipe = bundle["pipeline"]
        text = clean_title(title)
        features = pipe["tfidf"].transform([text])
        known = features.nnz
        if len(re.findall(r"\w+", text)) < 3 or known < 2:
            return {
                "status": "review",
                "category": None,
                "confidence": None,
                "model_version": bundle["model_version"],
                "reason": "The title contains too little familiar information. Please use manual review.",
            }
        probability = pipe.predict_proba([text])[0]
        index = int(probability.argmax())
        confidence = float(probability[index])
        category = str(pipe.classes_[index])
        suggested = confidence >= bundle["threshold"]
        return {
            "status": "suggested" if suggested else "review",
            "category": category if suggested else None,
            "confidence": confidence,
            "model_version": bundle["model_version"],
            "reason": (
                "Confirm the category and team before assignment."
                if suggested
                else "The score is below the suggestion threshold."
            ),
        }
    except Exception:
        LOGGER.warning("Classifier unavailable; falling back to manual review", exc_info=False)
        return unavailable


def _report_mapping(value, name: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"Missing or invalid {name}.")
    return value


def _report_count(value, name: str, *, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"Invalid {name} count.")
    return value


def _report_ratio(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
        raise ValueError(f"Invalid {name} ratio.")
    return float(value)


def _report_close(actual: float, expected: float, name: str) -> None:
    if not math.isclose(actual, expected, rel_tol=0, abs_tol=1e-9):
        raise ValueError(f"Inconsistent {name}.")


def _validate_report(report: dict) -> list[str]:
    """Check inexpensive report invariants before exposing evaluation evidence.

    This checks internal consistency, not source provenance or a fresh model
    evaluation. The offline reproduction command verifies those supported stages.
    Unknown metadata is retained, but every value must remain JSON-serializable.
    """
    json.dumps(report, allow_nan=False, ensure_ascii=False).encode("utf-8")
    summary = _report_mapping(report.get("data_summary"), "data summary")
    metrics = _report_mapping(report.get("metrics"), "metrics")
    classes = summary.get("categories")
    if (
        not isinstance(classes, list)
        or len(classes) < 2
        or not all(isinstance(category, str) and category.strip() for category in classes)
        or len(set(classes)) != len(classes)
    ):
        raise ValueError("Missing or duplicate evaluation categories.")
    for split in ("training", "validation", "test"):
        _report_count(summary.get(f"{split}_rows"), f"{split} rows", minimum=1)
    test_rows = summary["test_rows"]
    validation_rows = summary["validation_rows"]
    for key in ("accuracy", "macro_f1", "weighted_f1", "review_coverage", "human_review_rate"):
        _report_ratio(metrics.get(key), key)
    suggestions = _report_count(metrics.get("suggestions_count"), "suggestions")
    if suggestions > test_rows:
        raise ValueError("Suggestions exceed the test population.")
    _report_close(metrics["review_coverage"], suggestions / test_rows, "suggestion coverage")
    _report_close(metrics["human_review_rate"], 1 - suggestions / test_rows, "manual-review share")
    correctness = metrics.get("recommendation_precision")
    if suggestions:
        _report_ratio(correctness, "suggestion correctness")
        _report_close(
            correctness * suggestions, round(correctness * suggestions), "correct suggestion count"
        )
    elif correctness is not None:
        raise ValueError("Suggestion correctness must be null when no suggestions exist.")

    matrix = _report_mapping(report.get("confusion_matrix"), "confusion matrix")
    values = matrix.get("values")
    if (
        matrix.get("labels") != classes
        or not isinstance(values, list)
        or len(values) != len(classes)
        or any(not isinstance(row, list) or len(row) != len(classes) for row in values)
    ):
        raise ValueError("Confusion matrix dimensions or labels differ from the categories.")
    for row in values:
        for count in row:
            _report_count(count, "confusion matrix")
    supports = [sum(row) for row in values]
    if sum(supports) != test_rows:
        raise ValueError("Confusion matrix total differs from the test population.")
    correct = sum(values[index][index] for index in range(len(classes)))
    _report_close(metrics["accuracy"], correct / test_rows, "overall accuracy")
    if (
        suggestions
        and not 0 <= correct - round(correctness * suggestions) <= test_rows - suggestions
    ):
        raise ValueError("Correct suggestion count is inconsistent with overall accuracy.")

    per_class = report.get("per_class")
    if (
        not isinstance(per_class, list)
        or len(per_class) != len(classes)
        or any(not isinstance(row, dict) for row in per_class)
        or [row.get("category") for row in per_class] != classes
    ):
        raise ValueError("Per-class results do not match the categories.")
    f1_scores = []
    for index, row in enumerate(per_class):
        support = _report_count(row.get("support"), "per-class support")
        if support != supports[index]:
            raise ValueError("Per-class support differs from the confusion matrix.")
        predicted = sum(counts[index] for counts in values)
        true_positive = values[index][index]
        precision = true_positive / predicted if predicted else 0.0
        recall = true_positive / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        for field, expected in (("precision", precision), ("recall", recall), ("f1", f1)):
            _report_close(_report_ratio(row.get(field), field), expected, f"per-class {field}")
        f1_scores.append(f1)
    _report_close(metrics["macro_f1"], sum(f1_scores) / len(classes), "macro F1")
    _report_close(
        metrics["weighted_f1"],
        sum(score * count for score, count in zip(f1_scores, supports)) / test_rows,
        "weighted F1",
    )
    for name in ("baseline", "majority_baseline"):
        baseline = _report_mapping(report.get(name), name)
        for metric in ("accuracy", "macro_f1", "weighted_f1"):
            _report_ratio(baseline.get(metric), f"{name} {metric}")

    threshold = _report_ratio(report.get("threshold"), "suggestion threshold")
    evaluation = _report_mapping(report.get("evaluation"), "evaluation")
    trials = evaluation.get("threshold_trials")
    if not isinstance(trials, list) or not trials:
        raise ValueError("Missing validation threshold trials.")
    thresholds = set()
    for trial in trials:
        trial = _report_mapping(trial, "threshold trial")
        candidate = _report_ratio(trial.get("threshold"), "validation threshold")
        if candidate in thresholds:
            raise ValueError("Duplicate validation threshold.")
        thresholds.add(candidate)
        count = _report_count(trial.get("count"), "validation suggestions")
        if count > validation_rows:
            raise ValueError("Validation suggestions exceed their population.")
        _report_close(
            _report_ratio(trial.get("coverage"), "validation coverage"),
            count / validation_rows,
            "validation coverage",
        )
        if count:
            precision = _report_ratio(trial.get("precision"), "validation correctness")
            _report_close(precision * count, round(precision * count), "correct validation count")
        elif trial.get("precision") is not None:
            raise ValueError("Validation correctness must be null without suggestions.")
    supported = [trial for trial in trials if trial["count"] >= 50]
    if not supported:
        raise ValueError("No validation threshold has sufficient support.")
    eligible = [trial for trial in supported if trial["precision"] >= 0.8]
    selected = (
        max(eligible, key=lambda trial: trial["coverage"])
        if eligible
        else max(supported, key=lambda trial: (trial["precision"], trial["coverage"]))
    )
    _report_close(threshold, selected["threshold"], "validation-selected threshold")
    return classes


def get_model_report() -> dict:
    file = artifact_dir() / "model_report.json"
    try:
        if file.exists():
            report = json.loads(file.read_text(encoding="utf-8"))
            if not isinstance(report, dict) or report.get("status") != "ready":
                raise ValueError("Unrecognised evaluation report.")
            classes = _validate_report(report)
            model_path = artifact_dir() / "classifier.joblib"
            if not model_path.exists():
                report["status"] = "unavailable"
                report["runtime_note"] = (
                    "Evaluation report is available, but the inference artifact is missing."
                )
            else:
                try:
                    bundle = _load_model(str(model_path), model_path.stat().st_mtime_ns)
                    if (
                        report.get("model_version") != bundle["model_version"]
                        or report.get("threshold") != bundle["threshold"]
                        or classes != bundle["classes"]
                    ):
                        raise ValueError("Report and classifier metadata differ.")
                except Exception:
                    report["status"] = "unavailable"
                    report["runtime_note"] = (
                        "Evaluation report is available, but the inference artifact is invalid or does not match this report."
                    )
            return report
    except (OSError, ValueError):
        pass
    return {
        "status": "unavailable",
        "model_version": None,
        "limitations": [
            "No verified model evaluation is available. Tickets remain usable through manual review."
        ],
    }
