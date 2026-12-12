"""Run a read-only report against the local Support Desk database."""

import argparse
import os
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = {
    "latest": (
        "Five most recent requests",
        """SELECT id, title, status, team, synthetic
FROM tickets
ORDER BY created_at DESC, id DESC
LIMIT 5;""",
    ),
    "workload": (
        "Open requests by team",
        """SELECT COALESCE(team, 'Unassigned') AS team, COUNT(*) AS open_tickets
FROM tickets
WHERE status NOT IN ('Resolved', 'Closed')
GROUP BY team
ORDER BY open_tickets DESC, team;""",
    ),
    "people": (
        "Recent requests and requesters",
        """SELECT t.id, t.title, u.display_name AS requester, t.status
FROM tickets AS t
JOIN users AS u ON u.id = t.requester_id
ORDER BY t.id DESC
LIMIT 5;""",
    ),
    "provenance": (
        "Requests by source",
        "SELECT source, COUNT(*) AS tickets FROM tickets GROUP BY source;",
    ),
    "status": (
        "Requests by current status",
        """SELECT status, COUNT(*) AS tickets
FROM tickets
GROUP BY status
ORDER BY tickets DESC, status;""",
    ),
    "response": (
        "First response time for tickets with a reply",
        """SELECT COUNT(*) AS all_tickets,
       COUNT(first_response_at) AS responded_tickets,
       COUNT(*) - COUNT(first_response_at) AS without_response,
       ROUND(AVG((julianday(first_response_at) - julianday(created_at)) * 24), 3) AS avg_response_hours
FROM tickets;""",
    ),
    "resolution": (
        "Time to latest resolution for resolved and closed tickets",
        """SELECT COUNT(resolved_at) AS resolved_sample,
       ROUND(AVG((julianday(resolved_at) - julianday(created_at)) * 24), 3) AS avg_resolution_hours
FROM tickets
WHERE status IN ('Resolved', 'Closed');""",
    ),
    "join_check": (
        "Ticket and comment counts after joining the tables",
        """SELECT COUNT(*) AS joined_rows,
       COUNT(DISTINCT t.id) AS distinct_tickets,
       COUNT(c.id) AS comments
FROM tickets AS t
LEFT JOIN comments AS c ON c.ticket_id = t.id;""",
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("example", choices=EXAMPLES, nargs="?", default="latest")
    parser.add_argument(
        "--db",
        type=Path,
        default=Path(os.environ.get("SUPPORTDESK_DB", ROOT / "data" / "supportdesk.db")),
    )
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Database not found. Run python run.py first, or provide --db PATH.")
    explanation, query = EXAMPLES[args.example]
    print(explanation + "\n\n" + query + "\n")
    connection = sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        for row in connection.execute(query):
            print(dict(row))
    finally:
        connection.close()


if __name__ == "__main__":
    main()
