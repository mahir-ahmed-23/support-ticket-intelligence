# Ticket workflow

## Access

| Action | Requester | Agent | Supervisor |
| --- | --- | --- | --- |
| Submit a ticket | Yes | Yes | Yes |
| Read/comment | Own tickets | Own or team tickets | All tickets |
| Triage or change assignment/status | No | Own team only | All tickets |
| Operational analysis | No | Team scope | All teams |
| Model report | No | Yes | Yes |

Only a supervisor can triage unassigned requests or transfer tickets between teams. An agent can read a personal request assigned elsewhere, but team analytics exclude it. Closed tickets accept no new comments.

## Status changes

| Current state | Permitted next states |
| --- | --- |
| New | Triaged |
| Triaged | In Progress |
| In Progress | Waiting for Requester, Resolved |
| Waiting for Requester | In Progress, Resolved |
| Resolved | Closed, In Progress |
| Closed | In Progress |

A triaged ticket needs a category and its mapped team. A named assignee is optional and must belong to that team. Transferring a ticket clears an incompatible assignee.

Resolving or reopening a ticket requires a reason of at least five characters. Reopening clears the current resolution and closure timestamps, increments the reopen count and preserves earlier events.

## Requirements

| ID | Expected behaviour |
| --- | --- |
| R01 | Validate credentials and invalidate sessions on logout. |
| R02 | Restrict requesters to their own tickets. |
| R03 | Enforce team permissions on the server. |
| R04 | Require at least five characters in the title and twenty in the description. Reject invalid assignments. |
| R05 | Save a submission once per requester and request ID. Reject changed content under the same ID. |
| R06 | Save a valid request as New even when classification fails. |
| R07 | Enforce the status changes and reasons above. |
| R08 | Record who changed a ticket, what changed and when. |
| R09 | Reject edits based on a stale version. |
| R10 | Allow comments only on accessible, non-closed tickets. Retain drafts when posting fails. |
| R11 | Keep the original suggestion separate from the reviewed category. |
| R12 | Reconcile metrics against known records and disclose sample sizes. |
| R13 | Compare the classifier and baselines on the same held-out sample. |
| R14 | Preserve local records across restarts and distinguish fictional seed data. |
| R15 | Page through all matching tickets and compute counts across the full filtered queue. |
| R16 | Recover an uncertain submission with its original content and request ID. |

[Acceptance tests](ACCEPTANCE_TESTS.md) · [API reference](API.md)
