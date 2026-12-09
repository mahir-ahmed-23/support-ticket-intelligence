# System architecture

## How a request moves through the application

```mermaid
flowchart TD
    UI[Streamlit screens] --> API[FastAPI endpoints]
    API --> AUTH[Session and role checks]
    AUTH --> RULES[Ticket business rules]
    RULES --> DB[(SQLite)]
    RULES --> ML[Category classifier]
    ML --> FILE[Trusted model artefact]
```

`app.py` uses HTTP requests to the API. `supportdesk/api.py` defines the interface, `service.py` applies ticket rules, `db.py` defines storage, `auth.py` handles password/session primitives, and `predictor.py` exposes category recommendations. The classifier can be unavailable without making ticket submission unavailable.

Run locally with `python run.py`. The interface and API are separate processes. SQLite defaults to `data/supportdesk.db`; `SUPPORTDESK_DB` can override it. This is a modest local application, not an enterprise-scale deployment.

## Database relationships

| Table | Purpose and key relationships |
| --- | --- |
| `teams` | Team names used by users, categories, and tickets |
| `categories` | Supported labels and their configured team mapping |
| `users` | Local identities, role, optional team, and password hash |
| `sessions` | Hashed session token, user reference, creation, and expiry |
| `tickets` | Current ticket state, requester/assignee references, timestamps, version, source, and prediction snapshot |
| `comments` | Ticket discussion, with author and timestamp |
| `events` | Ticket history, with actor, changed values, reason, and timestamp |

Each user can create many tickets; each ticket can have many comments/events. Current state supports queries, while history explains changes. Prediction snapshots preserve the original recommendation.

The first relationship diagram focuses on assignment. The three user-to-ticket relationships are different foreign keys: requester, assignee and reviewer. Only the requester is required.

```mermaid
erDiagram
    TEAMS ||--o{ CATEGORIES : maps
    TEAMS o|--o{ USERS : affiliation
    TEAMS o|--o{ TICKETS : responsible
    CATEGORIES o|--o{ TICKETS : confirmed
    USERS ||--o{ TICKETS : requests
    USERS o|--o{ TICKETS : assigned
    USERS o|--o{ TICKETS : reviews
    TEAMS {
        text name PK
    }
    CATEGORIES {
        text name PK
        text team FK
    }
    USERS {
        integer id PK
        text role
        text team FK
    }
    TICKETS {
        integer id PK
        integer requester_id FK
        integer assignee_id FK
        integer prediction_reviewed_by FK
        text category FK
        text team FK
        integer version
    }
```

The history diagram shows why counting rows after a JOIN can overstate the number of tickets. Each ticket has zero or more comments and events. Each stored child row has exactly one ticket and one author/actor.

```mermaid
erDiagram
    TICKETS ||--o{ COMMENTS : conversation
    TICKETS ||--o{ EVENTS : history
    USERS ||--o{ COMMENTS : writes
    USERS ||--o{ EVENTS : performs
    TICKETS {
        integer id PK
    }
    USERS {
        integer id PK
    }
    COMMENTS {
        integer id PK
        integer ticket_id FK
        integer author_id FK
        text message
    }
    EVENTS {
        integer id PK
        integer ticket_id FK
        integer actor_id FK
        text changes_json
    }
```

Sessions have a required `user_id`: one user can have many sessions. The [data dictionary](DATA_DICTIONARY.md) records every table and field, nullable relationships, JSON formats and metric grain. The SQLite schema is the executable source of truth.

## Important design choices

- **Authentication:** Passwords use salted PBKDF2-SHA256 hashes. Opaque bearer sessions expire after eight hours; only their hashes are stored. These are documented local demonstration accounts.
- **Permissions:** Requesters read/comment on their own records. Agents read/comment on their own or team records, but manage only team records. Supervisors manage all tickets. Only supervisors can transfer between teams. Checks belong in the backend.
- **Atomic changes:** SQLite transactions group the ticket change and its history entry. Foreign keys protect relationships. Parameterised SQL keeps submitted text separate from query instructions.
- **Repeated requests:** A request ID is unique within a requester. A stored content hash distinguishes a retry from conflicting reuse of that ID.
- **Concurrent edits:** The caller sends `expected_version`; a stale version causes a visible conflict. The interface reloads before another update.
- **Read consistency:** Queue summaries and their page share one database snapshot per API response. Analytics totals and breakdowns also share a snapshot. Separate page requests can observe later changes, so offset pagination is not a frozen export.
- **Human review:** A predicted category is separate from the confirmed category/team. A mapping selects the proposed team; it is a configured rule, not learned organisational routing.
- **Provenance:** Seeded operational records carry `synthetic=1` and `source='synthetic_demo'`. Model evidence belongs in the data audit/model report, not in invented ticket histories.

## Failure behaviour

Validation, permission, and stale-version errors return clear API responses. Prediction failure leaves manual ticket handling available. Load only trusted model artefacts. See the API documentation, model card, and `docs/VALIDATION.md` for details and observed checks.

| Failure | Behaviour | Remaining limit |
| --- | --- | --- |
| Ticket saves but the response is lost | UI retains the original payload/UUID and offers a retry that recovers the same request | Browser-session loss can remove this recovery state; inspect the queue before resubmitting |
| Staff edits an old ticket version | Backend returns 409 and does not apply the stale change | The user must reconcile the newer record |
| Model is missing or unusable | Ticket is saved with unavailable prediction and manual triage | No category recommendation is available until the model is restored |
| Comment response is uncertain | Draft remains and UI tells the user to reload the conversation before posting again | Comments do not have ticket-submission idempotency keys |
| Process restarts | SQLite retains saved tickets and history | Local filesystem loss is not handled by a backup service |

The service binds to localhost by default. Authentication and permissions demonstrate application controls; known demo credentials, local HTTP and trusted files do not constitute a secure public deployment. There is no claim of production load testing, enterprise identity management or tamper-proof audit history.

## Metric definitions

`service.analytics` returns organisation-wide results for supervisors and team-only results for agents. An agent's personal tickets assigned elsewhere are excluded from team metrics.

| Metric | Definition |
| --- | --- |
| Open backlog | Tickets whose current status is neither Resolved nor Closed |
| First response | Original creation to the first public comment from an authorised staff member other than the requester; status changes do not count |
| Resolution | Original creation to latest resolution for currently Resolved/Closed tickets; open tickets are excluded from the average |
| Overdue | Open tickets older than the fictional target: High 24h, Normal 48h, Low 72h |
| Reopened tickets | Tickets with at least one reopening, not the number of reopening events |
| Correction rate | Tickets whose latest reviewed category differs from the suggestion, divided by tickets with reviewed suggestions |

Durations use elapsed UTC hours and include waiting time. Reopening does not reset the original-creation clock. Daily resolved counts use the latest resolution date of currently resolved/closed tickets, not every past resolution event. Correction rate is a workflow measure, not test-set model accuracy. Sample counts and synthetic-record counts accompany the results.
