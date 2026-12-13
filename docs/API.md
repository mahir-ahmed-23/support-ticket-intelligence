# API reference

Start [Support Desk](QUICKSTART.md) and open the [interactive schema](http://127.0.0.1:8000/docs). Send `Authorization: Bearer <token>` on every endpoint except login and health. Sessions expire after eight hours or on logout.

| Method and path | Purpose | Response |
| --- | --- | --- |
| `GET /health` | Check the running API | `status`, `version`, `mode` |
| `POST /auth/login` | Authenticate `username` and `password` | `token`, `user`, `expires_at` |
| `POST /auth/logout` | Revoke the current token | `status` |
| `GET /auth/me` | Read the current user | `user` |
| `GET /meta` | Read taxonomy, teams, selectable users, states, priorities | Metadata object |
| `GET /tickets` | Filter permitted tickets by `search`, `status`, `priority`, `category`, `limit`, `offset` | `tickets`, `total`, `limit`, `offset`, `has_more`, `summary` |
| `POST /tickets` | Submit `title`, `description`, `priority`, UUID `request_id` | `ticket` |
| `GET /tickets/{id}` | Retrieve one permitted ticket and its history | `ticket` |
| `PATCH /tickets/{id}` | Update allowed fields using `expected_version` | `ticket` |
| `POST /tickets/{id}/comments` | Add a public `message` | `ticket` |
| `GET /analytics` | View permitted operational analysis | Scoped metrics and definitions |
| `GET /model/report` | Read available model-evaluation evidence | Model-report object |

## Queue and access

`limit` defaults to 25 and accepts 1–100. `offset` starts at zero. Rows sort by descending `updated_at` and then descending ID. Search matches literal text in titles and descriptions, including wildcard characters. Ticket numbers accept `SD-0018`, `sd-18`, `0018` or `18`.

`total` and `summary` include every visible match. Each response uses a single database snapshot. Later page requests may reflect intervening edits. The UI requests unfiltered totals separately for the queue cards.

Each ticket includes `can_manage` and `allowed_transitions`. The API enforces [permissions and workflow rules](REQUIREMENTS.md) on every write. Detail responses also include comments and audit events. Render user content as plain text.

## Updates and recovery

Example `PATCH /tickets/{id}`

```json
{
  "expected_version": 1,
  "category": "Layout",
  "status": "Triaged"
}
```

Read the current version before updating. Comments also advance the version. An omitted field stays unchanged. An explicit `null` requests removal where permitted. A category determines its [team](../artifacts/taxonomy.json). A conflicting team or a blank category fails validation.

For an uncertain ticket submission, retry the same payload with the same UUID. This recovers the saved ticket if the first request succeeded. The UI retains the payload only for the current session. Check the queue after a lost session. Comments have no retry key, so check the discussion before reposting.

Every new ticket awaits manual triage. Only `suggested` predictions expose a category and count toward review metrics once checked. For `review` and `unavailable`, the supervisor chooses a category manually. The original prediction remains unchanged.

## Operational metrics

Elapsed time includes waiting and runs from original creation. Overdue thresholds are fictional. Reopening keeps the original clock.

| Metric | Definition |
| --- | --- |
| Open | All tickets except Resolved and Closed |
| Unassigned | No team assigned |
| Synthetic | Seeded fictional tickets |
| Overdue | Open longer than 24 hours at High priority, 48 at Normal or 72 at Low |
| Mean first response | Time to the first public comment by staff other than the requester, averaged over `first_response_sample` tickets with a reply |
| Mean resolution | Time to the latest resolution, averaged over `resolution_sample` currently resolved or closed tickets |
| Reopened | Tickets with `reopen_count > 0` |
| Correction rate | Share of reviewed suggestions where the latest category differs from the original prediction. Null without reviews. |
| Daily resolved | Currently resolved or closed tickets grouped by latest resolution date |

## Errors

| HTTP | Cause |
| --- | --- |
| 401 | Missing, invalid, expired or revoked credentials |
| 403 | Operation outside the caller’s role |
| 404 | Ticket missing or inaccessible |
| 409 | Stale version or request ID reused with different content |
| 422 | Invalid input, assignment, transition or reason, or an update with no changes |

[Architecture](ARCHITECTURE.md) · [Data dictionary](DATA_DICTIONARY.md)
