# Support Ticket Intelligence

Python · SQL · FastAPI · Streamlit · scikit-learn

[**Screenshots**](docs/SCREENSHOTS.md) · [Case study](docs/CASE_STUDY.md) · [Run locally](docs/QUICKSTART.md)

A support desk where requesters submit tickets, supervisors confirm categories and agents resolve issues. The queue tracks ownership, response times and overdue work using fictional tickets.

![Supervisor queue with ticket counts, filters and assignments](docs/images/app-work-queue.png)

## When should the desk suggest a category?

On 1,080 Mozilla issues from 2024, the classifier matched **67.78%** of recorded categories. Keyword rules matched **51.48%**.

The classifier suggested a category for **699 issues**. Of those suggestions, 584 were correct and 115 were wrong. The remaining 381 issues required manual classification. In the app, a supervisor reviews every suggestion before assignment.

[Model evaluation](docs/MODEL_CARD.md) · [Data sources](docs/SOURCE_NOTES.md) · [API](docs/API.md) · [Acceptance tests](docs/ACCEPTANCE_TESTS.md) · [Validation](docs/VALIDATION.md)
