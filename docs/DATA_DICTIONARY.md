# Operational data dictionary

This describes the SQLite schema in `supportdesk/db.py`. The API and service add validation and workflow rules on top of database constraints. Direct editing of the local database can bypass those application rules and is not a supported user workflow.

`PK` means primary key; `FK` means foreign key. A nullable field may contain SQL `NULL`, which represents a missing value. Timestamps are ISO 8601 text in UTC. The database contains no real customer records when first initialised.

## Reference and identity tables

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
| `users.password_hash` | TEXT, required | Salted password-verifier representation; never included in API user objects |
| `users.created_at` | TEXT, required | Time the local identity was created |
| `sessions.token_hash` | TEXT PK | SHA-256 digest of the opaque session token, not the token itself |
| `sessions.user_id` | INTEGER, required FK to users | Signed-in identity |
| `sessions.created_at` | TEXT, required | Session creation time |
| `sessions.expires_at` | TEXT, required | Session expiry, eight hours after creation |

Users and teams are configured demo records. The current product has no user-administration screen or enterprise identity provider.

## Current ticket table

One row in `tickets` represents one request in its **current** state. Child comments and events store the discussion and history separately.

| Field | Storage and constraint | Meaning and application rule |
| --- | --- | --- |
| `id` | INTEGER PK AUTOINCREMENT | Ticket number; UI displays it with an `SD-` prefix |
| `title` | TEXT, required | 5–180 characters; the only text used by the classifier |
| `description` | TEXT, required | 20–10,000 characters; investigation context for people |
| `priority` | TEXT, required CHECK | Low, Normal or High; requester chooses it initially, staff may revise it |
| `status` | TEXT, required CHECK | New, Triaged, In Progress, Waiting for Requester, Resolved or Closed |
| `category` | TEXT, nullable FK to categories | Human-confirmed category; separate from the original prediction |
| `team` | TEXT, nullable FK to teams | Confirmed responsible team; must match the configured category rule when a category is present |
| `assignee_id` | INTEGER, nullable FK to users | Individual support agent; must belong to the selected team |
| `requester_id` | INTEGER, required FK to users | Person who submitted the ticket |
| `created_at` | TEXT, required | Original creation time; remains the starting point for duration metrics |
| `updated_at` | TEXT, required | Latest recorded ticket/comment mutation; not a substitute for resolution time |
| `first_response_at` | TEXT, nullable | First public comment by authorised staff other than the requester |
| `resolved_at` | TEXT, nullable | Latest resolution; cleared when reopened |
| `closed_at` | TEXT, nullable | Latest closure; cleared when reopened |
| `version` | INTEGER, required, default 1 | Increments on mutations; an edit must supply the version it read |
| `reopen_count` | INTEGER, required, default 0 | Number of transitions from Resolved/Closed back to In Progress |
| `prediction_json` | TEXT, required, default `{}` | Original model recommendation/fallback snapshot; format below |
| `prediction_reviewed_at` | TEXT, nullable | Time of the currently recorded category review |
| `prediction_reviewed_by` | INTEGER, nullable FK to users | User who made that review |
| `prediction_accepted` | INTEGER, nullable | 1 if reviewed category equals suggestion, 0 if it differs; NULL without a recorded review |
| `synthetic` | INTEGER, required CHECK 0/1 | 1 for seeded fictional scenarios; 0 for tickets entered using the app |
| `source` | TEXT, required, default `user_entered` | `synthetic_demo` for seeds or `user_entered` for submitted demo requests |
| `request_id` | TEXT, required | Client UUID for user submissions; seeds use deterministic `seed-…` values |
| `request_hash` | TEXT, required | Hash of title, description and priority; detects conflicting reuse of a submission ID |

The pair `(requester_id, request_id)` is unique. The same submission ID can be retried by the same requester only with the same content. Request IDs and content hashes are removed from ticket responses.

`synthetic=0` means “entered through the app”; it does **not** certify the ticket as a genuine incident or turn the demo into operational business evidence.

## Prediction snapshot

| JSON key | Meaning |
| --- | --- |
| `status` | `suggested`, `review`, or `unavailable` |
| `category` | Candidate category when available, otherwise null |
| `confidence` | Model score from 0 to 1 when available; not a calibrated guarantee |
| `model_version` | Identifier of the model used, when available |
| `reason` | Human-readable explanation of the recommendation or fallback |

The snapshot is not an extra relational table. Confirmation changes the ticket's category/review fields and records an event; it does not rewrite the original model output. See the model card for its input scope and review policy.

## Discussion and audit tables

| Table.field | Storage and constraint | Meaning |
| --- | --- | --- |
| `comments.id` | INTEGER PK AUTOINCREMENT | Comment identifier |
| `comments.ticket_id` | INTEGER, required FK to tickets | Ticket being discussed |
| `comments.author_id` | INTEGER, required FK to users | Comment author |
| `comments.message` | TEXT, required | 1–5,000 characters after trimming; null characters rejected |
| `comments.created_at` | TEXT, required | Comment creation time |
| `events.id` | INTEGER PK AUTOINCREMENT | History-event identifier |
| `events.ticket_id` | INTEGER, required FK to tickets | Affected ticket |
| `events.actor_id` | INTEGER, required FK to users | User responsible for the action |
| `events.event_type` | TEXT, required | Application event such as created, updated, commented or reopened |
| `events.changes_json` | TEXT, required | Mapping of changed fields to `{old, new}` values |
| `events.reason` | TEXT, required, default empty | Decision/resolution/reopening note when supplied or required |
| `events.created_at` | TEXT, required | Time the history event was recorded |

Comments and events are append-only through the current API. There is no public edit/delete endpoint for them. SQLite itself is not a tamper-proof audit store: a person with filesystem/database write access can change it.

## Relationships and calculation grain

| Relationship | Cardinality | Consequence for analysis |
| --- | --- | --- |
| Requester → tickets | One to many | Join `requester_id` to user ID for names |
| Team → categories | One to many | Several supported categories can share a team |
| Team → tickets | One to many; ticket team optional | Keep Unassigned as a visible workload group |
| Assignee → tickets | One to many; assignee optional | An unassigned individual can still have an assigned team |
| Ticket → comments | One to many | A join can repeat a ticket; use the correct counting grain |
| Ticket → events | One to many | Count events for transitions, tickets for current backlog |
| User → sessions | One to many | Sessions are security records, not analytic observations |

Open backlog is one count per current ticket. A join to comments or events can multiply rows and inflate counts or weight averages toward more active tickets. Aggregate at the ticket level before joining child details, or use distinct ticket IDs for counts.

Foreign keys are enabled on application connections. Explicit indexes cover team/status, requester, and comment/event lookup by ticket. Pagination orders by update time and ID. These choices support the small local workflow; no production scale claim is made.

## Model and source data are separate

The model benchmark is not stored in the operational SQLite tables. See `artifacts/cohort_manifest.csv`, `test_predictions.csv`, numerical feature matrices and the [source notes](SOURCE_NOTES.md). The raw issue-title corpus and local database are excluded from the distributable project.
