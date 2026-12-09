# Support Desk — workflow, analytics and human-reviewed classification

[![Validate Support Desk](https://github.com/mahir-ahmed-23/support-ticket-intelligence/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/mahir-ahmed-23/support-ticket-intelligence/actions/workflows/ci.yml)

A local support-ticket application that connects a business process, a permission-controlled API, SQL reporting and an evaluated text classifier. A request is saved even when prediction fails; people confirm its category and assignment.

**Python 3.12 · FastAPI · Streamlit · SQLite · scikit-learn · Plotly**  
**No subscription, paid API, API key or cloud account is required.**

This is an independent, AI-assisted portfolio project for a fictional software support team. It is not a Mozilla product or a client deployment. Operational demonstration records are synthetic; classifier results come from a separately audited historical public issue cohort.

![Support Desk work queue with fictional tickets, role-aware navigation and queue filters](docs/images/app-work-queue.png)

[View the application screenshot gallery](docs/SCREENSHOTS.md) · [Read the completed browser review](docs/BROWSER_REVIEW.md)

## Review the project in five minutes

1. Read the [case study](docs/CASE_STUDY.md): problem, design decisions, observed results and a proposed real-world evaluation.
2. Inspect the [architecture and ERDs](docs/ARCHITECTURE.md), [API contract](docs/API.md) and [requirements mapped to tests](docs/ACCEPTANCE_TESTS.md).
3. Review the [model card](docs/MODEL_CARD.md) and [release validation](docs/VALIDATION.md).
4. Run the application and follow the [demonstration script](docs/DEMO_SCRIPT.md).

| Role | Evidence in this project |
| --- | --- |
| Business Analyst | Problem definition, scope, process rules, acceptance criteria and cautious recommendations |
| Systems Analyst | API contracts, database relationships, role boundaries, workflow and failure recovery |
| Data Analyst | SQL joins and aggregations, metric definitions, denominator checks and operational charts |
| Data Scientist | Data audit, chronological evaluation, leakage controls, baseline comparison and error analysis |

## What works

- **Complete workflow:** submit, triage, assign, comment, work, wait, resolve, close and reopen with recorded reasons.
- **Three roles:** requesters see their own tickets; agents work within their team; supervisors manage the full desk.
- **Dependable writes:** transactions keep ticket changes and history together; version checks reject stale edits; request IDs prevent duplicate ticket submissions during retries.
- **Useful queues:** search and filters, 25-row pages, and SQL totals across the full permitted result.
- **Operational analysis:** workload, response and resolution times, reopening and model-review activity, with definitions and sample sizes.
- **Local classification:** original-title TF-IDF and logistic regression suggest one of five supported software categories. Uncertain or unavailable predictions use manual triage.
- **Reviewable evidence:** reproducible evaluation, test coverage for failure cases, a data dictionary, case study, dependency constraints and release packaging checks.

Category-to-team routing is a configured rule. It is separate from the learned category prediction. No prediction automatically confirms an assignment.

## Measured classifier results

![Held-out model evaluation with baseline comparison and confusion matrix](docs/images/model_evaluation.png)

| Measure on the same 1,080-example final test set | Result |
| --- | ---: |
| Majority-class accuracy | 21.30% |
| Keyword-rule accuracy | 51.48% |
| Model overall accuracy | **67.78%** |
| Model macro-F1 | **0.6827** |
| Cases meeting the suggestion policy | 64.72% — 699 cases |
| Correctness among those 699 suggestions | 83.55% |

**83.55% is conditional correctness, not overall accuracy.** Every suggestion still needs human confirmation. The review policy was selected on validation data, before evaluating the final test set. The other 35.28% of test cases require manual triage without a policy-approved suggestion.

Training uses 2,192 issues from 2021–2022, validation uses 1,079 from 2023, and testing uses 1,080 from 2024. Original titles were reconstructed from history where necessary; duplicate and quality controls were applied. Labels are retrospective software components from a bounded cohort, not a representative sample of all IT support work. No operational time saving or cost reduction has been measured. See the [data audit](docs/DATA_AUDIT.md) and [model card](docs/MODEL_CARD.md).

## Run locally

Use **Python 3.12**. Installation, all 106 tests, model reproduction and release checks passed on Linux, Windows and macOS in [GitHub Actions](https://github.com/mahir-ahmed-23/support-ticket-intelligence/actions/runs/48252655779). Clone the repository, or extract its ZIP, and open the folder containing `run.py`:

```bash
git clone https://github.com/mahir-ahmed-23/support-ticket-intelligence.git
cd support-ticket-intelligence
```

### macOS / Linux

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

Open **http://127.0.0.1:8501**. The launcher starts the API and UI and normally opens a browser. Keep the terminal running; **Ctrl+C** stops both services. If a port is occupied, use `run.py --api-port 8001 --ui-port 8502` with the same environment's Python.

Package installation needs internet access. Normal use and the bundled classifier evaluation run locally. The database is created at `data/supportdesk.db` and survives restarts; `SUPPORTDESK_DB` selects another path. API documentation is at **http://127.0.0.1:8000/docs** while running.

### Fictional demo accounts

Every demo account uses **`LearnDesk!2026`**. These credentials are intentionally public for this local exercise.

| Username | Role | Scope |
| --- | --- | --- |
| `maya.requester` | Requester | Own requests |
| `jules.requester` | Requester | Separate requester, useful for access checks |
| `alex.agent` | Agent | Rendering team |
| `riley.agent` | Agent | Connectivity team |
| `casey.agent` | Agent | Runtime team |
| `taylor.agent` | Agent | Media team |
| `sam.supervisor` | Supervisor | Full queue and assignment decisions |

Try submitting an issue as Maya, then sign in as Sam to select its category and move it to Triaged. Assign a matching agent, progress to In Progress, and resolve with a note. Inspect the history and Insights. The [demo script](docs/DEMO_SCRIPT.md) adds reopening and permission checks.

## Design and repository map

The UI calls FastAPI over HTTP. The API authenticates the user, applies business rules, and saves related changes atomically in SQLite. The model is called through an adapter that can safely return a manual-review fallback. The UI does not write directly to the database.

| Area | Purpose |
| --- | --- |
| `app.py` | Streamlit screens and API client |
| `supportdesk/` | API, business rules, database, authentication and prediction adapter |
| `scripts/` | Data preparation, training, evaluation, SQL walkthrough, browser review and release packaging |
| `tests/` | API, UI, model, launcher and packaging regressions |
| `artifacts/` | Trusted bundled model, numeric benchmark features and evaluation/provenance records |
| `docs/` | Case study, requirements, architecture, data dictionary, model card and review evidence |
| `.github/workflows/ci.yml` | Python 3.12 validation on Ubuntu, Windows and macOS, plus desktop and narrow Chromium journeys |

## Verify and reproduce

Use the virtual environment's Python path, or activate it before the commands below.

```bash
python -m pip install -r requirements-dev.txt
python -m pip check
python -m pytest -q
python scripts/reproduce_evaluation.py --retrain
python scripts/build_release.py --check
```

The evaluator checks metrics, class results, confusion matrix, validation policy and stored prediction alignment. `--retrain` selects and refits the classifier from frozen numeric training/validation features. It does **not** reacquire the source or rebuild text features. The release audit separately reproduced preparation from the retained source snapshot; new public-source downloads can change. Raw issue text is excluded from the repository.

The suite passed **106 tests on each of Linux, Windows and macOS**. All three jobs also passed dependency compatibility, offline classifier reproduction and release checks. The [validation report](docs/VALIDATION.md) records the exact published commit, completed CI run, clean installation, dependency audit and remaining limits. The badge above links to the latest workflow status.

To build a clean, reproducible ZIP with a SHA-256 file manifest:

```bash
python scripts/build_release.py --output ../Support_Ticket_System_v1.0.zip
```

`--check` also verifies the checked-in `RELEASE_MANIFEST.json` against the source files. After reviewing intentional edits, run `python scripts/build_release.py --write-manifest`, then rerun `--check` and commit the updated manifest with those edits. Verification never silently refreshes it. A matching manifest establishes file integrity, not trust in an unknown source.

To run the optional real-browser journeys and capture actual screenshots, follow [the browser review](docs/BROWSER_REVIEW.md). The Chromium journeys passed in GitHub Actions at 1440 × 1000 and 390 × 844, including keyboard login, saved comments, cleared drafts and starting a new ticket. All 18 captures were inspected directly; selected genuine screenshots are in the [gallery](docs/SCREENSHOTS.md). This is bounded viewport evidence, not physical-phone testing or full accessibility certification. The model evaluation image above is a data figure.

## Scope and limits

This release is intended for a local portfolio demonstration. Known demo credentials, SQLite and local configuration are not a production deployment. See [security scope](SECURITY.md). Email ingestion, attachments, enterprise authentication, automatic retraining, multi-organisation support and public hosting are outside the agreed scope.

Model scores are not calibrated guarantees. Operational metrics use elapsed UTC hours and explicitly defined samples. Synthetic records demonstrate calculations; they do not establish real business impact. Current-source changes, unseen categories and different ticket populations can affect model performance.

## Documentation and next steps

- [Case study and business interpretation](docs/CASE_STUDY.md)
- [Charter](docs/CHARTER.md), [requirements](docs/REQUIREMENTS.md), [acceptance evidence](docs/ACCEPTANCE_TESTS.md)
- [Architecture and ERDs](docs/ARCHITECTURE.md), [data dictionary](docs/DATA_DICTIONARY.md), [API](docs/API.md)
- [Data audit](docs/DATA_AUDIT.md), [model card](docs/MODEL_CARD.md), [source terms](docs/SOURCE_NOTES.md)
- [Validation](docs/VALIDATION.md), [release review](docs/RELEASE_REVIEW.md), [release notes](docs/RELEASE_NOTES.md)
- [Application screenshots](docs/SCREENSHOTS.md), [browser review](docs/BROWSER_REVIEW.md) and [machine-readable browser evidence](docs/BROWSER_REVIEW_RESULT.json)
- [GitHub publishing instructions](docs/GITHUB_PUBLISHING.md)
- [Lesson 1](docs/FIRST_LESSON.md), [Lesson 2](docs/SECOND_LESSON.md), [learning guide](docs/LEARNING_GUIDE.md)

The original code and documentation use the [MIT licence](LICENSE); third-party source content and derived artefacts are described separately in [source notes](docs/SOURCE_NOTES.md). Development is AI-assisted. The presenter should describe their own review, learning and modifications accurately rather than imply unaided authorship or unmeasured client outcomes.
