# System architecture

[`run.py`](../run.py) starts Streamlit and FastAPI as separate local processes. All UI writes go through the [API](API.md).

```mermaid
flowchart TD
    UI[Streamlit screens] --> API[FastAPI endpoints]
    API --> AUTH[Session and role checks]
    AUTH --> RULES[Ticket business rules]
    RULES --> DB[(SQLite)]
    RULES --> ML[Category classifier]
    ML --> FILE[Trusted model artefact]
```

[Authentication](../supportdesk/auth.py) uses salted PBKDF2-SHA256 password hashes with 240,000 iterations. SQLite stores only the digest of each bearer token.

[Service rules](../supportdesk/service.py) check access and workflow transitions. Each update commits the ticket and its history together. A unique constraint on `(requester_id, request_id)` prevents duplicate tickets. Versions protect simultaneous edits. The [classifier](../supportdesk/predictor.py) can fail without interrupting submission.

## Assignment

The requester is required. The assignee and category reviewer are optional. Each category maps to one team.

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

## History

A ticket can have several comments and events. Count tickets before joining either table to avoid inflated totals. The API reads related records from one snapshot per response.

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

[SQLite schema](../supportdesk/db.py) · [Data dictionary](DATA_DICTIONARY.md) · [Read-only SQL reports](../scripts/explore_database.py)
