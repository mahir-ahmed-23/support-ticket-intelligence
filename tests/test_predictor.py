"""Meaningful model-adapter checks: fallback, unfamiliar text, and feature scope."""

import json
import shutil

import joblib
import pytest

from supportdesk import predictor


@pytest.fixture(autouse=True)
def reset_cache():
    predictor.clear_model_cache()
    yield
    predictor.clear_model_cache()


def test_missing_model_does_not_fail_ticket_prediction(tmp_path, monkeypatch):
    monkeypatch.setenv("SUPPORTDESK_ARTIFACTS", str(tmp_path))
    result = predictor.predict_ticket(
        "Video playback stops after seeking", "A detailed description of the problem."
    )
    assert result["status"] == "unavailable"
    assert result["confidence"] is None
    assert result["category"] is None


def test_corrupt_artifact_falls_back(tmp_path, monkeypatch):
    (tmp_path / "classifier.joblib").write_bytes(b"not a valid artifact")
    monkeypatch.setenv("SUPPORTDESK_ARTIFACTS", str(tmp_path))
    assert (
        predictor.predict_ticket("Network requests fail over HTTP", "description")["status"]
        == "unavailable"
    )


def test_unfamiliar_title_requires_review(monkeypatch):
    monkeypatch.delenv("SUPPORTDESK_ARTIFACTS", raising=False)
    result = predictor.predict_ticket("zxqvvv zzqqpp zznnmm", "Video playback fails over HTTP")
    assert result["status"] == "review"
    assert result["category"] is None
    assert result["confidence"] is None


def test_suggestion_requires_a_score_at_or_above_threshold(monkeypatch):
    monkeypatch.delenv("SUPPORTDESK_ARTIFACTS", raising=False)
    title = "The app stops after loading"
    bundle = joblib.load(predictor.ROOT / "artifacts" / "classifier.joblib")
    monkeypatch.setattr(predictor, "_load_model", lambda *_: bundle)
    low = predictor.predict_ticket(title)
    assert low["status"] == "review" and low["category"] is None
    assert 0 <= low["confidence"] < bundle["threshold"]
    bundle["threshold"] = low["confidence"]
    at_threshold = predictor.predict_ticket(title)
    assert at_threshold["status"] == "suggested"
    assert at_threshold["category"] in bundle["classes"]


def test_description_does_not_change_title_only_prediction(monkeypatch):
    monkeypatch.delenv("SUPPORTDESK_ARTIFACTS", raising=False)
    first = predictor.predict_ticket(
        "Video playback stops after seeking", "A detailed description."
    )
    second = predictor.predict_ticket(
        "Video playback stops after seeking", "javascript jit engine gc wasm"
    )
    assert first == second
    assert first["status"] in {"review", "suggested"}
    assert 0 <= first["confidence"] <= 1


def test_report_has_real_evaluation_and_review_semantics(monkeypatch):
    monkeypatch.delenv("SUPPORTDESK_ARTIFACTS", raising=False)
    report = predictor.get_model_report()
    assert report["status"] == "ready"
    assert report["data_summary"]["test_rows"] > 100
    assert report["evaluation"]["train_period"] == "2021–2022"
    assert (
        abs(report["metrics"]["review_coverage"] + report["metrics"]["human_review_rate"] - 1)
        < 1e-12
    )
    assert sum(c["support"] for c in report["per_class"]) == report["data_summary"]["test_rows"]


def test_report_is_honest_when_inference_missing(tmp_path, monkeypatch):
    source = predictor.ROOT / "artifacts" / "model_report.json"
    shutil.copyfile(source, tmp_path / "model_report.json")
    monkeypatch.setenv("SUPPORTDESK_ARTIFACTS", str(tmp_path))
    report = predictor.get_model_report()
    assert report["status"] == "unavailable"
    assert "inference artifact is missing" in report["runtime_note"]


def test_clean_title_removes_email_and_url():
    text = predictor.clean_title(
        "Reporter test@example.com sees crash at https://example.com/private"
    )
    assert "test@example.com" not in text
    assert "https://" not in text


def test_report_marks_corrupt_inference_unavailable(tmp_path, monkeypatch):
    shutil.copyfile(
        predictor.ROOT / "artifacts" / "model_report.json", tmp_path / "model_report.json"
    )
    (tmp_path / "classifier.joblib").write_bytes(b"broken classifier")
    monkeypatch.setenv("SUPPORTDESK_ARTIFACTS", str(tmp_path))
    report = predictor.get_model_report()
    assert report["status"] == "unavailable"
    assert "invalid or does not match" in report["runtime_note"]


@pytest.mark.parametrize("field,value", [("model_version", "another-version"), ("threshold", 0.95)])
def test_report_rejects_mismatched_model_metadata(tmp_path, monkeypatch, field, value):
    report = json.loads((predictor.ROOT / "artifacts" / "model_report.json").read_text())
    report[field] = value
    (tmp_path / "model_report.json").write_text(json.dumps(report))
    shutil.copyfile(
        predictor.ROOT / "artifacts" / "classifier.joblib", tmp_path / "classifier.joblib"
    )
    monkeypatch.setenv("SUPPORTDESK_ARTIFACTS", str(tmp_path))
    assert predictor.get_model_report()["status"] == "unavailable"


@pytest.mark.parametrize("content", ["[]", '{"status":"ready","metrics":[]}', "not JSON"])
def test_malformed_evaluation_report_falls_back(tmp_path, monkeypatch, content):
    (tmp_path / "model_report.json").write_text(content)
    monkeypatch.setenv("SUPPORTDESK_ARTIFACTS", str(tmp_path))
    result = predictor.get_model_report()
    assert result["status"] == "unavailable"
    assert "metrics" not in result


@pytest.fixture
def copied_report(tmp_path, monkeypatch):
    """Keep corruption checks separate from the trusted bundled evidence."""
    source = predictor.ROOT / "artifacts"
    shutil.copyfile(source / "classifier.joblib", tmp_path / "classifier.joblib")
    report = json.loads((source / "model_report.json").read_text(encoding="utf-8"))
    monkeypatch.setenv("SUPPORTDESK_ARTIFACTS", str(tmp_path))
    return tmp_path / "model_report.json", report


@pytest.mark.parametrize(
    "path,value",
    [
        (("metrics",), {}),
        (("metrics", "accuracy"), float("nan")),
        (("metrics", "macro_f1"), float("inf")),
        (("metrics", "accuracy"), 1.5),
        (("metrics", "suggestions_count"), True),
        (("metrics", "suggestions_count"), 1081),
        (("metrics", "review_coverage"), 0.5),
        (("metrics", "human_review_rate"), 0.5),
        (("metrics", "recommendation_precision"), None),
        (("data_summary", "test_rows"), 0),
        (("confusion_matrix", "values"), [[1, 2]]),
        (("confusion_matrix", "values", 0, 0), -1),
        (("per_class", 0, "support"), 216),
        (("per_class", 0, "precision"), 0.5),
        (("baseline", "accuracy"), -0.1),
        (("evaluation", "threshold_trials", 0, "coverage"), 0.5),
        (("evaluation", "threshold_trials", 0, "precision"), 610 / 763),
        (("software", "unrecognised_numeric_metadata"), float("inf")),
    ],
)
def test_inconsistent_report_is_unavailable(copied_report, path, value):
    report_path, report = copied_report
    target = report
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    report_path.write_text(json.dumps(report), encoding="utf-8")

    result = predictor.get_model_report()

    assert result["status"] == "unavailable"
    assert "metrics" not in result
    assert "confusion_matrix" not in result
    json.dumps(result, allow_nan=False)


def test_report_preserves_valid_additional_metadata(copied_report):
    report_path, report = copied_report
    report["review_metadata"] = {"reviewed": True, "notes": ["Additional context"], "count": 1}
    report_path.write_text(json.dumps(report), encoding="utf-8")

    result = predictor.get_model_report()

    assert result["status"] == "ready"
    assert result["review_metadata"] == report["review_metadata"]


@pytest.mark.parametrize("invalid_content", ["nonfinite", "lone_surrogate"])
def test_unserializable_report_returns_safe_http_response(copied_report, tmp_path, invalid_content):
    from fastapi.testclient import TestClient

    from supportdesk.api import create_app

    report_path, report = copied_report
    if invalid_content == "nonfinite":
        report["metrics"]["accuracy"] = float("nan")
    else:
        report["review_metadata"] = {"note": "\ud800"}
    report_path.write_text(json.dumps(report), encoding="utf-8")
    with TestClient(create_app(tmp_path / "report.db"), raise_server_exceptions=False) as client:
        login = client.post(
            "/auth/login", json={"username": "sam.supervisor", "password": "LearnDesk!2026"}
        )
        assert login.status_code == 200
        response = client.get(
            "/model/report", headers={"Authorization": f"Bearer {login.json()['token']}"}
        )

    assert response.status_code == 200
    assert response.json()["status"] == "unavailable"
    assert "metrics" not in response.json()


def test_invalid_bundle_threshold_falls_back(tmp_path, monkeypatch):
    bundle = joblib.load(predictor.ROOT / "artifacts" / "classifier.joblib")
    bundle["threshold"] = float("nan")
    joblib.dump(bundle, tmp_path / "classifier.joblib")
    monkeypatch.setenv("SUPPORTDESK_ARTIFACTS", str(tmp_path))
    result = predictor.predict_ticket("Video playback stops after seeking")
    assert result["status"] == "unavailable"


def test_original_title_reconstruction_excludes_later_edits(monkeypatch):
    from scripts import download_data

    rows = [
        {
            "id": 10,
            "summary": "Third title after triage",
            "component": "Layout",
            "creation_time": "2021-01-02T00:00:00Z",
            "dupe_of": None,
        },
        {
            "id": 11,
            "summary": "Missing historical evidence",
            "component": "Layout",
            "creation_time": "2021-01-03T00:00:00Z",
        },
    ]
    monkeypatch.setattr(
        download_data,
        "fetch",
        lambda url: {
            "bugs": [
                {
                    "id": 10,
                    "history": [
                        {
                            "when": "2021-02-01T00:00:00Z",
                            "changes": [
                                {
                                    "field_name": "summary",
                                    "removed": "Original title before triage",
                                    "added": "Second title",
                                }
                            ],
                        },
                        {
                            "when": "2021-03-01T00:00:00Z",
                            "changes": [
                                {
                                    "field_name": "summary",
                                    "removed": "Second title",
                                    "added": "Third title after triage",
                                }
                            ],
                        },
                    ],
                }
            ]
        },
    )
    clean = download_data.original_titles(rows)
    assert len(clean) == 1  # The row without a retrievable history must not enter training.
    assert clean[0]["title"] == "Original title before triage"
    assert clean[0]["summary_edits_reversed"] == 2


def test_acquisition_cache_changes_when_source_label_or_title_changes():
    from scripts.download_data import history_cache_key

    original = {
        "id": 10,
        "summary": "Original title",
        "component": "Layout",
        "creation_time": "2021-01-02T00:00:00Z",
    }
    first = history_cache_key([original])
    assert first != history_cache_key([{**original, "component": "Graphics"}])
    assert first != history_cache_key([{**original, "summary": "Changed title"}])
    assert first == history_cache_key([original.copy()])


def test_frozen_evaluation_checks_row_alignment(tmp_path):
    import pandas as pd

    from scripts.reproduce_evaluation import verify

    source = predictor.ROOT / "artifacts"
    shutil.copytree(source, tmp_path / "artifacts")
    base = tmp_path / "artifacts"
    assert verify(base)["verified"]
    rows = pd.read_csv(base / "test_predictions.csv")
    rows.loc[0, "issue_id"] = -1
    rows.to_csv(base / "test_predictions.csv", index=False)
    with pytest.raises(ValueError, match="aligned to manifest"):
        verify(base)
