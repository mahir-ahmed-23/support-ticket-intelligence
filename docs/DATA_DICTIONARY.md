# Operational data dictionary

[SQLite schema](../supportdesk/db.py) · [API rules](API.md)

`PK` denotes a primary key and `FK` a foreign key. Timestamps use ISO 8601 in UTC.

## Teams, accounts and sessions

| Table.field | Storage and constraint | Meaning |
| --- | --- | --- |
| `teams.name` | TEXT PK | Team identifier used by categories, agents and tickets |
| `categories.name` | TEXT PK | Supported classification label |
| `categories.team` | TEXT, required FK to teams | Configured destination for a confirmed category |
| `users.id` | INTEGER PK | Local user identifier |
| `users.username` | TEXT, required, unique | Demo login name |
| `users.display_name` | TEXT, required | Fictional name shown in the app |
| `users.role` | TEXT, required CHECK | `requester`, `agent`, or `supervisor` |
| `users.team` | TEXT, nullable FK to teams | Team affiliation used to enforce agent scope |
| `users.password_hash` | TEXT, required | Salted password hash, excluded from API responses |
| `users.created_at` | TEXT, required | Time the local identity was created |
| `sessions.token_hash` | TEXT PK | SHA-256 digest of the session token |
| `sessions.user_id` | INTEGER, required FK to users | Signed-in identity |
| `sessions.created_at` | TEXT, required | Session creation time |
| `sessions.expires_at` | TEXT, required | Session expiry, eight hours after creation |

## Tickets

Each row in `tickets` holds one request in its current state. The pair `(requester_id, request_id)` is unique. The API omits request IDs and content hashes from responses.

| Field | Storage and constraint | Meaning and application rule |
| --- | --- | --- |
| `id` | INTEGER PK AUTOINCREMENT | Ticket number displayed with an `SD-` prefix |
| `title` | TEXT, required | 5–180 characters, the only text used by the classifier |
| `description` | TEXT, required | 20–10,000 characters, investigation context for people |
| `priority` | TEXT, required CHECK | Low, Normal or High. Staff may revise the initial priority. |
| `status` | TEXT, required CHECK | New, Triaged, In Progress, Waiting for Requester, Resolved or Closed |
| `category` | TEXT, nullable FK to categories | Human-confirmed category, separate from the original prediction |
| `team` | TEXT, nullable FK to teams | Confirmed responsible team, must match the configured category rule when a category is present |
| `assignee_id` | INTEGER, nullable FK to users | Individual support agent, must belong to the selected team |
| `requester_id` | INTEGER, required FK to users | Person who submitted the ticket |
| `created_at` | TEXT, required | Original creation time, remains the starting point for duration metrics |
| `updated_at` | TEXT, required | Latest ticket or comment update |
| `first_response_at` | TEXT, nullable | First public comment by authorised staff other than the requester |
| `resolved_at` | TEXT, nullable | Latest resolution, cleared when reopened |
| `closed_at` | TEXT, nullable | Latest closure, cleared when reopened |
| `version` | INTEGER, required, default 1 | Advances with each change. Edits must include the last version read. |
| `reopen_count` | INTEGER, required, default 0 | Number of transitions from Resolved/Closed back to In Progress |
| `prediction_json` | TEXT, required, default `{}` | Original model recommendation/fallback snapshot, format below |
| `prediction_reviewed_at` | TEXT, nullable | Time of the currently recorded category review |
| `prediction_reviewed_by` | INTEGER, nullable FK to users | User who made that review |
| `prediction_accepted` | INTEGER, nullable | 1 if reviewed category equals suggestion, 0 if it differs, NULL without a recorded review |
| `synthetic` | INTEGER, required CHECK 0/1 | 1 for seeded fictional scenarios, 0 for tickets entered using the app |
| `source` | TEXT, required, default `user_entered` | `synthetic_demo` for seeds or `user_entered` for submitted demo requests |
| `request_id` | TEXT, required | Client UUID for user submissions, seeds use deterministic `seed-…` values |
| `request_hash` | TEXT, required | Hash of title, description and priority, detects conflicting reuse of a submission ID |

## Prediction snapshot

The `prediction_json` field preserves the original model output. A reviewer updates separate category and review fields.

| JSON key | Meaning |
| --- | --- |
| `status` | `suggested`, `review`, or `unavailable` |
| `category` | Candidate category when available, otherwise null |
| `confidence` | Uncalibrated score between 0 and 1 when available |
| `model_version` | Identifier of the model used, when available |
| `reason` | Human-readable explanation of the recommendation or fallback |

## Comments and events

The API only appends comments and events. Direct database access can modify these records.

| Table.field | Storage and constraint | Meaning |
| --- | --- | --- |
| `comments.id` | INTEGER PK AUTOINCREMENT | Comment identifier |
| `comments.ticket_id` | INTEGER, required FK to tickets | Ticket being discussed |
| `comments.author_id` | INTEGER, required FK to users | Comment author |
| `comments.message` | TEXT, required | 1–5,000 characters after trimming, excluding null characters |
| `comments.created_at` | TEXT, required | Comment creation time |
| `events.id` | INTEGER PK AUTOINCREMENT | History-event identifier |
| `events.ticket_id` | INTEGER, required FK to tickets | Affected ticket |
| `events.actor_id` | INTEGER, required FK to users | User responsible for the action |
| `events.event_type` | TEXT, required | Application event such as created, updated, commented or reopened |
| `events.changes_json` | TEXT, required | Mapping of changed fields to `{old, new}` values |
| `events.reason` | TEXT, required, default empty | Decision/resolution/reopening note when supplied or required |
| `events.created_at` | TEXT, required | Time the history event was recorded |

## Relationships

| Relationship | Cardinality | Consequence for analysis |
| --- | --- | --- |
| Requester → tickets | One to many | Join `requester_id` to user ID for names |
| Team → categories | One to many | Several supported categories can share a team |
| Team → tickets | One to many, ticket team optional | Keep Unassigned as a visible workload group |
| Assignee → tickets | One to many, assignee optional | A ticket can have a team without an assigned agent |
| Ticket → comments | One to many | Count distinct ticket IDs after joining comments |
| Ticket → events | One to many | Count events for transitions, tickets for current backlog |
| User → sessions | One to many | Exclude session records from workload measures |

Aggregate comments and events by ticket before joining them to measure workload. The [model benchmark](DATA_AUDIT.md) is stored separately.
