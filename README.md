# Support Ticket Intelligence

Python · FastAPI · SQLite · Streamlit · scikit-learn

[**App tour**](docs/SCREENSHOTS.md) · [Case study](docs/CASE_STUDY.md) · [Run locally](docs/QUICKSTART.md)

A local support desk for submitting, assigning and resolving tickets. Supervisors can track unanswered requests and review suggested categories.

**Triage the unassigned tickets first.** Three of the 12 open tickets in the sample queue have no team. None has received a staff reply, so the 3.2-hour average response time excludes all three.

[![Supervisor queue with 12 open tickets, three awaiting triage and three marked high priority](docs/images/app-work-queue.png)](docs/SCREENSHOTS.md)

## When should a supervisor see a suggestion?

On 1,080 Mozilla issues from 2024, the classifier matched **67.8%** of recorded categories, compared with **51.5%** for keyword rules. Applying the [review threshold](docs/MODEL_CARD.md) left 699 suggestions. Of those, 584 matched the recorded category and **115 differed**.

Supervisors confirm each suggestion before assignment. Tickets with too little information or a low score go straight to manual review.

[Workflow and permissions](docs/REQUIREMENTS.md) · [SQL reports](scripts/explore_database.py) · [API](docs/API.md) · [Tests](docs/VALIDATION.md)

The queue uses fictional tickets. [Data sources and attribution](docs/SOURCE_NOTES.md)
