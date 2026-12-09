# Support Desk — portfolio case study

Support Desk connects a working ticket process with operational analysis and an evaluated text classifier. The central design decision is to keep the saved request, the model's suggestion and the human's confirmed assignment separate. A prediction can fail or be wrong without losing the ticket or silently routing it.

This is an independent, AI-assisted portfolio project for a fictional software support team. It is not a client deployment, a Mozilla product, or evidence of measured business savings.

## Problem and proposed process

The scenario assumes a team receives software issue descriptions and manually decides who should investigate. Without a consistent record, responsibility and status can be unclear. This is the project premise; interviews with a real support organisation were not conducted.

| Step | Proposed behaviour | Why it matters |
| --- | --- | --- |
| Receive | Validate and save the request; return a ticket number | The requester can track the issue |
| Review | Suggest a supported category and let a person confirm or correct it | The model supports a decision without controlling it |
| Assign | Apply a configured category-to-team rule and select a matching agent | Responsibility is explicit |
| Work | Track discussion and permitted status changes | Requesters and staff share the current state |
| Resolve or reopen | Require a reason and preserve history | A status change has context and remains explainable |
| Analyse | Calculate scoped counts, durations and review activity | A manager can inspect workload with clear definitions |

The implemented scope is one fictional organisation, three roles, four teams and five category labels. New unassigned tickets require supervisor triage. An agent can manage tickets belonging to their team; a requester cannot change assignment or status.

## Decisions worth discussing in an interview

| Decision | Reason | Trade-off |
| --- | --- | --- |
| Streamlit plus a separate FastAPI service | Makes interface contracts, permissions and failure behaviour visible | Two processes must start together |
| SQLite | A portable local database is sufficient for the demonstration | It is not a claim of enterprise workload capacity |
| Transactions and version checks | A ticket change and its history commit together; stale edits fail visibly | Users must reload and reconcile a conflict |
| Client request IDs | Retrying an uncertain ticket submission returns the original saved request | Recovery state in the browser session is not durable forever |
| Title-only TF-IDF and logistic regression | Provides a small local baseline-comparable model without a paid API | A short title can omit useful context and the scope is narrow |
| Human confirmation | Keeps a model error from automatically confirming a team assignment | The system does not eliminate triage work |
| Explicit metric definitions | Makes results reproducible and comparable within their stated scope | Different business definitions would require deliberate changes |

## Observed workflow demonstration

These figures were independently queried from a newly initialised temporary database during the release review. All 18 records are deliberately synthetic. They test the calculations; they are not observations from a real support operation.

| Measure | Fresh-seed result | Interpretation |
| --- | ---: | --- |
| Tickets | 18 | Every current status contains three examples |
| Open backlog | 12 | New, Triaged, In Progress and Waiting for Requester count as open |
| Unassigned open tickets | 3 | These require a supervisor's triage decision |
| Runtime open tickets | 3 | Largest open backlog among assigned teams in this example |
| Connectivity, Media, Rendering open tickets | 2 each | Counts alone do not describe complexity or staff capacity |
| First human response | 3.2-hour mean; 15 responses | Three tickets without a response are excluded from the mean |
| Latest resolution | 20.5-hour mean; six resolved/closed tickets | Currently open tickets are excluded |
| Reviewed model suggestions | 0 | Seed records do not invent a model prediction or review result |

Reproduce workload with:

```sql
SELECT COALESCE(team, 'Unassigned') AS team,
       COUNT(*) AS open_tickets
FROM tickets
WHERE status NOT IN ('Resolved', 'Closed')
GROUP BY team
ORDER BY open_tickets DESC;
```

The read-only helper in `scripts/explore_database.py` also reproduces the response and resolution calculations. Once someone uses the app, its counts will differ from this fresh-seed snapshot.

**Example management recommendation:** prioritise reviewing the three unassigned requests, then inspect age and complexity within Runtime before making a staffing recommendation. The data does not establish why Runtime has more open work or that an additional agent would improve outcomes. The synthetic timestamps intentionally exercise overdue handling; they cannot establish a service-level performance trend.

## Model evidence

The classifier was evaluated separately on a bounded historical public issue cohort. It uses original submitted titles, reconstructed where histories were available, and retrospective component labels. Training, validation and test periods are separate; duplicate controls and remaining limitations are described in the [data audit](DATA_AUDIT.md).

On the documented 1,080-example final test set, the model has 67.78% overall accuracy and macro-F1 of 0.6827, versus 51.48% accuracy for the keyword baseline. The validation-selected review policy produces suggestions for 64.72% of test examples; 83.55% of that subset is correct. These are different denominators. All suggestions still require human confirmation.

The [model card](MODEL_CARD.md) and machine-readable report are authoritative for the full evaluation, including per-class weaknesses. The source cohort is neither a random sample of all incoming support tickets nor proof of effectiveness in this fictional organisation. No time saved, cost reduction or production impact has been measured.

## How impact would be measured in a real pilot

The following is a proposed evaluation, not a completed experiment:

1. Agree on the meaning of correct initial assignment and the time window for measuring it.
2. Collect a permission-approved baseline of manual triage time, misrouting, unresolved age and workload mix.
3. Run a limited human-reviewed suggestion pilot with comparable ticket groups and stable definitions.
4. Compare triage effort and assignment quality while monitoring outcomes by category, uncertain cases and reviewer corrections.
5. Report sample sizes, changes in ticket mix and uncertainty. Stop or revise the pilot if errors outweigh the benefit.

This separates technical classifier performance from the business question of whether suggestions help staff.

## Evidence by role

| Role | Demonstrated work | Main evidence |
| --- | --- | --- |
| Business Analyst | Define users, scope, process rules, success measures and acceptance criteria | [Charter](CHARTER.md), [requirements](REQUIREMENTS.md), this case study |
| Systems Analyst | Specify the API, relationships, permissions, state transitions and recovery behaviour | [Architecture](ARCHITECTURE.md), [data dictionary](DATA_DICTIONARY.md), [API contract](API.md) |
| Data Analyst | Write SQL, define denominators, reconcile outputs and interpret results cautiously | SQL helper, [Lesson 2](SECOND_LESSON.md), operational Insights, [validation](VALIDATION.md) |
| Data Scientist | Audit source quality, avoid submission-time leakage, compare baselines, evaluate errors and document limits | [Data audit](DATA_AUDIT.md), [model card](MODEL_CARD.md), reproduction script |

## Validation and contribution

The [acceptance record](ACCEPTANCE_TESTS.md) maps requirements to executable tests and distinguishes automated evidence from device-specific and human checks. [Validation](VALIDATION.md) records the final executed release results. Passing tests is evidence for specified scenarios, not a guarantee of perfect software.

Development is AI-assisted. A defensible portfolio presentation explains which parts were generated, reviewed, studied and personally modified. Claims about understanding or independent implementation should reflect the presenter's actual work. The [five-minute demonstration](DEMO_SCRIPT.md) provides a concise walkthrough to practise once familiar with the system.
