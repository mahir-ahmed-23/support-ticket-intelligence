# Project charter

## Business problem

A fictional software support team receives issue reports that staff must interpret, route, and track. An unclear description or incorrect assignment can delay work. Managers need a consistent queue and decision history.

This is a fictional portfolio scenario, not a real client engagement.

No stakeholder interviews, time-and-motion study, or real process baseline was collected. The problem statement and priorities below are design assumptions. [The case study](CASE_STUDY.md) separates observed technical evidence from a proposed future business pilot.

## Objective and users

Provide one dependable path from a submitted issue to its resolution, preserve the decision history, and evaluate whether a text model can make useful category suggestions.

| User | Need |
| --- | --- |
| Requester | Submit a problem, follow their own tickets, and provide more information |
| Support agent | Work on tickets assigned to their team and record progress |
| Supervisor | Review new tickets, confirm routing, manage the queue, and investigate workload |

The model suggests a category; a configured rule maps it to a team; a person confirms the assignment.

## Scope

The implemented scope covers one organisation, local demo accounts, ticket submission, paginated team queues, assignments, comments, status changes, resolution/reopening, history, operational analysis, and a documented model evaluation. Five category labels map to four fictional teams. A new unassigned request is triaged by a supervisor. Category-to-team rules are configuration, not a rule-administration screen.

Email integration, attachments, external notifications, enterprise sign-on, autonomous resolutions, automatic model retraining, and multi-organisation support are deferred. This is a local portfolio application, not a production service desk.

## Success measures

- A submitted ticket can be retrieved after an application restart.
- Permissions are checked by the backend for every protected action.
- Allowed state changes and corrections produce an audit record.
- Repeated submission requests do not silently create duplicate tickets.
- A failed or uncertain prediction leaves a usable manual-review workflow.
- Operational metrics reconcile with known records.
- Model results are measured on held-out data and compared with a baseline.
- Another person can follow the setup and explain the main workflow.

Acceptance goals are verified in `docs/VALIDATION.md`. No real organisational savings are claimed.

## Priorities and boundaries

| Priority | Requirement | Reason |
| --- | --- | --- |
| Must have | Saved requests, role scope, valid state transitions, history and retry recovery | A usable process comes before a recommendation feature |
| Must have | Defined and reproducible metrics | A dashboard should not hide missing values or count only its visible page |
| Must have | Honest evaluation and manual fallback | A classifier result must be interpretable and must not prevent work |
| Should have | Clear local setup, examples, design documentation and portfolio evidence | Another person should be able to review and reproduce the project |
| Deferred | Email, attachments, enterprise sign-on and public production hosting | These require additional integration and operational work beyond this portfolio scope |

Potential future business measures include time spent triaging, correct initial assignment and age of unanswered requests. They would need real baseline/pilot data and agreed definitions before a business benefit could be claimed. Current acceptance focuses on demonstrable correctness, recovery and reproducibility.

## Data and cost

Public labelled software-issue text supports model evaluation. Seeded tickets and their operational histories are synthetic demonstration records. They serve different purposes and must remain identifiable.

Free local tools require no paid model API, cloud database, or subscription.

## Portfolio evidence

| Role | Evidence to review |
| --- | --- |
| Business Analyst | This charter, requirements, workflow decisions, and acceptance checks |
| Systems Analyst | API, database relationships, permissions, audit history, and error handling |
| Data Analyst | SQL, metric definitions, reconciliation, and interpretation |
| Data Scientist | Data audit, baseline comparison, held-out evaluation, and model limitations |

Development is AI-assisted. The [learning guide](LEARNING_GUIDE.md) explains the decisions, code paths, tests and limitations for review and demonstration.

Related evidence: [requirements and priorities](REQUIREMENTS.md), [acceptance tests](ACCEPTANCE_TESTS.md), [case study](CASE_STUDY.md), and [data dictionary](DATA_DICTIONARY.md).
