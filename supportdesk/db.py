"""SQLite schema, connections, and explicitly synthetic demonstration records."""

from contextlib import contextmanager, closing
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3

from .auth import DEMO_PASSWORD, hash_password, utcnow

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TAXONOMY = [
    {"name": "Layout", "team": "Rendering"},
    {"name": "JavaScript Engine", "team": "Runtime"},
    {"name": "Networking", "team": "Connectivity"},
    {"name": "Audio/Video: Playback", "team": "Media"},
    {"name": "Graphics", "team": "Rendering"},
]
STATUSES = ["New", "Triaged", "In Progress", "Waiting for Requester", "Resolved", "Closed"]
PRIORITIES = ["Low", "Normal", "High"]
SCHEMA = """
CREATE TABLE IF NOT EXISTS teams (name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS categories (
 name TEXT PRIMARY KEY, team TEXT NOT NULL REFERENCES teams(name)
);
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, display_name TEXT NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('requester','agent','supervisor')),
 team TEXT REFERENCES teams(name), password_hash TEXT NOT NULL,
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
 token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
 created_at TEXT NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tickets (
 id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, description TEXT NOT NULL,
 priority TEXT NOT NULL CHECK(priority IN ('Low','Normal','High')),
 status TEXT NOT NULL CHECK(status IN ('New','Triaged','In Progress','Waiting for Requester','Resolved','Closed')),
 category TEXT REFERENCES categories(name), team TEXT REFERENCES teams(name),
 assignee_id INTEGER REFERENCES users(id), requester_id INTEGER NOT NULL REFERENCES users(id),
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL, first_response_at TEXT,
 resolved_at TEXT, closed_at TEXT, version INTEGER NOT NULL DEFAULT 1,
 reopen_count INTEGER NOT NULL DEFAULT 0,
 prediction_json TEXT NOT NULL DEFAULT '{}', prediction_reviewed_at TEXT,
 prediction_reviewed_by INTEGER REFERENCES users(id), prediction_accepted INTEGER,
 synthetic INTEGER NOT NULL DEFAULT 0 CHECK(synthetic IN (0,1)),
 source TEXT NOT NULL DEFAULT 'user_entered', request_id TEXT NOT NULL,
 request_hash TEXT NOT NULL, UNIQUE(requester_id, request_id)
);
CREATE TABLE IF NOT EXISTS comments (
 id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id INTEGER NOT NULL REFERENCES tickets(id),
 author_id INTEGER NOT NULL REFERENCES users(id), message TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
 id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id INTEGER NOT NULL REFERENCES tickets(id),
 actor_id INTEGER NOT NULL REFERENCES users(id), event_type TEXT NOT NULL,
 changes_json TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tickets_team_status ON tickets(team,status);
CREATE INDEX IF NOT EXISTS idx_tickets_requester ON tickets(requester_id);
CREATE INDEX IF NOT EXISTS idx_events_ticket ON events(ticket_id,id);
CREATE INDEX IF NOT EXISTS idx_comments_ticket ON comments(ticket_id,id);
"""


def default_db_path():
    return Path(os.environ.get("SUPPORTDESK_DB", str(ROOT / "data" / "supportdesk.db")))


def connect(path=None):
    path = Path(path or default_db_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


@contextmanager
def transaction(path=None):
    conn = connect(path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def taxonomy():
    path = ROOT / "artifacts" / "taxonomy.json"
    if path.exists():
        raw = json.loads(path.read_text(encoding="utf-8"))
        rows = raw.get("categories", raw) if isinstance(raw, dict) else raw
        if rows and all(
            isinstance(x, dict)
            and isinstance(x.get("name"), str)
            and isinstance(x.get("team"), str)
            for x in rows
        ):
            return rows
    return DEFAULT_TAXONOMY


def initialize(path=None, seed=True):
    with closing(connect(path)) as conn, conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
        cats = taxonomy()
        for cat in cats:
            conn.execute("INSERT OR IGNORE INTO teams(name) VALUES (?)", (cat["team"],))
            conn.execute(
                "INSERT OR IGNORE INTO categories(name,team) VALUES (?,?)",
                (cat["name"], cat["team"]),
            )
        teams = list(dict.fromkeys(x["team"] for x in cats))
        first = teams[0]
        second = teams[1] if len(teams) > 1 else first
        third = teams[2] if len(teams) > 2 else second
        users = [
            (1, "maya.requester", "Maya Chen", "requester", None),
            (2, "jules.requester", "Jules Morgan", "requester", None),
            (3, "alex.agent", "Alex Rivera", "agent", first),
            (4, "riley.agent", "Riley Park", "agent", second),
            (5, "sam.supervisor", "Sam Taylor", "supervisor", None),
            (6, "casey.agent", "Casey Ellis", "agent", third),
        ]
        if len(teams) > 3:
            users.append((7, "taylor.agent", "Taylor Brooks", "agent", teams[3]))
        for user in users:
            if not conn.execute("SELECT id FROM users WHERE id=?", (user[0],)).fetchone():
                conn.execute(
                    "INSERT INTO users(id,username,display_name,role,team,password_hash,created_at) VALUES (?,?,?,?,?,?,?)",
                    (*user, hash_password(DEMO_PASSWORD), utcnow()),
                )
        if seed and conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 0:
            seed_tickets(conn, cats)


def seed_tickets(conn, cats):
    """Create 18 fictional tickets spanning five categories and all six states."""
    examples = [
        (
            "Document text overlaps after resizing",
            "Narrowing the preview window moves the last line of the heading over the first paragraph.",
        ),
        (
            "Chart flickers when scrolling the page",
            "The sales chart flashes white on each scroll. The table below stays visible.",
        ),
        (
            "Connection hangs while loading a report",
            "The monthly report stays on Connecting after a change from Wi-Fi to a wired network.",
        ),
        (
            "Form field loses its selected value",
            "Saving a draft resets the region field. The other entries are still there.",
        ),
        (
            "Audio drifts out of sync",
            "After seeking ahead in a recorded meeting, the sound lags behind the video by two seconds.",
        ),
        (
            "Preview panel clips the final paragraph",
            "The export includes the last three lines but the print preview cuts them off.",
        ),
        (
            "Background tab uses excessive graphics memory",
            "Keeping the map open in a background tab doubles graphics memory use in ten minutes.",
        ),
        (
            "Upload retry does not finish",
            "After the network reconnects, Retry restarts the progress bar but never completes the upload.",
        ),
        (
            "Keyboard focus skips a required field",
            "Pressing Tab after selecting the account skips the required billing code and goes straight to Save.",
        ),
        (
            "Video becomes blurred after zooming",
            "Expanding a recording to full screen leaves the video blurry until playback is restarted.",
        ),
        (
            "Printed report has a missing footer",
            "The page number and date disappear on page two when the report is printed in landscape.",
        ),
        (
            "Heatmap colours disappear after refresh",
            "Refreshing a dashboard clears the heatmap colours while the values remain visible.",
        ),
        (
            "Download stalls after reconnecting",
            "A paused download stays at 80% after reconnecting to the network and clicking Resume.",
        ),
        (
            "Newly added button ignores a click",
            "The first click on a new row's Edit button has no effect. Reloading the page makes it work.",
        ),
        (
            "Video stops when subtitles are enabled",
            "Turning on captions pauses the video but leaves the audio playing.",
        ),
        (
            "Layout shifts when opening the sidebar",
            "The sidebar pushes the Save button beyond the right edge at tablet width.",
        ),
        (
            "Exported chart loses its legend",
            "The legend is visible on screen but turns into an empty rectangle in the exported image.",
        ),
        (
            "Report times out on initial load",
            "The first request times out after 30 seconds. A second request returns the same report immediately.",
        ),
    ]
    now = datetime.now(timezone.utc)

    def iso(dt):
        return dt.isoformat(timespec="microseconds")

    for i, (title, description) in enumerate(examples):
        cat = cats[i % len(cats)]
        status = STATUSES[i % len(STATUSES)]
        created = now - timedelta(days=14 - i // 2, hours=i % 5)
        category = None if status == "New" else cat["name"]
        team = None if status == "New" else cat["team"]
        assigned = (
            conn.execute(
                "SELECT id FROM users WHERE role='agent' AND team=? ORDER BY id LIMIT 1", (team,)
            ).fetchone()
            if team
            else None
        )
        agent_id = assigned[0] if assigned else None
        requester = 1 if i % 2 == 0 else 2
        first_response = created + timedelta(hours=2 + i % 3) if status != "New" else None
        resolved = created + timedelta(hours=10 + i) if status in ("Resolved", "Closed") else None
        closed = resolved + timedelta(hours=2) if status == "Closed" else None
        updated = closed or resolved or first_response or created
        prediction = {
            "status": "unavailable",
            "category": None,
            "confidence": None,
            "model_version": None,
            "reason": "Sample ticket without a prediction.",
        }
        cur = conn.execute(
            """INSERT INTO tickets(title,description,priority,status,category,team,assignee_id,requester_id,
            created_at,updated_at,first_response_at,resolved_at,closed_at,prediction_json,synthetic,source,request_id,request_hash)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,'synthetic_demo',?,?)""",
            (
                title,
                description,
                PRIORITIES[i % 3],
                status,
                category,
                team,
                agent_id,
                requester,
                iso(created),
                iso(updated),
                iso(first_response) if first_response else None,
                iso(resolved) if resolved else None,
                iso(closed) if closed else None,
                json.dumps(prediction),
                f"seed-{i}",
                f"seed-{i}",
            ),
        )
        tid = cur.lastrowid
        conn.execute(
            "INSERT INTO events(ticket_id,actor_id,event_type,changes_json,reason,created_at) VALUES (?,?,?,?,?,?)",
            (
                tid,
                requester,
                "created",
                json.dumps({"status": {"old": None, "new": "New"}}),
                "Synthetic example",
                iso(created),
            ),
        )
        if first_response:
            actor = agent_id or 5
            conn.execute(
                "INSERT INTO comments(ticket_id,author_id,message,created_at) VALUES (?,?,?,?)",
                (tid, actor, "We are checking the steps you reported.", iso(first_response)),
            )
            steps = ["Triaged"]
            if status in ("In Progress", "Waiting for Requester", "Resolved", "Closed"):
                steps.append("In Progress")
            if status in ("Waiting for Requester", "Resolved"):
                steps.append(status)
            elif status == "Closed":
                steps.extend(["Resolved", "Closed"])
            previous = "New"
            for idx, target in enumerate(steps):
                event_at = (
                    closed
                    if target == "Closed"
                    else resolved
                    if target == "Resolved"
                    else created + timedelta(minutes=30 * (idx + 1))
                )
                conn.execute(
                    "INSERT INTO events(ticket_id,actor_id,event_type,changes_json,reason,created_at) VALUES (?,?,?,?,?,?)",
                    (
                        tid,
                        actor,
                        "updated",
                        json.dumps({"status": {"old": previous, "new": target}}),
                        "Synthetic example",
                        iso(event_at),
                    ),
                )
                previous = target
