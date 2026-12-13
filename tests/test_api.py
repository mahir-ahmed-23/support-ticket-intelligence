"""Behaviour-focused API tests: permissions, atomic changes, and reconciled metrics."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from supportdesk import service
from supportdesk.api import create_app
from supportdesk.auth import DEMO_PASSWORD, hash_password, utcnow
from supportdesk.db import connect
from supportdesk.schemas import TicketCreate

REAL_SAFE_PREDICTION = service.safe_prediction


@pytest.fixture
def desk(tmp_path, monkeypatch):
    path = tmp_path / "desk.db"
    monkeypatch.setattr(
        service,
        "safe_prediction",
        lambda title, description: {
            "status": "suggested",
            "category": "Layout",
            "confidence": 0.55,
            "model_version": "test-model",
            "reason": "Test prediction; human review required.",
        },
    )
    with TestClient(create_app(path, seed=False)) as client:
        yield client, path


def sign_in(client, name="sam.supervisor"):
    response = client.post("/auth/login", json={"username": name, "password": DEMO_PASSWORD})
    assert response.status_code == 200, response.text
    data = response.json()
    return {"Authorization": "Bearer " + data["token"]}, data["user"]


def submit(client, headers, request_id=None, **kwargs):
    body = {
        "title": "Document overlaps when resized",
        "description": "The page text overlaps the document footer whenever I resize the application window.",
        "priority": "Normal",
        "request_id": request_id or str(uuid4()),
        **kwargs,
    }
    response = client.post("/tickets", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()["ticket"], body


def change(client, headers, ticket, **fields):
    response = client.patch(
        f"/tickets/{ticket['id']}",
        headers=headers,
        json={"expected_version": ticket["version"], **fields},
    )
    assert response.status_code == 200, response.text
    return response.json()["ticket"]


def category_for(client, headers, team):
    return next(
        c["name"]
        for c in client.get("/meta", headers=headers).json()["categories"]
        if c["team"] == team
    )


def test_authentication_session_revocation_and_storage(desk):
    client, path = desk
    assert client.get("/tickets").status_code == 401
    assert client.get("/tickets", headers={"Authorization": "Bearer bogus"}).status_code == 401
    assert (
        client.post(
            "/auth/login", json={"username": "sam.supervisor", "password": "wrong"}
        ).status_code
        == 401
    )
    h, user = sign_in(client)
    assert client.get("/auth/me", headers=h).json()["user"] == user
    conn = connect(path)
    stored = conn.execute(
        "SELECT password_hash FROM users WHERE username='sam.supervisor'"
    ).fetchone()[0]
    assert stored.startswith("pbkdf2_sha256$") and DEMO_PASSWORD not in stored
    assert (
        conn.execute("SELECT token_hash FROM sessions").fetchone()[0]
        != h["Authorization"].split()[1]
    )
    conn.close()
    assert client.post("/auth/logout", headers=h).status_code == 200
    assert client.get("/auth/me", headers=h).status_code == 401


def test_requester_visibility_and_permissions(desk):
    client, _ = desk
    owner, _ = sign_in(client, "maya.requester")
    other, _ = sign_in(client, "jules.requester")
    ticket, _ = submit(client, owner)
    assert client.get(f"/tickets/{ticket['id']}", headers=other).status_code == 404
    assert client.get("/tickets", headers=other).json()["total"] == 0
    assert (
        client.patch(
            f"/tickets/{ticket['id']}",
            headers=owner,
            json={"expected_version": 1, "priority": "High"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/tickets/{ticket['id']}/comments", headers=other, json={"message": "Not my ticket"}
        ).status_code
        == 404
    )
    assert client.get("/analytics", headers=owner).status_code == 403
    assert client.get("/model/report", headers=owner).status_code == 403
    assert client.get("/meta", headers=owner).json()["users"] == []


def test_agent_can_see_own_unassigned_but_cannot_manage_it(desk):
    client, _ = desk
    h, _ = sign_in(client, "alex.agent")
    ticket, _ = submit(client, h)
    assert client.get(f"/tickets/{ticket['id']}", headers=h).status_code == 200
    assert client.get("/tickets", headers=h).json()["total"] == 1
    assert ticket["allowed_transitions"] == []
    assert (
        client.patch(
            f"/tickets/{ticket['id']}", headers=h, json={"expected_version": 1, "priority": "High"}
        ).status_code
        == 403
    )
    assert client.get("/analytics", headers=h).json()["totals"]["tickets"] == 0


def test_agent_team_boundary_and_transfer(desk):
    client, _ = desk
    supervisor, _ = sign_in(client)
    agent, user = sign_in(client, "alex.agent")
    other_agent, other = sign_in(client, "riley.agent")
    assert user["team"] != other["team"]
    ticket, _ = submit(client, supervisor)
    assert client.get(f"/tickets/{ticket['id']}", headers=agent).status_code == 404
    category = category_for(client, supervisor, user["team"])
    ticket = change(
        client, supervisor, ticket, category=category, status="Triaged", assignee_id=user["id"]
    )
    assert client.get(f"/tickets/{ticket['id']}", headers=agent).status_code == 200
    assert client.get(f"/tickets/{ticket['id']}", headers=other_agent).status_code == 404
    other_category = category_for(client, supervisor, other["team"])
    assert (
        client.patch(
            f"/tickets/{ticket['id']}",
            headers=agent,
            json={"expected_version": ticket["version"], "category": other_category},
        ).status_code
        == 403
    )
    transferred = change(client, supervisor, ticket, category=other_category)
    assert transferred["team"] == other["team"] and transferred["assignee_id"] is None
    assert client.get(f"/tickets/{ticket['id']}", headers=agent).status_code == 404


def test_complete_workflow_comments_reopen_and_audit(desk):
    client, path = desk
    supervisor, _ = sign_in(client)
    owner, _ = sign_in(client, "maya.requester")
    agent, user = sign_in(client, "alex.agent")
    ticket, _ = submit(client, owner)
    tid = ticket["id"]
    ticket = change(
        client,
        supervisor,
        ticket,
        category=category_for(client, supervisor, user["team"]),
        status="Triaged",
        assignee_id=user["id"],
    )
    assert ticket["first_response_at"] is None
    response = client.post(
        f"/tickets/{tid}/comments",
        headers=agent,
        json={"message": "I can reproduce this issue and will investigate."},
    )
    assert response.status_code == 201
    ticket = response.json()["ticket"]
    assert ticket["first_response_at"] is not None
    ticket = change(client, agent, ticket, status="In Progress")
    ticket = change(client, agent, ticket, status="Waiting for Requester")
    ticket = change(
        client, agent, ticket, status="Resolved", reason="Fixed the document layout handling."
    )
    assert ticket["resolved_at"] is not None
    ticket = change(client, supervisor, ticket, status="Closed")
    assert (
        client.post(
            f"/tickets/{tid}/comments", headers=owner, json={"message": "More information"}
        ).status_code
        == 422
    )
    ticket = change(
        client,
        supervisor,
        ticket,
        status="In Progress",
        reason="Requester reproduced it with a new document.",
    )
    assert (
        ticket["resolved_at"] is None
        and ticket["closed_at"] is None
        and ticket["reopen_count"] == 1
    )
    assert any(e["event_type"] == "reopened" for e in ticket["events"])
    assert ticket["comments"][0]["author_name"] == user["display_name"]
    assert ticket["version"] == 8
    # A new app instance reads the same persisted ticket and history.
    with TestClient(create_app(path, seed=False)) as again:
        h, _ = sign_in(again)
        persisted = again.get(f"/tickets/{tid}", headers=h).json()["ticket"]
        assert persisted["version"] == ticket["version"] and len(persisted["events"]) == len(
            ticket["events"]
        )


def test_invalid_transitions_assignment_and_inputs(desk):
    client, _ = desk
    h, _ = sign_in(client)
    ticket, body = submit(client, h)
    tid = ticket["id"]
    assert (
        client.post(
            "/tickets", headers=h, json={**body, "title": "no", "request_id": str(uuid4())}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/tickets",
            headers=h,
            json={**body, "description": " " * 40, "request_id": str(uuid4())},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/tickets/{tid}", headers=h, json={"expected_version": 1, "status": "Triaged"}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/tickets/{tid}", headers=h, json={"expected_version": 1, "category": "invented"}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/tickets/{tid}", headers=h, json={"expected_version": 1, "status": None}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/tickets/{tid}",
            headers=h,
            json={
                "expected_version": 1,
                "category": "Layout",
                "status": "Resolved",
                "reason": "Test resolution",
            },
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/tickets/{tid}",
            headers=h,
            json={"expected_version": 1, "category": "Layout", "assignee_id": 1},
        ).status_code
        == 422
    )
    fresh = client.get(f"/tickets/{tid}", headers=h).json()["ticket"]
    assert fresh["version"] == 1 and len(fresh["events"]) == 1


def test_optimistic_concurrency_after_comment(desk):
    client, _ = desk
    h, _ = sign_in(client)
    ticket, _ = submit(client, h)
    response = client.post(
        f"/tickets/{ticket['id']}/comments",
        headers=h,
        json={"message": "Adding context changes the version."},
    )
    assert response.status_code == 201
    assert (
        client.patch(
            f"/tickets/{ticket['id']}",
            headers=h,
            json={"expected_version": ticket["version"], "priority": "High"},
        ).status_code
        == 409
    )
    fresh = response.json()["ticket"]
    assert fresh["priority"] == "Normal"
    assert change(client, h, fresh, priority="High")["priority"] == "High"


def test_idempotent_submission_and_conflict(desk):
    client, path = desk
    h, _ = sign_in(client)
    ticket, body = submit(client, h)
    repeat = client.post("/tickets", headers=h, json=body)
    assert repeat.status_code == 201 and repeat.json()["ticket"]["id"] == ticket["id"]
    assert client.post("/tickets", headers=h, json={**body, "priority": "High"}).status_code == 409
    conn = connect(path)
    assert conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 1
    conn.close()


def test_concurrent_idempotent_submission(desk):
    client, path = desk
    _, user = sign_in(client)
    payload = TicketCreate(
        title="A duplicate simultaneous submission",
        description="This issue is submitted twice by concurrent clients with the same request ID.",
        priority="Normal",
        request_id=uuid4(),
    )
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: service.create_ticket(path, user, payload), range(2)))
    assert results[0]["id"] == results[1]["id"]
    conn = connect(path)
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 1
    conn.close()


def test_model_failure_preserves_ticket(desk, monkeypatch):
    client, _ = desk
    h, _ = sign_in(client)
    # Exercise real safe_prediction exception handling through a failing module.
    import sys
    import types

    monkeypatch.setattr(service, "safe_prediction", REAL_SAFE_PREDICTION)

    def broken(*args):
        raise RuntimeError("private internal error")

    monkeypatch.setitem(
        sys.modules, "supportdesk.predictor", types.SimpleNamespace(predict_ticket=broken)
    )
    ticket, _ = submit(client, h)
    assert ticket["prediction"]["status"] == "unavailable"
    assert "private internal error" not in json.dumps(ticket)
    assert ticket["status"] == "New"


def test_metrics_reconcile_to_known_records(desk):
    client, path = desk
    h, _ = sign_in(client)
    tickets = [submit(client, h, priority="High")[0] for _ in range(3)]
    now = datetime.now(timezone.utc)

    def iso(dt):
        return dt.isoformat(timespec="microseconds")

    conn = connect(path)
    for i, hours in enumerate((9, 1)):
        created = now - timedelta(hours=120)
        conn.execute(
            "UPDATE tickets SET status='Resolved',category='Layout',team='Rendering',created_at=?,resolved_at=?,first_response_at=? WHERE id=?",
            (
                iso(created),
                iso(created + timedelta(hours=hours)),
                iso(created + timedelta(minutes=30)),
                tickets[i]["id"],
            ),
        )
    conn.execute(
        "UPDATE tickets SET created_at=? WHERE id=?",
        (iso(now - timedelta(hours=100)), tickets[2]["id"]),
    )
    conn.commit()
    conn.close()
    report = client.get("/analytics", headers=h).json()
    totals = report["totals"]
    assert (
        totals["tickets"] == 3
        and totals["open"] == 1
        and totals["resolved"] == 2
        and totals["overdue"] == 1
    )
    assert totals["avg_resolution_hours"] == 5.0 and totals["avg_first_response_hours"] == 0.5
    assert totals["resolution_sample"] == 2 and totals["first_response_sample"] == 2
    assert totals["correction_rate"] is None
    assert sum(x["count"] for x in report["by_status"]) == 3
    assert sum(x["count"] for x in report["by_category"]) == 3
    assert sum(x["created"] for x in report["daily"]) == 3
    assert sum(x["resolved"] for x in report["daily"]) == 2
    # Reopened open tickets must no longer appear in resolved-only average.
    fresh = client.get(f"/tickets/{tickets[1]['id']}", headers=h).json()["ticket"]
    change(client, h, fresh, status="In Progress", reason="The issue returned during verification.")
    updated = client.get("/analytics", headers=h).json()["totals"]
    assert updated["avg_resolution_hours"] == 9.0 and updated["reopened_tickets"] == 1


def test_seed_records_are_explicit_and_startup_is_idempotent(tmp_path):
    path = tmp_path / "seeded.db"
    for _ in range(2):
        with TestClient(create_app(path, seed=True)) as client:
            h, _ = sign_in(client)
            data = client.get("/tickets", headers=h).json()
            assert data["total"] == 18
            assert all(
                t["synthetic"]
                and t["source"] == "synthetic_demo"
                and t["prediction"]["confidence"] is None
                for t in data["tickets"]
            )
            totals = client.get("/analytics", headers=h).json()["totals"]
            assert totals["tickets"] == 18 and totals["synthetic"] == 18
            assert totals["open"] == 12 and totals["resolved"] == 3 and totals["closed"] == 3


def test_literal_search_and_safe_plain_text(desk):
    client, _ = desk
    h, _ = sign_in(client)
    ticket, _ = submit(
        client,
        h,
        title="Rendering <script>alert(1)</script> characters",
        description="An HTML example is displayed literally in the ticket; it must not execute in the UI.",
    )
    assert client.get("/tickets", headers=h, params={"search": "script"}).json()["total"] == 1
    assert client.get("/tickets", headers=h, params={"search": "%' OR 1=1 --"}).json()["total"] == 0
    assert client.get("/tickets", headers=h, params={"search": "%"}).json()["total"] == 0
    assert client.get("/tickets", headers=h, params={"status": "invented"}).status_code == 422
    assert "<script>" in client.get(f"/tickets/{ticket['id']}", headers=h).json()["ticket"]["title"]


def test_queue_search_accepts_displayed_ticket_numbers_and_keeps_access_scope(desk):
    client, _ = desk
    owner, _ = sign_in(client, "maya.requester")
    other, _ = sign_in(client, "jules.requester")
    ticket, _ = submit(client, owner)
    ticket_id = ticket["id"]
    displayed = f"SD-{ticket_id:04d}"

    def matches(headers, term):
        response = client.get("/tickets", headers=headers, params={"search": term})
        assert response.status_code == 200
        return {row["id"] for row in response.json()["tickets"]}

    for term in (displayed, f"sd-{ticket_id}", f"{ticket_id:04d}", str(ticket_id)):
        assert matches(owner, term) == {ticket_id}
        assert matches(other, term) == set()
    assert matches(owner, displayed + "x") == set()
    related, _ = submit(client, owner, title=f"Follow-up on {displayed}")
    assert matches(owner, displayed) == {ticket_id, related["id"]}


def test_simultaneous_updates_have_one_winner(desk):
    client, path = desk
    h, user = sign_in(client)
    ticket, _ = submit(client, h)

    def update(priority):
        try:
            service.patch_ticket(
                path, user, ticket["id"], {"expected_version": 1, "priority": priority}
            )
            return "saved"
        except service.ServiceError as exc:
            return exc.status

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(update, ["High", "Low"]))
    assert sorted(map(str, outcomes)) == ["409", "saved"]
    current = client.get(f"/tickets/{ticket['id']}", headers=h).json()["ticket"]
    assert current["version"] == 2 and len(current["events"]) == 2


def test_prediction_review_metrics_preserve_original_suggestion(desk):
    client, _ = desk
    h, _ = sign_in(client)
    ticket, _ = submit(client, h)
    assert ticket["prediction"]["category"] == "Layout"
    ticket = change(client, h, ticket, category="Graphics", status="Triaged")
    assert ticket["prediction"]["category"] == "Layout"
    metrics = client.get("/analytics", headers=h).json()["totals"]
    assert metrics["reviewed_predictions"] == 1 and metrics["corrected_predictions"] == 1
    assert metrics["correction_rate"] == 1.0
    ticket = change(client, h, ticket, category="Layout")
    metrics = client.get("/analytics", headers=h).json()["totals"]
    assert metrics["reviewed_predictions"] == 1 and metrics["corrected_predictions"] == 0
    assert metrics["correction_rate"] == 0.0


def test_below_threshold_ticket_allows_manual_triage_without_counting_review(desk, monkeypatch):
    client, _ = desk
    monkeypatch.setattr(service, "safe_prediction", REAL_SAFE_PREDICTION)
    monkeypatch.delenv("SUPPORTDESK_ARTIFACTS", raising=False)
    headers, _ = sign_in(client)
    ticket, _ = submit(client, headers, title="The app stops after loading")
    prediction = ticket["prediction"]
    assert prediction["status"] == "review"
    assert prediction["category"] is None
    assert 0 <= prediction["confidence"] < 0.40
    triaged = change(client, headers, ticket, category="Graphics", status="Triaged")
    assert triaged["category"] == "Graphics" and triaged["team"] == "Rendering"
    assert triaged["prediction"] == prediction
    assert triaged["prediction_reviewed_at"] is None
    assert triaged["prediction_accepted"] is None
    totals = client.get("/analytics", headers=headers).json()["totals"]
    assert totals["reviewed_predictions"] == totals["corrected_predictions"] == 0
    assert totals["correction_rate"] is None


def test_legacy_review_scores_do_not_count_as_suggestions(desk):
    client, path = desk
    headers, _ = sign_in(client)
    ticket, _ = submit(client, headers)
    ticket = change(client, headers, ticket, category="Graphics", status="Triaged")
    # Recreate the historical format where a manual review carried a candidate.
    snapshot = dict(ticket["prediction"], status="review", confidence=0.31)
    conn = connect(path)
    try:
        conn.execute(
            "UPDATE tickets SET prediction_json=? WHERE id=?",
            (json.dumps(snapshot), ticket["id"]),
        )
        conn.commit()
        current = client.get(f"/tickets/{ticket['id']}", headers=headers).json()["ticket"]
        assert current["prediction"]["category"] is None
        assert current["prediction_accepted"] is None
        assert current["category"] == "Graphics"
        totals = client.get("/analytics", headers=headers).json()["totals"]
        assert totals["reviewed_predictions"] == totals["corrected_predictions"] == 0
        assert totals["correction_rate"] is None
        stored = conn.execute(
            "SELECT prediction_json FROM tickets WHERE id=?", (ticket["id"],)
        ).fetchone()
        assert json.loads(stored[0]) == snapshot
    finally:
        conn.close()


def test_malformed_model_output_preserves_ticket(desk, monkeypatch):
    client, _ = desk
    import sys
    import types

    monkeypatch.setattr(service, "safe_prediction", REAL_SAFE_PREDICTION)
    monkeypatch.setitem(
        sys.modules,
        "supportdesk.predictor",
        types.SimpleNamespace(
            predict_ticket=lambda *_: {
                "status": "suggested",
                "category": {"bad": "shape"},
                "confidence": 0.9,
            }
        ),
    )
    h, _ = sign_in(client)
    ticket, _ = submit(client, h)
    assert ticket["prediction"]["status"] == "unavailable" and ticket["status"] == "New"


@pytest.mark.parametrize(
    "field,value", [("category", ""), ("category", "   "), ("team", ""), ("team", "   ")]
)
def test_blank_taxonomy_values_are_rejected_without_mutation(desk, field, value):
    client, _ = desk
    h, _ = sign_in(client)
    ticket, _ = submit(client, h)
    response = client.patch(
        f"/tickets/{ticket['id']}",
        headers=h,
        json={"expected_version": ticket["version"], field: value},
    )
    assert response.status_code == 422
    fresh = client.get(f"/tickets/{ticket['id']}", headers=h).json()["ticket"]
    assert fresh["version"] == 1 and len(fresh["events"]) == 1
    assert fresh["category"] is None and fresh["team"] is None


def test_null_taxonomy_values_can_clear_a_new_ticket(desk):
    client, _ = desk
    h, _ = sign_in(client)
    ticket, _ = submit(client, h)
    ticket = change(client, h, ticket, category="Layout")
    ticket = change(client, h, ticket, category=None, team=None)
    assert ticket["status"] == "New" and ticket["category"] is None and ticket["team"] is None


def test_large_queue_pages_and_summaries_respect_filters_and_roles(desk):
    client, path = desk
    supervisor, _ = sign_in(client)
    requester, owner = sign_in(client, "maya.requester")
    _, other = sign_in(client, "jules.requester")
    agent, staff = sign_in(client, "alex.agent")
    # A large deterministic fixture makes equal-timestamp ordering and records
    # beyond the old 500-ticket ceiling observable without calling the model.
    records = []
    at = "2026-01-01T12:00:00.000000+00:00"
    statuses = ["New", "Triaged", "In Progress", "Waiting for Requester", "Resolved", "Closed"]
    conn = connect(path)
    try:
        for i in range(525):
            status = statuses[i % len(statuses)]
            category = (
                None if status == "New" else ("Layout" if (i // 2) % 2 == 0 else "Networking")
            )
            team = {None: None, "Layout": "Rendering", "Networking": "Connectivity"}[category]
            record = {
                "title": f"Queue fixture {'needle' if i % 7 == 0 else 'ordinary'} {i}",
                "priority": "High" if i % 3 == 0 else "Normal",
                "status": status,
                "category": category,
                "team": team,
                "requester_id": staff["id"]
                if i % 11 == 0
                else owner["id"]
                if i % 2 == 0
                else other["id"],
            }
            cursor = conn.execute(
                """INSERT INTO tickets(title,description,priority,status,category,team,requester_id,
                created_at,updated_at,resolved_at,closed_at,request_id,request_hash)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    record["title"],
                    "Deterministic synthetic queue fixture for pagination tests.",
                    record["priority"],
                    status,
                    category,
                    team,
                    record["requester_id"],
                    at,
                    at,
                    at if status in ("Resolved", "Closed") else None,
                    at if status == "Closed" else None,
                    str(uuid4()),
                    "fixture",
                ),
            )
            record["id"] = cursor.lastrowid
            records.append(record)
        conn.commit()
    finally:
        conn.close()

    def expected_summary(rows):
        opened = [r for r in rows if r["status"] not in ("Resolved", "Closed")]
        return {
            "open": len(opened),
            "awaiting_triage": sum(r["status"] == "New" for r in rows),
            "high_priority_open": sum(r["priority"] == "High" for r in opened),
            "resolved_or_closed": len(rows) - len(opened),
        }

    first = client.get("/tickets", headers=supervisor).json()
    assert first["total"] == 525 and len(first["tickets"]) == first["limit"] == 25
    assert first["offset"] == 0 and first["has_more"] is True
    all_ids = []
    for offset in range(0, 600, 100):
        page = client.get(
            "/tickets", headers=supervisor, params={"limit": 100, "offset": offset}
        ).json()
        assert page["total"] == 525 and page["summary"] == expected_summary(records)
        assert page["offset"] == offset and page["limit"] == 100
        assert page["has_more"] == (offset + len(page["tickets"]) < 525)
        all_ids.extend(t["id"] for t in page["tickets"])
    assert all_ids == [r["id"] for r in reversed(records)]

    scoped = [
        (supervisor, records),
        (requester, [r for r in records if r["requester_id"] == owner["id"]]),
        (
            agent,
            [r for r in records if r["team"] == staff["team"] or r["requester_id"] == staff["id"]],
        ),
    ]
    for headers, permitted in scoped:
        for filters in (
            {},
            {"search": "needle"},
            {"status": "New"},
            {"priority": "High"},
            {"category": "Layout"},
            {"search": "needle", "category": "Layout", "priority": "High"},
        ):
            matching = [
                r
                for r in permitted
                if all(
                    (value in r["title"] if key == "search" else r[key] == value)
                    for key, value in filters.items()
                )
            ]
            page = client.get(
                "/tickets", headers=headers, params={**filters, "limit": 7, "offset": 3}
            ).json()
            assert page["total"] == len(matching)
            assert page["summary"] == expected_summary(matching)
            assert [t["id"] for t in page["tickets"]] == [r["id"] for r in reversed(matching)][3:10]
            assert page["has_more"] == (3 + len(page["tickets"]) < len(matching))

    empty = client.get(
        "/tickets", headers=supervisor, params={"search": "no matching fixture"}
    ).json()
    assert empty["tickets"] == [] and empty["total"] == 0 and empty["has_more"] is False
    assert empty["summary"] == expected_summary([])
    for offset in (525, 2**63):
        beyond_end = client.get("/tickets", headers=supervisor, params={"offset": offset}).json()
        assert (
            beyond_end["tickets"] == []
            and beyond_end["total"] == 525
            and beyond_end["has_more"] is False
        )
    for bad in (
        {"limit": 0},
        {"limit": -1},
        {"limit": 101},
        {"limit": "many"},
        {"offset": -1},
        {"offset": "later"},
    ):
        assert client.get("/tickets", headers=supervisor, params=bad).status_code == 422


def test_queue_summary_and_page_share_a_read_snapshot(desk, monkeypatch):
    client, path = desk
    h, _ = sign_in(client)
    ticket, _ = submit(client, h)

    class ConcurrentRead:
        def __init__(self):
            self.inner = connect(path)
            self.wrote = False

        def execute(self, sql, parameters=()):
            if "ORDER BY t.updated_at" in sql and not self.wrote:
                self.wrote = True
                writer = connect(path)
                try:
                    writer.execute(
                        "UPDATE tickets SET priority='High',version=version+1 WHERE id=?",
                        (ticket["id"],),
                    )
                    writer.commit()
                finally:
                    writer.close()
            return self.inner.execute(sql, parameters)

        def close(self):
            self.inner.close()

    with monkeypatch.context() as patch:
        patch.setattr(service, "connect", lambda _: ConcurrentRead())
        response = client.get("/tickets", headers=h).json()
    assert response["summary"]["high_priority_open"] == 0
    assert response["tickets"][0]["priority"] == "Normal"
    fresh = client.get(f"/tickets/{ticket['id']}", headers=h).json()["ticket"]
    assert fresh["priority"] == "High" and fresh["version"] == 2


def test_analytics_totals_and_breakdowns_share_a_read_snapshot(desk, monkeypatch):
    client, path = desk
    h, _ = sign_in(client)
    ticket, _ = submit(client, h)

    class ConcurrentRead:
        def __init__(self):
            self.inner = connect(path)
            self.wrote = False

        def execute(self, sql, parameters=()):
            # Commit a resolution after totals are read but before any charts.
            if "SELECT status,COUNT(*)" in sql and not self.wrote:
                self.wrote = True
                writer = connect(path)
                try:
                    writer.execute(
                        """UPDATE tickets SET status='Resolved',category='Layout',team='Rendering',
                        resolved_at=created_at,version=version+1 WHERE id=?""",
                        (ticket["id"],),
                    )
                    writer.commit()
                finally:
                    writer.close()
            return self.inner.execute(sql, parameters)

        def close(self):
            self.inner.close()

    with monkeypatch.context() as patch:
        patch.setattr(service, "connect", lambda _: ConcurrentRead())
        response = client.get("/analytics", headers=h).json()
    assert response["totals"]["open"] == 1 and response["totals"]["resolved"] == 0
    assert response["by_status"] == [{"status": "New", "count": 1}]
    assert response["by_team"] == [{"team": "Unassigned", "total": 1, "open": 1}]
    assert response["by_category"] == [{"category": "Unclassified", "count": 1}]
    assert sum(day["resolved"] for day in response["daily"]) == 0
    fresh = client.get("/analytics", headers=h).json()
    assert fresh["totals"]["resolved"] == 1 and fresh["by_status"] == [
        {"status": "Resolved", "count": 1}
    ]
    assert sum(day["resolved"] for day in fresh["daily"]) == 1


def test_login_preserves_password_whitespace_and_expired_sessions_fail(desk):
    client, path = desk
    # Adding spaces must not silently change a wrong secret into the valid one.
    assert (
        client.post(
            "/auth/login", json={"username": "sam.supervisor", "password": f" {DEMO_PASSWORD} "}
        ).status_code
        == 401
    )
    exact_secret = "  a deliberate password with outer spaces  "
    conn = connect(path)
    try:
        conn.execute(
            "UPDATE users SET password_hash=? WHERE username='sam.supervisor'",
            (hash_password(exact_secret),),
        )
        conn.commit()
    finally:
        conn.close()
    assert (
        client.post(
            "/auth/login", json={"username": "sam.supervisor", "password": exact_secret.strip()}
        ).status_code
        == 401
    )
    result = client.post(
        "/auth/login", json={"username": " sam.supervisor ", "password": exact_secret}
    )
    assert result.status_code == 200
    headers = {"Authorization": "Bearer " + result.json()["token"]}
    assert client.get("/auth/me", headers=headers).status_code == 200
    conn = connect(path)
    try:
        conn.execute(
            "UPDATE sessions SET expires_at=?",
            (
                (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(
                    timespec="microseconds"
                ),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert client.get("/tickets", headers=headers).status_code == 401


def test_clearing_category_returns_prediction_to_pending_review(desk):
    client, _ = desk
    h, _ = sign_in(client)
    ticket, _ = submit(client, h)
    ticket = change(client, h, ticket, category="Graphics")
    assert ticket["prediction_accepted"] == 0
    ticket = change(client, h, ticket, category=None, team=None)
    assert ticket["category"] is None
    assert ticket["prediction_reviewed_at"] is None
    assert ticket["prediction_reviewed_by"] is None
    assert ticket["prediction_accepted"] is None
    assert ticket["prediction"]["category"] == "Layout"
    review_changes = ticket["events"][-1]["changes"]
    assert review_changes["prediction_accepted"] == {"old": 0, "new": None}
    totals = client.get("/analytics", headers=h).json()["totals"]
    assert totals["reviewed_predictions"] == totals["corrected_predictions"] == 0
    assert totals["correction_rate"] is None
    ticket = change(client, h, ticket, category="Layout", status="Triaged")
    assert ticket["prediction_accepted"] == 1
    totals = client.get("/analytics", headers=h).json()["totals"]
    assert totals["reviewed_predictions"] == 1 and totals["correction_rate"] == 0.0


def test_out_of_range_ticket_and_assignee_ids_are_validation_errors(desk):
    client, _ = desk
    h, _ = sign_in(client)
    ticket, _ = submit(client, h)
    for invalid_id in (0, -1, 2**63):
        assert client.get(f"/tickets/{invalid_id}", headers=h).status_code == 422
        assert (
            client.patch(
                f"/tickets/{invalid_id}",
                headers=h,
                json={"expected_version": 1, "priority": "High"},
            ).status_code
            == 422
        )
        assert (
            client.post(
                f"/tickets/{invalid_id}/comments",
                headers=h,
                json={"message": "An invalid identifier must never reach SQLite."},
            ).status_code
            == 422
        )
    for field in ("assignee_id", "expected_version"):
        response = client.patch(
            f"/tickets/{ticket['id']}",
            headers=h,
            json={"expected_version": 1, "category": "Layout", field: 2**63},
        )
        assert response.status_code == 422
    fresh = client.get(f"/tickets/{ticket['id']}", headers=h).json()["ticket"]
    assert fresh["version"] == 1 and len(fresh["events"]) == 1


def test_detail_row_comments_and_history_share_a_read_snapshot(desk, monkeypatch):
    client, path = desk
    h, user = sign_in(client)
    ticket, _ = submit(client, h)

    class ConcurrentRead:
        def __init__(self):
            self.inner = connect(path)
            self.wrote = False

        def execute(self, sql, parameters=()):
            if "FROM comments c" in sql and not self.wrote:
                self.wrote = True
                writer = connect(path)
                try:
                    at = utcnow()
                    comment = writer.execute(
                        "INSERT INTO comments(ticket_id,author_id,message,created_at) VALUES (?,?,?,?)",
                        (ticket["id"], user["id"], "Concurrent discussion update.", at),
                    )
                    writer.execute(
                        "UPDATE tickets SET version=version+1,updated_at=? WHERE id=?",
                        (at, ticket["id"]),
                    )
                    service.audit(
                        writer,
                        ticket["id"],
                        user["id"],
                        "commented",
                        {"comment_id": {"old": None, "new": comment.lastrowid}},
                        at=at,
                    )
                    writer.commit()
                finally:
                    writer.close()
            return self.inner.execute(sql, parameters)

        def close(self):
            self.inner.close()

    with monkeypatch.context() as patch:
        patch.setattr(service, "connect", lambda _: ConcurrentRead())
        response = client.get(f"/tickets/{ticket['id']}", headers=h).json()["ticket"]
    assert response["version"] == 1 and response["comments"] == [] and len(response["events"]) == 1
    fresh = client.get(f"/tickets/{ticket['id']}", headers=h).json()["ticket"]
    assert fresh["version"] == 2 and len(fresh["comments"]) == 1 and len(fresh["events"]) == 2


def test_audit_failure_rolls_back_ticket_comment_and_version_changes(desk, monkeypatch):
    """Inject failure after the business write: no orphaned changes may commit."""
    client, path = desk
    headers, _ = sign_in(client)

    def fail_audit(*args, **kwargs):
        raise RuntimeError("Injected history-write failure")

    with monkeypatch.context() as patch:
        patch.setattr(service, "audit", fail_audit)
        with pytest.raises(RuntimeError, match="Injected history-write failure"):
            submit(client, headers)
    conn = connect(path)
    try:
        assert conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    finally:
        conn.close()

    ticket, _ = submit(client, headers)
    with monkeypatch.context() as patch:
        patch.setattr(service, "audit", fail_audit)
        with pytest.raises(RuntimeError, match="Injected history-write failure"):
            client.patch(
                f"/tickets/{ticket['id']}",
                headers=headers,
                json={"expected_version": 1, "priority": "High"},
            )
        with pytest.raises(RuntimeError, match="Injected history-write failure"):
            client.post(
                f"/tickets/{ticket['id']}/comments",
                headers=headers,
                json={"message": "This update must be rolled back with its history."},
            )
    fresh = client.get(f"/tickets/{ticket['id']}", headers=headers).json()["ticket"]
    assert fresh["version"] == 1 and fresh["priority"] == "Normal"
    assert fresh["comments"] == [] and len(fresh["events"]) == 1
