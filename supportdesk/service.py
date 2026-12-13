"""Application rules. Each ticket action is a single atomic transaction."""

import hashlib
import json
import logging
import re

from .auth import safe_user, utcnow
from .db import STATUSES, PRIORITIES, connect, transaction

LOG = logging.getLogger(__name__)
TRANSITIONS = {
    "New": ["Triaged"],
    "Triaged": ["In Progress"],
    "In Progress": ["Waiting for Requester", "Resolved"],
    "Waiting for Requester": ["In Progress", "Resolved"],
    "Resolved": ["Closed", "In Progress"],
    "Closed": ["In Progress"],
}
SELECT_TICKETS = """SELECT t.*,r.display_name AS requester_name,a.display_name AS assignee_name
 FROM tickets t JOIN users r ON r.id=t.requester_id LEFT JOIN users a ON a.id=t.assignee_id"""


class ServiceError(Exception):
    def __init__(self, status, detail):
        self.status = status
        self.detail = detail
        super().__init__(detail)


def scope_clause(user, alias="t"):
    if user["role"] == "supervisor":
        return "1=1", []
    if user["role"] == "agent":
        return f"({alias}.team=? OR {alias}.requester_id=?)", [user["team"], user["id"]]
    return f"{alias}.requester_id=?", [user["id"]]


def can_manage(user, ticket):
    return user["role"] == "supervisor" or (
        user["role"] == "agent" and ticket["team"] is not None and ticket["team"] == user["team"]
    )


def fetch_ticket(conn, user, ticket_id):
    where, args = scope_clause(user)
    row = conn.execute(SELECT_TICKETS + f" WHERE t.id=? AND {where}", [ticket_id, *args]).fetchone()
    if row is None:
        # Hide the existence of another requester's or team's ticket.
        raise ServiceError(404, "Ticket not found or not available to this account.")
    return row


def as_ticket(conn, user, row, detail=False):
    result = dict(row)
    result["prediction"] = json.loads(result.pop("prediction_json"))
    # Older records stored the top category even when the score was below
    # threshold. Keep that snapshot intact without exposing it as a suggestion.
    if result["prediction"].get("status") != "suggested":
        result["prediction"]["category"] = None
        result["prediction_reviewed_at"] = None
        result["prediction_reviewed_by"] = None
        result["prediction_accepted"] = None
    result["synthetic"] = bool(result["synthetic"])
    result.pop("request_hash", None)
    result.pop("request_id", None)
    result["allowed_transitions"] = TRANSITIONS[result["status"]] if can_manage(user, row) else []
    result["can_manage"] = can_manage(user, row)
    if detail:
        result["comments"] = [
            dict(x)
            for x in conn.execute(
                """SELECT c.id,c.author_id,u.display_name AS author_name,
          u.role AS author_role,c.message,c.created_at FROM comments c JOIN users u ON u.id=c.author_id
          WHERE c.ticket_id=? ORDER BY c.created_at,c.id""",
                (row["id"],),
            )
        ]
        result["events"] = []
        for x in conn.execute(
            """SELECT e.id,e.event_type,e.actor_id,u.display_name AS actor_name,e.created_at,
          e.changes_json,e.reason FROM events e JOIN users u ON u.id=e.actor_id
          WHERE e.ticket_id=? ORDER BY e.created_at,e.id""",
            (row["id"],),
        ):
            event = dict(x)
            event["changes"] = json.loads(event.pop("changes_json"))
            result["events"].append(event)
    return result


def get_ticket(path, user, ticket_id):
    conn = connect(path)
    try:
        # Keep the row/version, discussion and history on one consistent view.
        conn.execute("BEGIN")
        return as_ticket(conn, user, fetch_ticket(conn, user, ticket_id), detail=True)
    finally:
        conn.close()


def list_tickets(
    path, user, search=None, status=None, priority=None, category=None, limit=25, offset=0
):
    where, args = scope_clause(user)
    clauses = [where]
    if status:
        if status not in STATUSES:
            raise ServiceError(422, "Unknown status filter.")
        clauses.append("t.status=?")
        args.append(status)
    if priority:
        if priority not in PRIORITIES:
            raise ServiceError(422, "Unknown priority filter.")
        clauses.append("t.priority=?")
        args.append(priority)
    if category:
        clauses.append("t.category=?")
        args.append(category)
    if search:
        # Normalize only the ID comparison. A title may itself mention SD-0018.
        number = re.fullmatch(r"(?:SD-)?([0-9]+)", search.strip(), re.IGNORECASE)
        ticket_id = number[1].lstrip("0") if number else None
        # LIKE wildcards are escaped so user input is treated as a literal phrase.
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        clauses.append(
            "(t.title LIKE ? ESCAPE '\\' OR t.description LIKE ? ESCAPE '\\' OR CAST(t.id AS TEXT)=?)"
        )
        args.extend([f"%{escaped}%", f"%{escaped}%", ticket_id])
    conn = connect(path)
    try:
        # The count, full-result summary, and page share one read snapshot even
        # when another connection changes a ticket while this response is built.
        conn.execute("BEGIN")
        filters = " AND ".join(clauses)
        counts = dict(
            conn.execute(
                f"""SELECT COUNT(*) AS total,
          COALESCE(SUM(status NOT IN ('Resolved','Closed')),0) AS open,
          COALESCE(SUM(status='New'),0) AS awaiting_triage,
          COALESCE(SUM(priority='High' AND status NOT IN ('Resolved','Closed')),0) AS high_priority_open,
          COALESCE(SUM(status IN ('Resolved','Closed')),0) AS resolved_or_closed
          FROM tickets t WHERE {filters}""",
                args,
            ).fetchone()
        )
        total = counts.pop("total")
        # A beyond-end page is empty, including offsets larger than SQLite's
        # signed integer range; those values never need to be bound to SQL.
        rows = (
            conn.execute(
                SELECT_TICKETS
                + " WHERE "
                + filters
                + " ORDER BY t.updated_at DESC,t.id DESC LIMIT ? OFFSET ?",
                [*args, limit, offset],
            ).fetchall()
            if offset < total
            else []
        )
        return {
            "tickets": [as_ticket(conn, user, r) for r in rows],
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": offset + len(rows) < total,
            "summary": counts,
        }
    finally:
        conn.close()


def safe_prediction(title, description):
    fallback = {
        "status": "unavailable",
        "category": None,
        "confidence": None,
        "model_version": None,
        "reason": "Prediction is currently unavailable. A support agent will review the ticket.",
    }
    try:
        from .predictor import predict_ticket

        result = predict_ticket(title, description)
        if not isinstance(result, dict):
            return fallback
        if result.get("status") not in ("suggested", "review", "unavailable"):
            return fallback
        clean = {
            key: result.get(key)
            for key in ("status", "category", "confidence", "model_version", "reason")
        }
        if clean["category"] is not None and not isinstance(clean["category"], str):
            return fallback
        if clean["model_version"] is not None and not isinstance(clean["model_version"], str):
            return fallback
        if clean["reason"] is not None and not isinstance(clean["reason"], str):
            return fallback
        if clean["status"] == "suggested" and not clean["category"]:
            return fallback
        confidence = clean["confidence"]
        if confidence is not None:
            confidence = float(confidence)
            if not 0 <= confidence <= 1:
                return fallback
            clean["confidence"] = confidence
        return clean
    except Exception:
        LOG.warning(
            "Prediction unavailable; ticket continues through manual review.", exc_info=True
        )
        return fallback


def audit(conn, ticket_id, actor_id, event_type, changes, reason="", at=None):
    conn.execute(
        "INSERT INTO events(ticket_id,actor_id,event_type,changes_json,reason,created_at) VALUES (?,?,?,?,?,?)",
        (ticket_id, actor_id, event_type, json.dumps(changes), reason, at or utcnow()),
    )


def create_ticket(path, user, payload):
    raw = payload.model_dump(mode="json") if hasattr(payload, "model_dump") else payload
    request_id = str(raw["request_id"])
    fingerprint = hashlib.sha256(
        json.dumps(
            {key: raw[key] for key in ("title", "description", "priority")}, sort_keys=True
        ).encode()
    ).hexdigest()
    conn = connect(path)
    try:
        prior = conn.execute(
            "SELECT id,request_hash FROM tickets WHERE requester_id=? AND request_id=?",
            (user["id"], request_id),
        ).fetchone()
        if prior:
            if prior["request_hash"] != fingerprint:
                raise ServiceError(
                    409, "This submission ID was already used for different content."
                )
            return get_ticket(path, user, prior["id"])
    finally:
        conn.close()
    prediction = safe_prediction(raw["title"], raw["description"])
    with transaction(path) as conn:
        # Check again inside the transaction to handle simultaneous identical submissions.
        prior = conn.execute(
            "SELECT id,request_hash FROM tickets WHERE requester_id=? AND request_id=?",
            (user["id"], request_id),
        ).fetchone()
        if prior:
            if prior["request_hash"] != fingerprint:
                raise ServiceError(
                    409, "This submission ID was already used for different content."
                )
            tid = prior["id"]
        else:
            if (
                prediction["category"]
                and not conn.execute(
                    "SELECT name FROM categories WHERE name=?", (prediction["category"],)
                ).fetchone()
            ):
                prediction.update(
                    status="review",
                    category=None,
                    confidence=None,
                    reason="The predicted category is not configured; manual review is required.",
                )
            now = utcnow()
            cur = conn.execute(
                """INSERT INTO tickets(title,description,priority,status,requester_id,created_at,updated_at,
              prediction_json,request_id,request_hash) VALUES (?,?,?,'New',?,?,?,?,?,?)""",
                (
                    raw["title"],
                    raw["description"],
                    raw["priority"],
                    user["id"],
                    now,
                    now,
                    json.dumps(prediction),
                    request_id,
                    fingerprint,
                ),
            )
            tid = cur.lastrowid
            audit(conn, tid, user["id"], "created", {"status": {"old": None, "new": "New"}}, at=now)
    return get_ticket(path, user, tid)


def patch_ticket(path, user, ticket_id, payload):
    updates = (
        payload.model_dump(exclude_unset=True) if hasattr(payload, "model_dump") else dict(payload)
    )
    expected = updates.pop("expected_version")
    reason = (updates.pop("reason", None) or "").strip()
    if not updates:
        raise ServiceError(422, "Provide at least one field to update.")
    with transaction(path) as conn:
        old = dict(fetch_ticket(conn, user, ticket_id))
        if not can_manage(user, old):
            raise ServiceError(
                403, "Only the assigned team or a supervisor can manage this ticket."
            )
        if old["version"] != expected:
            raise ServiceError(
                409, "This ticket changed since you opened it. Refresh and try again."
            )
        if (
            updates.get("status", old["status"]) is None
            or updates.get("priority", old["priority"]) is None
        ):
            raise ServiceError(422, "Status and priority cannot be empty.")
        new = {**old, **updates}
        if new["category"] is not None:
            category = conn.execute(
                "SELECT name,team FROM categories WHERE name=?", (new["category"],)
            ).fetchone()
            if category is None:
                raise ServiceError(422, "Unknown category.")
            if "team" in updates and updates["team"] != category["team"]:
                raise ServiceError(422, "The team must match the configured category-to-team rule.")
            new["team"] = category["team"]
        if (
            new["team"] is not None
            and not conn.execute("SELECT name FROM teams WHERE name=?", (new["team"],)).fetchone()
        ):
            raise ServiceError(422, "Unknown team.")
        if user["role"] == "agent" and new["team"] != user["team"]:
            raise ServiceError(403, "A supervisor must transfer a ticket to another team.")
        if "assignee_id" not in updates and old["assignee_id"] and old["team"] != new["team"]:
            new["assignee_id"] = None
        if new["assignee_id"] is not None:
            assignee = conn.execute(
                "SELECT role,team FROM users WHERE id=?", (new["assignee_id"],)
            ).fetchone()
            if not assignee or assignee["role"] != "agent" or assignee["team"] != new["team"]:
                raise ServiceError(
                    422, "The assignee must be a support agent in the selected team."
                )
        if new["status"] != "New" and (not new["category"] or not new["team"]):
            raise ServiceError(422, "Choose a category and team before moving beyond New.")
        now = utcnow()
        if new["status"] != old["status"]:
            if new["status"] not in TRANSITIONS[old["status"]]:
                raise ServiceError(
                    422, f"Cannot move directly from {old['status']} to {new['status']}."
                )
            if old["status"] in ("Resolved", "Closed") and new["status"] == "In Progress":
                if len(reason) < 5:
                    raise ServiceError(
                        422, "A reopening reason of at least five characters is required."
                    )
                new["reopen_count"] += 1
                new["resolved_at"] = None
                new["closed_at"] = None
            if new["status"] == "Resolved":
                if len(reason) < 5:
                    raise ServiceError(
                        422, "A resolution note of at least five characters is required."
                    )
                new["resolved_at"] = now
            if new["status"] == "Closed":
                new["closed_at"] = now
        pred = json.loads(old["prediction_json"])
        if (
            "category" in updates
            and new["category"]
            and pred.get("status") == "suggested"
            and pred.get("category")
        ):
            new["prediction_reviewed_at"] = now
            new["prediction_reviewed_by"] = user["id"]
            new["prediction_accepted"] = int(new["category"] == pred["category"])
        elif "category" in updates and new["category"] is None:
            # Clearing a New ticket's decision returns it to pending review.
            # The prior review remains available in the immutable audit events.
            new["prediction_reviewed_at"] = None
            new["prediction_reviewed_by"] = None
            new["prediction_accepted"] = None
        fields = [
            "status",
            "category",
            "team",
            "assignee_id",
            "priority",
            "resolved_at",
            "closed_at",
            "reopen_count",
            "prediction_reviewed_at",
            "prediction_reviewed_by",
            "prediction_accepted",
        ]
        changes = {
            key: {"old": old[key], "new": new[key]} for key in fields if old[key] != new[key]
        }
        if not changes:
            raise ServiceError(422, "The submitted values do not change this ticket.")
        assignments = ",".join(f"{key}=?" for key in fields)
        conn.execute(
            f"UPDATE tickets SET {assignments},version=version+1,updated_at=? WHERE id=? AND version=?",
            [*[new[key] for key in fields], now, ticket_id, expected],
        )
        audit(
            conn,
            ticket_id,
            user["id"],
            "reopened" if new["reopen_count"] != old["reopen_count"] else "updated",
            changes,
            reason,
            now,
        )
    return get_ticket(path, user, ticket_id)


def add_comment(path, user, ticket_id, message):
    with transaction(path) as conn:
        ticket = fetch_ticket(conn, user, ticket_id)
        if ticket["status"] == "Closed":
            raise ServiceError(422, "Reopen the ticket before adding another comment.")
        now = utcnow()
        cur = conn.execute(
            "INSERT INTO comments(ticket_id,author_id,message,created_at) VALUES (?,?,?,?)",
            (ticket_id, user["id"], message, now),
        )
        first_response = ticket["first_response_at"]
        if (
            first_response is None
            and can_manage(user, ticket)
            and user["id"] != ticket["requester_id"]
        ):
            first_response = now
        conn.execute(
            "UPDATE tickets SET first_response_at=?,updated_at=?,version=version+1 WHERE id=?",
            (first_response, now, ticket_id),
        )
        audit(
            conn,
            ticket_id,
            user["id"],
            "commented",
            {"comment_id": {"old": None, "new": cur.lastrowid}},
            at=now,
        )
    return get_ticket(path, user, ticket_id)


def metadata(path, user):
    conn = connect(path)
    try:
        cats = [dict(r) for r in conn.execute("SELECT name,team FROM categories ORDER BY name")]
        teams = [r[0] for r in conn.execute("SELECT name FROM teams ORDER BY name")]
        if user["role"] == "supervisor":
            users = conn.execute("SELECT * FROM users ORDER BY role,display_name").fetchall()
        elif user["role"] == "agent":
            users = conn.execute(
                "SELECT * FROM users WHERE role='agent' AND team=? ORDER BY display_name",
                (user["team"],),
            ).fetchall()
        else:
            users = []
        return {
            "categories": cats,
            "teams": teams,
            "users": [safe_user(r) for r in users],
            "statuses": STATUSES,
            "priorities": PRIORITIES,
        }
    finally:
        conn.close()


def analytics(path, user):
    if user["role"] == "requester":
        raise ServiceError(403, "Operational analysis is available to support staff only.")
    # Staff operational metrics cover their team, excluding any personal ticket assigned elsewhere.
    where, args = ("1=1", []) if user["role"] == "supervisor" else ("t.team=?", [user["team"]])
    now = utcnow()
    conn = connect(path)
    try:
        # Keep the headline totals, breakdowns, and daily series on the same
        # committed database snapshot while other users continue making edits.
        conn.execute("BEGIN")
        totals = dict(
            conn.execute(
                f"""SELECT COUNT(*) AS tickets,
          COALESCE(SUM(status NOT IN ('Resolved','Closed')),0) AS open,
          COALESCE(SUM(status='Resolved'),0) AS resolved,COALESCE(SUM(status='Closed'),0) AS closed,
          COALESCE(SUM(team IS NULL),0) AS unassigned,COALESCE(SUM(synthetic),0) AS synthetic,
          COALESCE(SUM(status NOT IN ('Resolved','Closed') AND
            (julianday(?) - julianday(created_at))*24 > CASE priority WHEN 'High' THEN 24 WHEN 'Normal' THEN 48 ELSE 72 END),0) AS overdue,
          AVG(CASE WHEN first_response_at IS NOT NULL THEN (julianday(first_response_at)-julianday(created_at))*24 END) AS avg_first_response_hours,
          AVG(CASE WHEN status IN ('Resolved','Closed') AND resolved_at IS NOT NULL THEN (julianday(resolved_at)-julianday(created_at))*24 END) AS avg_resolution_hours,
          COALESCE(SUM(reopen_count>0),0) AS reopened_tickets,
          COUNT(CASE WHEN prediction_reviewed_at IS NOT NULL
                     AND json_extract(prediction_json,'$.status')='suggested'
                     THEN 1 END) AS reviewed_predictions,
          COUNT(CASE WHEN prediction_reviewed_at IS NOT NULL AND prediction_accepted=0
                     AND json_extract(prediction_json,'$.status')='suggested'
                     THEN 1 END) AS corrected_predictions,
          COALESCE(SUM(first_response_at IS NOT NULL),0) AS first_response_sample,
          COALESCE(SUM(status IN ('Resolved','Closed') AND resolved_at IS NOT NULL),0) AS resolution_sample
          FROM tickets t WHERE {where}""",
                [now, *args],
            ).fetchone()
        )
        for key in ("avg_first_response_hours", "avg_resolution_hours"):
            if totals[key] is not None:
                totals[key] = round(totals[key], 3)
        totals["correction_rate"] = (
            round(totals["corrected_predictions"] / totals["reviewed_predictions"], 4)
            if totals["reviewed_predictions"]
            else None
        )
        by_status = [
            dict(r)
            for r in conn.execute(
                f"SELECT status,COUNT(*) AS count FROM tickets t WHERE {where} GROUP BY status",
                args,
            )
        ]
        by_team = [
            dict(r)
            for r in conn.execute(
                f"SELECT COALESCE(team,'Unassigned') AS team,COUNT(*) AS total,SUM(status NOT IN ('Resolved','Closed')) AS open FROM tickets t WHERE {where} GROUP BY team",
                args,
            )
        ]
        by_category = [
            dict(r)
            for r in conn.execute(
                f"SELECT COALESCE(category,'Unclassified') AS category,COUNT(*) AS count FROM tickets t WHERE {where} GROUP BY category ORDER BY count DESC",
                args,
            )
        ]
        created = {
            r["date"]: r["count"]
            for r in conn.execute(
                f"SELECT substr(created_at,1,10) AS date,COUNT(*) AS count FROM tickets t WHERE {where} GROUP BY date",
                args,
            )
        }
        # This is last resolution for currently resolved/closed tickets, explicitly defined below.
        resolved = {
            r["date"]: r["count"]
            for r in conn.execute(
                f"SELECT substr(resolved_at,1,10) AS date,COUNT(*) AS count FROM tickets t WHERE {where} AND status IN ('Resolved','Closed') AND resolved_at IS NOT NULL GROUP BY date",
                args,
            )
        }
        daily = [
            {"date": date, "created": created.get(date, 0), "resolved": resolved.get(date, 0)}
            for date in sorted(created.keys() | resolved.keys())
        ]
        return {
            "scope": "All teams" if user["role"] == "supervisor" else user["team"],
            "generated_at": now,
            "totals": totals,
            "by_status": by_status,
            "by_team": by_team,
            "by_category": by_category,
            "daily": daily,
            "definitions": {
                "time_basis": "Elapsed UTC hours, 24/7. Waiting time is included; these are fictional demo targets.",
                "overdue": "Open tickets older than High:24h, Normal:48h, Low:72h from original creation. Reopening does not reset this clock.",
                "first_response": "First public comment from an authorised support agent/supervisor other than the requester. Status changes do not count.",
                "resolution": "Original creation to latest resolution, for currently Resolved/Closed tickets only. Includes waiting and reopening time; excludes currently open tickets.",
                "daily_resolved": "Last resolution dates of currently Resolved/Closed tickets, not a count of every historical resolution event.",
                "correction_rate": "Latest human-reviewed category differs from model suggestion / tickets with a reviewed suggestion. This is not held-out model accuracy.",
                "source": "Includes sample and user-created tickets visible to this account.",
            },
        }
    finally:
        conn.close()
