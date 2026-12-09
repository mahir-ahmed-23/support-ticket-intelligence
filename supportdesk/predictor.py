"""Small local inference adapter. A missing model never prevents ticket creation."""
from __future__ import annotations
import json
import logging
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
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
        raise ValueError("Invalid suggestion threshold.")
    pipe = bundle["pipeline"]
    classes = list(pipe.classes_)
    if len(classes) < 2 or classes != bundle.get("classes") or len(set(classes)) != len(classes):
        raise ValueError("Classifier labels do not match its metadata.")
    # This small probe catches broken/unfitted pipelines before claiming runtime readiness.
    probabilities = np.asarray(pipe.predict_proba(["software browser layout"]), dtype=float)
    if (probabilities.shape != (1, len(classes)) or not np.isfinite(probabilities).all()
            or not ((0 <= probabilities) & (probabilities <= 1)).all()
            or not np.isclose(probabilities.sum(), 1.0)):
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
    unavailable = {"status": "unavailable", "category": None, "confidence": None,
                   "model_version": None, "reason": "Category suggestions are unavailable. A support agent will review this ticket."}
    if not path.exists():
        return unavailable
    try:
        bundle = _load_model(str(path), path.stat().st_mtime_ns)
        pipe = bundle["pipeline"]
        text = clean_title(title)
        features = pipe["tfidf"].transform([text])
        known = features.nnz
        if len(re.findall(r"\w+", text)) < 3 or known < 2:
            return {"status": "review", "category": None, "confidence": None,
                    "model_version": bundle["model_version"],
                    "reason": "The title contains too little familiar information. Please use manual review."}
        probability = pipe.predict_proba([text])[0]
        index = int(probability.argmax())
        confidence = float(probability[index])
        category = str(pipe.classes_[index])
        suggested = confidence >= bundle["threshold"]
        return {"status": "suggested" if suggested else "review", "category": category,
                "confidence": confidence, "model_version": bundle["model_version"],
                "reason": ("Title-based suggestion; a support agent must confirm the category and team."
                           if suggested else "The title-based score is below the review threshold. Please check the category manually.")}
    except Exception:
        LOGGER.warning("Classifier unavailable; falling back to manual review", exc_info=False)
        return unavailable


def get_model_report() -> dict:
    file = artifact_dir() / "model_report.json"
    try:
        if file.exists():
            report = json.loads(file.read_text(encoding="utf-8"))
            if not isinstance(report, dict) or report.get("status") != "ready":
                raise ValueError("Unrecognised evaluation report.")
            if not isinstance(report.get("metrics"), dict) or not isinstance(report.get("data_summary"), dict):
                raise ValueError("Incomplete evaluation report.")
            classes = report["data_summary"].get("categories")
            if not isinstance(classes, list) or not classes or not all(isinstance(c, str) for c in classes):
                raise ValueError("Missing evaluation categories.")
            model_path = artifact_dir() / "classifier.joblib"
            if not model_path.exists():
                report["status"] = "unavailable"
                report["runtime_note"] = "Evaluation report is available, but the inference artifact is missing."
            else:
                try:
                    bundle = _load_model(str(model_path), model_path.stat().st_mtime_ns)
                    if (report.get("model_version") != bundle["model_version"]
                            or report.get("threshold") != bundle["threshold"]
                            or classes != bundle["classes"]):
                        raise ValueError("Report and classifier metadata differ.")
                except Exception:
                    report["status"] = "unavailable"
                    report["runtime_note"] = "Evaluation report is available, but the inference artifact is invalid or does not match this report."
            return report
    except (OSError, ValueError):
        pass
    return {"status": "unavailable", "model_version": None,
            "limitations": ["No verified model evaluation is available. Tickets remain usable through manual review."]}
