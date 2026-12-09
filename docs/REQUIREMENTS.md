# Requirements and acceptance checks

These IDs connect needs to implementation and verification. Checks describe expected behaviour; `docs/VALIDATION.md` records observed results.

| ID | Requirement | Acceptance check |
| --- | --- | --- |
| R01 | Authenticate local demo users | Valid credentials return a session; invalid credentials do not; logout invalidates the session |
| R02 | Respect requester ownership | A requester can retrieve/comment on their own ticket; another requester's ticket is inaccessible |
| R03 | Respect staff scope | An agent can read/comment on their own or team tickets, but manage only team tickets; a supervisor can manage all tickets, including unassigned New tickets |
| R04 | Validate submissions | A title shorter than five characters or description shorter than twenty is rejected without saving a ticket |
| R05 | Prevent accidental repeated submissions | Repeating the same user's request ID and content returns the original ticket; changing content under that ID produces a conflict |
| R06 | Preserve the manual workflow | A valid submission succeeds when classification is unavailable; its status remains New pending human triage |
| R07 | Control ticket transitions | Only documented transitions are accepted; resolving and reopening require a reason of at least five characters |
| R08 | Record decisions | Changes to status, assignment, category, or priority produce a history record with actor and time |
| R09 | Protect concurrent edits | An update using an old ticket version returns a conflict instead of silently replacing a newer change |
| R10 | Support discussion | An authorised user can add a comment; unauthorised users cannot read or modify it |
| R11 | Make recommendations reviewable | The original suggestion and later human choice remain distinguishable; uncertain input is labelled for review |
| R12 | Explain operational metrics | Counts and durations reconcile to known records, with synthetic records identified and denominators documented |
| R13 | Evaluate the model honestly | Baseline and trained-model results use the same held-out set; limitations and class-level mistakes are reported |
| R14 | Make the project reproducible | A clean setup can start the local application using documented instructions and included/downloadable permitted inputs |
| R15 | Browse all permitted work with accurate counts | A queue exceeding 500 records remains reachable through pages; totals include every matching permitted record, independently of the current page |
| R16 | Recover from uncertain submissions | When a ticket POST saves but its response is lost, the UI can retry the original payload and UUID without creating a second ticket; unsuccessful comments retain their draft |

## Role boundaries

| Action | Requester | Agent | Supervisor |
| --- | --- | --- | --- |
| Submit a ticket | Yes | Yes | Yes |
| Read/comment | Own tickets | Own or team tickets | All tickets |
| Triage or change assignment/status | No | Within authorised team scope | All tickets |
| Operational analysis | No | Team scope | Organisation scope |
| Model report | No | Yes | Yes |

The backend is authoritative. Hiding a button is a usability feature, not a permission check. New tickets begin without a confirmed team and are reviewed by a supervisor.

## State transitions

| Current state | Allowed next state |
| --- | --- |
| New | Triaged |
| Triaged | In Progress |
| In Progress | Waiting for Requester; Resolved |
| Waiting for Requester | In Progress; Resolved |
| Resolved | Closed; In Progress |
| Closed | In Progress |

A category and its configured team are required before leaving New. Reopening returns a ticket to In Progress and clears its current resolved/closed timestamps while preserving history. Only a supervisor can transfer a ticket to another team. Closed tickets must be reopened before accepting more comments.

## User stories

- **Requester:** Submit a problem once and follow its progress. R02, R04, R05.
- **Agent:** Work on my team's queue and preserve useful notes. R03, R07, R08, R10.
- **Supervisor:** Review and correct routing suggestions. R06, R08, R11.

## Verification approach

API tests cover workflow and failure cases. Metric tests use known records. Predictor tests check inference fallbacks and packaged-report semantics; separate audit artefacts and reproduction scripts provide data/evaluation evidence. Finish with `DEMO_SCRIPT.md`. [The acceptance record](ACCEPTANCE_TESTS.md) maps individual requirements to actual test functions and distinguishes automated checks from human/device acceptance.

| Requirements | Main implementation evidence |
| --- | --- |
| R01–R03 | `auth.py`, API dependencies, `service.scope_clause`, and `service.can_manage` |
| R04–R06 | Request schemas and `service.create_ticket` |
| R07–R10 | `service.TRANSITIONS`, `patch_ticket`, `add_comment`, and `audit` |
| R11 | `predictor.py`, prediction snapshots, and review fields in `tickets` |
| R12 | `service.analytics` and its metric definitions |
| R13–R14 | Training/evaluation artefacts, model card, README, and `docs/VALIDATION.md` |
| R15 | Paginated `service.list_tickets`, summary aggregates, API query validation, and queue page navigation |
| R16 | Submission recovery state and comment draft handling in `app.py`; real-HTTP UI regression scenarios |

The data audit and model card document categories and evaluation; no accuracy target is invented.

## Non-functional acceptance boundaries

| Area | Acceptance within this project | Explicit boundary |
| --- | --- | --- |
| Reliability | Save ticket/history changes atomically; preserve records across restarts; recover repeat submission safely | No disaster-recovery or availability service-level claim |
| Security | Validate input, check ownership/team scope in the backend and keep stored password/session verifiers out of API output | Known local demo credentials; no public deployment certification |
| Correctness | Counts and denominators reconcile; related read results agree within a response | Different requests can observe different moments during concurrent activity |
| Reproducibility | Document pinned local setup and packaged classifier-stage evaluation | Raw source acquisition can change; alternate operating systems require their own checks |
| Usability | Clear status, assignment, validation and recovery messages; paginated queues | Device/browser/accessibility results are recorded only when actually tested |
| Maintainability | Separate UI, API, business rules, persistence and model adapter; test material failure paths | No claim that test count alone proves quality |

The database diagram and field-level definitions are in [ARCHITECTURE.md](ARCHITECTURE.md) and [DATA_DICTIONARY.md](DATA_DICTIONARY.md). Requirement changes should update the API contract, acceptance evidence and affected implementation together.
