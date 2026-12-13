"""Functional screen checks across a real local HTTP API and temporary database.

Streamlit AppTest exercises widgets and reruns; these are not pixel/browser tests.
"""

import socket
import threading
import time
from pathlib import Path

import pytest
import requests
import uvicorn
from streamlit.testing.v1 import AppTest

from supportdesk.api import create_app

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def live_api(tmp_path, monkeypatch):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    monkeypatch.setenv("SUPPORTDESK_API_URL", url)
    server = uvicorn.Server(
        uvicorn.Config(
            create_app(tmp_path / "ui.db"),
            host="127.0.0.1",
            port=port,
            log_level="critical",
            access_log=False,
        )
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    assert server.started, "Test API did not start."
    try:
        yield url
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def clean(app):
    assert not app.exception, [error.message for error in app.exception]
    return app


def supervisor_headers(url):
    response = requests.post(
        url + "/auth/login",
        json={"username": "sam.supervisor", "password": "LearnDesk!2026"},
        timeout=5,
    )
    response.raise_for_status()
    return {"Authorization": "Bearer " + response.json()["token"]}


def test_requester_submission_comment_and_supervisor_triage(live_api):
    app = clean(AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run())
    app.selectbox(key="demo_account_choice").select("Requester · submit and follow an issue").run()
    app.button(key="login_submit").click().run()
    clean(app)
    assert app.radio(key="navigation").options == ["Work queue", "Submit ticket"]
    app.radio(key="navigation").set_value("Submit ticket").run()
    app.text_input(key="new_title").set_value("HTTP connection stalls after a network reconnect")
    app.text_area(key="new_description").set_value(
        "Open the sample page, disconnect the network, reconnect and retry. The request remains pending instead of completing."
    )
    app.button(key="new_submit").click().run()
    clean(app)
    ticket_id = app.session_state["selected_ticket"]
    assert not any((button.key or "").startswith("edit_") for button in app.button)
    app.text_area(key=f"comment_message_{ticket_id}").set_value(
        "This also happens after restarting the sample browser."
    )
    app.button(key=f"comment_submit_{ticket_id}").click().run()
    clean(app)
    headers = supervisor_headers(live_api)
    ticket = requests.get(f"{live_api}/tickets/{ticket_id}", headers=headers, timeout=5).json()[
        "ticket"
    ]
    assert ticket["status"] == "New"
    assert ticket["synthetic"] is False
    assert len(ticket["comments"]) == 1
    assert ticket["prediction"]["status"] in {"suggested", "review", "unavailable"}
    # A saved ticket is a queue detail. Leaving Submit selected would make a
    # real browser click on that already-selected radio a no-op.
    assert app.radio(key="navigation").value == "Work queue"
    app.radio(key="navigation").set_value("Submit ticket").run()
    clean(app)
    assert app.text_input(key="new_title").value == ""
    assert app.text_area(key="new_description").value == ""
    next(button for button in app.button if button.label == "Sign out").click().run()
    app.button(key="login_submit").click().run()
    clean(app)
    app.button(key=f"open_{ticket_id}").click().run()
    prefix = f"edit_{ticket_id}_{ticket['version']}"
    app.selectbox(key=prefix + "_category").select("Networking").run()
    app.selectbox(key=prefix + "_status").select("Triaged")
    app.text_input(key=prefix + "_reason").set_value(
        "Reviewed the issue and confirmed the networking category."
    )
    app.button(key=prefix + "_save").click().run()
    clean(app)
    updated = requests.get(f"{live_api}/tickets/{ticket_id}", headers=headers, timeout=5).json()[
        "ticket"
    ]
    assert updated["status"] == "Triaged"
    assert updated["category"] == "Networking"
    assert updated["team"] == "Connectivity"
    assert updated["version"] > ticket["version"]
    assert any(event["event_type"] == "updated" for event in updated["events"])
    if updated["prediction"].get("category"):
        assert updated["prediction_reviewed_at"]
        assert any("Human review recorded" in item.value for item in app.success)
        assert not any("Human review required" in item.value for item in app.warning)
    requests.post(live_api + "/auth/logout", headers=headers, timeout=5).raise_for_status()


def test_staff_pages_and_stale_edit_warning(live_api):
    app = clean(AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run())
    app.button(key="login_submit").click().run()
    clean(app)
    for page in ["Insights", "Model Lab", "Submit ticket", "Work queue"]:
        app.radio(key="navigation").set_value(page).run()
        clean(app)
    app.button(key="open_1").click().run()
    clean(app)
    old = app.session_state["snapshot_1"]
    headers = supervisor_headers(live_api)
    response = requests.patch(
        live_api + "/tickets/1",
        headers=headers,
        json={
            "expected_version": old["version"],
            "priority": "High",
            "reason": "A second supervisor updated this record.",
        },
        timeout=5,
    )
    response.raise_for_status()
    prefix = f"edit_1_{old['version']}"
    app.selectbox(key=prefix + "_category").select("Layout").run()
    app.selectbox(key=prefix + "_status").select("Triaged")
    app.button(key=prefix + "_save").click().run()
    clean(app)
    assert any("changed while you were editing" in item.value for item in app.warning)
    current = requests.get(live_api + "/tickets/1", headers=headers, timeout=5).json()["ticket"]
    assert current["priority"] == "High"
    assert current["status"] == "New", "A stale screen must not overwrite current data."
    requests.post(live_api + "/auth/logout", headers=headers, timeout=5).raise_for_status()


def test_queue_distinguishes_no_matches_from_an_empty_queue(live_api):
    app = clean(AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run())
    app.button(key="login_submit").click().run()
    app.text_input(key="queue_search").set_value("SD-9999").run()
    clean(app)
    assert any("No matching tickets" in item.value for item in app.markdown)
    assert not any("Your queue is clear" in item.value for item in app.markdown)
    app.text_input(key="queue_search").set_value("SD-0018").run()
    clean(app)
    assert [b.key for b in app.button if (b.key or "").startswith("open_")] == ["open_18"]


def test_queue_pages_full_counts_and_filter_reset(live_api):
    """Rows are paged, while the cards reconcile to the full permitted queue."""
    from uuid import uuid4

    headers = supervisor_headers(live_api)
    for number in range(14):
        response = requests.post(
            live_api + "/tickets",
            headers=headers,
            json={
                "title": f"Pagination example {number}: layout overlaps controls",
                "description": "Open the demo settings page. Its layout overlaps the save controls at a narrow width.",
                "priority": "High",
                "request_id": str(uuid4()),
            },
            timeout=10,
        )
        response.raise_for_status()
    expected = requests.get(
        live_api + "/tickets", headers=headers, params={"limit": 100}, timeout=5
    ).json()
    app = clean(AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run())
    app.button(key="login_submit").click().run()
    clean(app)
    assert len([button for button in app.button if (button.key or "").startswith("open_")]) == 25
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Open tickets"] == str(expected["summary"]["open"])
    assert metrics["Awaiting triage"] == str(expected["summary"]["awaiting_triage"])
    assert metrics["High priority · open"] == str(expected["summary"]["high_priority_open"])
    assert any("Showing 1–25 of 32 tickets" in item.value for item in app.markdown)
    app.button(key="queue_next").click().run()
    clean(app)
    second_page = {button.key for button in app.button if (button.key or "").startswith("open_")}
    assert second_page == {f"open_{ticket['id']}" for ticket in expected["tickets"][25:]}
    assert app.button(key="queue_next").disabled
    # Simulate a now-out-of-range page; the UI must clamp and refetch it.
    app.session_state["queue_offset"] = 100
    app.run()
    clean(app)
    assert app.session_state["queue_offset"] == 25
    assert any("Showing 26–32 of 32 tickets" in item.value for item in app.markdown)
    app.text_input(key="queue_search").set_value("Pagination example").run()
    clean(app)
    assert app.session_state["queue_offset"] == 0
    assert app.button(key="queue_previous").disabled and app.button(key="queue_next").disabled
    assert any("Showing 1–14 of 14 tickets" in item.value for item in app.markdown)
    assert {metric.label: metric.value for metric in app.metric} == metrics


@pytest.mark.parametrize(
    "failure",
    [
        "timeout",
        "truncated",
        "invalid_json",
        "empty_body",
        "missing_id",
        "wrong_shape",
        "bool_id",
        "negative_id",
    ],
)
def test_lost_submission_response_recovers_once(live_api, monkeypatch, failure):
    """A committed POST followed by a lost response must not create a duplicate."""
    headers = supervisor_headers(live_api)
    before = requests.get(live_api + "/tickets", headers=headers, timeout=5).json()["total"]
    app = clean(AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run())
    app.button(key="login_submit").click().run()
    app.radio(key="navigation").set_value("Submit ticket").run()
    app.text_input(key="new_title").set_value(
        "Recover a lost response when the browser layout breaks"
    )
    description = "Resize the demo browser. The settings panel overlaps the save button.\n![Literal example](https://example.invalid/pixel.png)"
    app.text_area(key="new_description").set_value(description)
    original_id = app.session_state["submission_id"]
    original_request = requests.request
    attempts = []

    def lose_first_response(method, url, **kwargs):
        response = original_request(method, url, **kwargs)
        if method == "POST" and url.endswith("/tickets"):
            attempts.append(kwargs["json"].copy())
            if len(attempts) == 1:
                response.raise_for_status()
                if failure == "timeout":
                    raise requests.Timeout(
                        "Test simulates a lost response after the server commits."
                    )
                if failure == "truncated":
                    raise requests.exceptions.ChunkedEncodingError(
                        "Test simulates a truncated response after commit."
                    )
                bodies = {
                    "invalid_json": b"Unusable response after commit",
                    "empty_body": b"",
                    "missing_id": b"{}",
                    "wrong_shape": b"[]",
                    "bool_id": b'{"ticket":{"id":true}}',
                    "negative_id": b'{"ticket":{"id":-1}}',
                }
                response._content = bodies[failure]
                if failure == "missing_id":
                    response.status_code = 200
        return response

    monkeypatch.setattr(requests, "request", lose_first_response)
    app.button(key="new_submit").click().run()
    clean(app)
    assert app.session_state["submission_id"] == original_id
    assert app.session_state["pending_submission"]["request_id"] == original_id
    assert any(item.value == description for item in app.text)
    assert not any(description in item.value for item in app.markdown)
    assert any("could not confirm" in warning.value for warning in app.warning)
    assert not any(element.key == "new_title" for element in app.text_input)
    # Recovery remains available after checking the queue as instructed.
    app.radio(key="navigation").set_value("Work queue").run()
    app.radio(key="navigation").set_value("Submit ticket").run()
    app.button(key="retry_submission").click().run()
    clean(app)
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert app.session_state["submission_id"] != original_id
    after = requests.get(live_api + "/tickets", headers=headers, timeout=5).json()
    assert after["total"] == before + 1
    recovered_id = app.session_state["selected_ticket"]
    recovered = requests.get(
        f"{live_api}/tickets/{recovered_id}", headers=headers, timeout=5
    ).json()["ticket"]
    assert recovered["title"] == attempts[0]["title"]


def test_failed_comment_keeps_draft_and_success_clears_it(live_api, monkeypatch):
    app = clean(AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run())
    app.button(key="login_submit").click().run()
    app.button(key="open_1").click().run()
    draft = "I can reproduce this layout issue in the sample browser."
    app.text_area(key="comment_message_1").set_value(draft)
    original_request = requests.request

    def unavailable_comments(method, url, **kwargs):
        if method == "POST" and url.endswith("/comments"):
            raise requests.ConnectionError("Test simulates a failed connection before posting.")
        return original_request(method, url, **kwargs)

    monkeypatch.setattr(requests, "request", unavailable_comments)
    app.button(key="comment_submit_1").click().run()
    clean(app)
    assert any("could not confirm" in error.value for error in app.error)
    assert any(
        "Reload the conversation before posting again" in warning.value for warning in app.warning
    )
    assert app.text_area(key="comment_message_1").value == draft
    monkeypatch.setattr(requests, "request", original_request)
    app.button(key="comment_submit_1").click().run()
    clean(app)
    assert app.text_area(key="comment_message_1").value == ""
    assert any(
        comment["message"] == draft for comment in app.session_state["snapshot_1"]["comments"]
    )


def test_new_request_after_uncertain_submission_requires_explicit_action(live_api, monkeypatch):
    app = clean(AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run())
    app.button(key="login_submit").click().run()
    app.radio(key="navigation").set_value("Submit ticket").run()
    app.text_input(key="new_title").set_value("Original request during a network outage")
    app.text_area(key="new_description").set_value(
        "The demo browser cannot connect after the network connection is interrupted."
    )
    original_id = app.session_state["submission_id"]
    original_request = requests.request

    def unavailable_submission(method, url, **kwargs):
        if method == "POST" and url.endswith("/tickets"):
            raise requests.ConnectionError("Test simulates service unavailable.")
        return original_request(method, url, **kwargs)

    monkeypatch.setattr(requests, "request", unavailable_submission)
    app.button(key="new_submit").click().run()
    clean(app)
    assert app.session_state["submission_id"] == original_id
    app.button(key="new_submission").click().run()
    clean(app)
    assert app.session_state["submission_id"] != original_id
    assert app.text_input(key="new_title").value == ""
    assert app.text_area(key="new_description").value == ""
    monkeypatch.setattr(requests, "request", original_request)
    app.text_input(key="new_title").set_value(
        "A separate request about overlapping layout controls"
    )
    app.text_area(key="new_description").set_value(
        "Open the settings page at a narrow width. The save controls overlap the navigation panel."
    )
    app.button(key="new_submit").click().run()
    clean(app)
    ticket_id = app.session_state["selected_ticket"]
    assert (
        app.session_state[f"snapshot_{ticket_id}"]["title"]
        == "A separate request about overlapping layout controls"
    )


def test_transferred_ticket_does_not_remain_visible_from_cached_detail(live_api):
    """A fresh permission check is required even with an old edit snapshot."""
    headers = supervisor_headers(live_api)
    candidates = requests.get(live_api + "/tickets", headers=headers, timeout=5).json()["tickets"]
    ticket = next(t for t in candidates if t["team"] == "Rendering")
    ticket_id = ticket["id"]
    app = clean(AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run())
    app.selectbox(key="demo_account_choice").select("Support agent · work team tickets").run()
    app.button(key="login_submit").click().run()
    app.button(key=f"open_{ticket_id}").click().run()
    clean(app)
    assert app.session_state[f"snapshot_{ticket_id}"]["id"] == ticket_id
    assert set(app.selectbox(key=f"edit_{ticket_id}_{ticket['version']}_category").options) == {
        "Layout",
        "Graphics",
    }
    response = requests.patch(
        f"{live_api}/tickets/{ticket_id}",
        headers=headers,
        json={
            "expected_version": ticket["version"],
            "category": "Networking",
            "reason": "Transfer to the connectivity team after review.",
        },
        timeout=5,
    )
    response.raise_for_status()
    app.run()
    clean(app)
    assert any("not available to this account" in item.value for item in app.error)
    assert f"snapshot_{ticket_id}" not in app.session_state
    assert not any(ticket["title"] in item.value for item in app.markdown)
    assert not any((button.key or "").startswith("edit_") for button in app.button)
    next(button for button in app.button if button.label == "Return to the queue").click().run()
    clean(app)
    assert not any(button.key == f"open_{ticket_id}" for button in app.button)


def test_revoked_session_clears_cached_ticket_and_returns_to_sign_in(live_api):
    app = clean(AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run())
    app.button(key="login_submit").click().run()
    app.button(key="open_1").click().run()
    assert "snapshot_1" in app.session_state
    token = app.session_state["token"]
    requests.post(
        live_api + "/auth/logout", headers={"Authorization": "Bearer " + token}, timeout=5
    ).raise_for_status()
    app.run()
    clean(app)
    assert "token" not in app.session_state and "snapshot_1" not in app.session_state
    assert app.button(key="login_submit")
    assert any("session has expired" in item.value for item in app.info)
    assert not any((button.key or "").startswith("edit_") for button in app.button)


def test_insights_exposes_metric_denominators_and_empty_review_rate(live_api):
    app = clean(AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run())
    app.button(key="login_submit").click().run()
    app.radio(key="navigation").set_value("Insights").run()
    clean(app)
    assert any("15 responded tickets · 3 without" in caption.value for caption in app.caption)
    assert any("6 currently resolved or closed tickets" in caption.value for caption in app.caption)
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Reviewed suggestions"] == "0"
    assert metrics["Category changes"] == "0"
    assert metrics["Correction rate"] == "—"


def test_report_and_comment_markup_remain_literal_text(live_api):
    """Untrusted report text must not become Markdown images or HTML elements."""
    app = clean(AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run())
    app.selectbox(key="demo_account_choice").select("Requester · submit and follow an issue").run()
    app.button(key="login_submit").click().run()
    app.radio(key="navigation").set_value("Submit ticket").run()
    description = (
        '<script>alert("example")</script>\n![example](https://example.invalid/pixel.png)\n'
        + "A long reproduction step. " * 60
    )
    app.text_input(key="new_title").set_value("Literal report containing Markdown and HTML syntax")
    app.text_area(key="new_description").set_value(description)
    app.button(key="new_submit").click().run()
    clean(app)
    ticket_id = app.session_state["selected_ticket"]
    assert any(item.value == description.strip() for item in app.text)
    assert not any(description.strip() in item.value for item in app.markdown)
    comment = "**These characters are literal** <img src='https://example.invalid/image.png'>"
    app.text_area(key=f"comment_message_{ticket_id}").set_value(comment)
    app.button(key=f"comment_submit_{ticket_id}").click().run()
    clean(app)
    assert any(item.value == comment for item in app.text)
    assert not any(comment in item.value for item in app.markdown)
