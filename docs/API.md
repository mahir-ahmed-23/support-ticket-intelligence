# Support Desk API and operating rules

The API is the only write path used by the user interface. It validates input, authenticates the caller, enforces ticket access and workflow rules, and commits ticket/history changes together.

Run locally from the repository root:

```bash
python -m uvicorn supportdesk.api:app --host 127.0.0.1 --port 8000
```

Interactive API documentation is available at `http://127.0.0.1:8000/docs`. The local database defaults to `data/supportdesk.db`; set `SUPPORTDESK_DB` before starting the API to use another file.

## Accounts and sessions

This portfolio has fictional, preconfigured local-demo accounts. All use the demonstration password `LearnDesk!2026`.

| Username | Role | Access |
| --- | --- | --- |
| `maya.requester` | Requester | Own tickets |
| `jules.requester` | Requester | Own tickets; useful for testing isolation |
| `alex.agent` | Agent | First configured team plus own submitted tickets |
| `riley.agent` | Agent | Second configured team plus own submitted tickets |
| `casey.agent` | Agent | Third configured team plus own submitted tickets |
| `taylor.agent` | Agent | Fourth configured team plus own submitted tickets |
| `sam.supervisor` | Supervisor | All tickets |

`GET /auth/me` and `GET /meta` show actual configured teams. The seed taxonomy may contain a team without a named agent; the supervisor can still manage those tickets. Assigning a ticket to a team does not require a named individual assignee.

Passwords are matched exactly, including whitespace. Usernames are trimmed. Passwords use a random per-account salt and PBKDF2-SHA256 with 240,000 iterations. A successful login returns a random opaque bearer token. The database stores only its SHA-256 digest, with an eight-hour expiry. Logout revokes it. Responses never include password hashes or token digests.

These are local demonstration accounts, not a public identity-management deployment. The server is launched on localhost; enterprise authentication, password-reset processes, HTTPS termination, and internet-facing abuse protections are outside this release.

## Endpoints

All endpoints except login and health require `Authorization: Bearer <token>`.

| Method and path | Purpose | Response |
| --- | --- | --- |
| `GET /health` | Check the running API | `status`, `version`, `mode` |
| `POST /auth/login` | Authenticate `username` and `password` | `token`, `user`, `expires_at` |
| `POST /auth/logout` | Revoke the current token | `status` |
| `GET /auth/me` | Read the current user | `user` |
| `GET /meta` | Read taxonomy, teams, selectable users, states, priorities | Metadata object |
| `GET /tickets` | List permitted tickets; optional `search`, `status`, `priority`, `category`, `limit`, `offset` | `tickets`, `total`, `limit`, `offset`, `has_more`, `summary` |
| `POST /tickets` | Submit `title`, `description`, `priority`, UUID `request_id` | `ticket` |
| `GET /tickets/{id}` | Retrieve one permitted ticket and its history | `ticket` |
| `PATCH /tickets/{id}` | Update allowed fields using `expected_version` | `ticket` |
| `POST /tickets/{id}/comments` | Add a public `message` | `ticket` |
| `GET /analytics` | View permitted operational analysis | Scoped metrics and definitions |
| `GET /model/report` | Read available model-evaluation evidence | Model-report object |

The ticket list returns a page: `limit` defaults to 25 and accepts 1–100; `offset` defaults to zero and must be nonnegative. Ordering is newest `updated_at`, then highest ID. `total` reports every permitted matching ticket, and `has_more` indicates whether another page exists. `summary` contains `open`, `awaiting_triage`, `high_priority_open`, and `resolved_or_closed`, calculated over every record matching the same filters and access scope, independent of the requested page. Rows and summary are read from one database snapshot per request. Tickets changing between separate page requests can move position; this is not a frozen multi-page export.

The UI uses an unfiltered summary for its queue cards and a filtered, paginated result for its list. SQL parameters and escaped LIKE wildcards keep search phrases as literal user input. Page navigation never removes backend access checks.

## Permissions

- Requesters can create tickets, read their own tickets, and comment on them while they are not Closed. They cannot change assignment, priority, category, or status.
- Agents can create tickets and read/comment on their own tickets or their team's tickets. They can manage only tickets assigned to their team. An agent's own New, unassigned ticket remains visible but requires supervisor triage.
- Supervisors can read and manage all tickets and can transfer tickets between teams.
- A caller receives 404 for another user's or team's inaccessible ticket, without exposing its existence.
- Operational analytics is supervisor-global or agent-team scoped. It does not include an agent's personal tickets assigned elsewhere. Requesters cannot access analytics or model reports.
- The API returns `can_manage` and `allowed_transitions` for each visible ticket. The UI uses these to show appropriate controls; backend enforcement remains authoritative.

## Ticket data contract

List and detail records include:

```text
id, title, description, priority, status, category, team,
assignee_id, assignee_name, requester_id, requester_name,
created_at, updated_at, first_response_at, resolved_at, closed_at,
version, reopen_count, prediction, prediction_reviewed_at,
prediction_reviewed_by, prediction_accepted,
synthetic, source, can_manage, allowed_transitions
```

The ticket row, comments and history in one detail response share a database read snapshot. Detail records additionally include:

```text
comments: [{id, author_id, author_name, author_role, message, created_at}]
events: [{id, event_type, actor_id, actor_name, created_at,
          changes: {field: {old, new}}, reason}]
```

User text is stored and returned as plain text. A consuming UI must render it as text or escape it before using HTML; never interpolate it into an unsafe HTML block.

## Workflow and assignment

| Current state | Permitted next states |
| --- | --- |
| New | Triaged |
| Triaged | In Progress |
| In Progress | Waiting for Requester, Resolved |
| Waiting for Requester | In Progress, Resolved |
| Resolved | Closed, In Progress |
| Closed | In Progress |

Moving beyond New requires a configured category and team. Resolving requires a resolution reason of at least five characters. Reopening from Resolved or Closed to In Progress requires a reason of at least five characters, increments `reopen_count`, and clears the current resolution/closure timestamps. Comments on Closed tickets are rejected until reopening.

Category-to-team mapping is a configured rule, not a learned team prediction. Selecting a category supplies its configured team. A supplied contradictory team is rejected. An individual assignee must be an agent in the selected team. On supervisor transfer, an incompatible existing assignee is cleared unless a valid replacement is provided. Agents cannot transfer to another team.

Blank or whitespace-only category and team strings return 422. An omitted field means leave it unchanged; an explicit null is a separate request to clear it, subject to the existing assignment and workflow rules.

The taxonomy file is `artifacts/taxonomy.json`, shaped as a list of `{name, team}` records. Initialization adds missing teams/categories but does not silently change existing mappings. For a changed demo taxonomy, create a fresh database using a different `SUPPORTDESK_DB` file. This release has no taxonomy-editing UI.

## Atomic updates and retries

Every PATCH requires the version last read by the client:

```json
{
  "expected_version": 1,
  "category": "Layout",
  "status": "Triaged",
  "reason": "Reviewed the issue and confirmed the category."
}
```

A concurrent change makes the version stale and returns 409. A refresh is required. Ticket updates and audit events are committed within the same SQLite transaction. Adding a comment also increments the ticket version, so an older edit cannot overwrite an unnoticed update.

A new ticket's client-generated UUID `request_id` provides retry safety. Repeating the same request ID and content for the same user returns the existing ticket. Reusing it for different content returns 409. Concurrent identical submissions create only one ticket and one creation event.

If the interface loses the response, it retains the original submitted payload and UUID in the current Streamlit session. Retrying that original request recovers the saved ticket or creates it once if the earlier attempt never arrived. Starting a different request is an explicit user action; the original may still exist. This recovery state is not durable across a browser-session loss. After a reload that loses the session, inspect the queue before resubmitting. Comment posting does not have a request UUID: after an ambiguous comment failure, inspect the conversation before posting again.

## Prediction behaviour

A prediction has `status`, `category`, `confidence`, `model_version`, and `reason`. Status is `suggested`, `review`, or `unavailable`. Creating a ticket never automatically assigns a team or advances its state. Human review confirms a category and the team rule is then applied.

If the classifier is missing, throws an error, or returns an unusable result, ticket creation continues with an unavailable prediction and a manual-review message. Internal exception details are not returned to the user.

Clearing a New ticket’s category also clears its current review fields; prior decisions remain in the history. Ticket IDs, assignee IDs and update versions are bounded to positive SQLite integers (at most 2^63 − 1).

The original prediction is retained. A category confirmation records the reviewer, time, and whether the selected category matches the prediction. The operational correction-rate metric reflects the latest reviewed choice, not independent model-test accuracy or a guarantee that an agent's label is correct.

## Operational metrics

`GET /analytics` returns `scope`, `generated_at`, `totals`, `by_status`, `by_team`, `by_category`, `daily`, and `definitions`. The component queries share one read snapshot, so a concurrent update cannot make the totals and chart breakdowns disagree within that response.

| Metric | Definition |
| --- | --- |
| Tickets | All tickets visible within the reporting scope |
| Open | Current state is neither Resolved nor Closed |
| Unassigned | No team assigned |
| Synthetic | Ticket explicitly marked as seeded synthetic demonstration data |
| Overdue | Open and older than High:24, Normal:48, Low:72 elapsed hours from original creation |
| First response | First public comment by an authorised staff member other than the requester; status updates do not count |
| Average first response | Mean creation-to-first-response duration for tickets with a response; `first_response_sample` gives the denominator |
| Average resolution | Mean original-creation-to-latest-resolution duration for currently Resolved/Closed tickets; `resolution_sample` gives the denominator |
| Reopened tickets | Tickets with `reopen_count > 0` |
| Correction rate | Latest reviewed category differs from original model suggestion, divided by tickets with reviewed suggestions; null when no denominator |
| Daily resolved | Last-resolution dates of currently Resolved/Closed tickets, not every historical resolution event |

Times are elapsed UTC hours, including waiting time and time before reopening. Targets are fictional demonstration policies, not industry SLAs. Reopening does not restart the overdue clock. A last-update timestamp is never substituted for resolution. Seed and user-entered demo records can both contribute; their synthetic count is explicit. No actual organisational saving is claimed.

## Errors

- 401: missing, incorrect, expired, or revoked authentication.
- 403: authenticated user is not permitted to perform the operation.
- 404: ticket does not exist or is outside the user's permitted scope.
- 409: stale update version or conflicting reuse of a submission ID.
- 422: invalid fields, workflow transition, assignment, no-op update, or missing required reason.

## Verification

`python -m pytest tests/test_api.py -q` exercises authentication, session revocation, ownership/team isolation, an entire ticket lifecycle, stored history, persistence across application restarts, stale and simultaneous updates, idempotent submissions, prediction failure, input errors, literal SQL search, seeded-data labelling, review-rate semantics, and reconciliation against hand-defined metric fixtures.
