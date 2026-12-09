# Learn the project by following one ticket

You know basic Python and SQL. The goal here is to connect that knowledge to a working feature and explain the decisions behind it. Start the application using the root README. The local launcher is `python run.py`.

## First lesson: where does a submitted ticket go?

1. Sign in as the demo requester and submit a title and description. Record the returned ticket number.
2. Open `app.py`. Find the call to `POST /tickets`. The screen sends a JSON object; it does not write to SQLite itself.
3. Open `supportdesk/api.py` and find the `/tickets` endpoint. It establishes who is making the request and hands the action to the service layer.
4. Follow the create action in `supportdesk/service.py`. Business rules decide whether the request is valid, whether its request ID was already used, and what needs to be saved.
5. Open `supportdesk/db.py` to inspect the database structure. The ticket and its history must remain consistent. The prediction is supporting information; a failed prediction must not lose the request.
6. Sign in as the supervisor, find the same number, and triage it. Inspect the history to see the action recorded.

**Check your understanding:** The interface collects an action; the API is its defined entry point; the service applies business rules; the database preserves the result. The model suggests a category, and a configured rule maps that category to a team. Human confirmation remains necessary.

**Exercise:** Submit a second request, then explain why its assigned team can still be empty even when a category was suggested. Answer: a prediction is not a confirmed assignment; new requests wait for supervisor triage.

## Second lesson: ask the database a business question

For the complete guided exercise, follow [Lesson 2: reliable SQL metrics](SECOND_LESSON.md). It covers team workload, page counts versus full totals, missing response times, reopened tickets, and one-to-many JOINs. The shorter example below is a first query to try.

From the project directory, open a Python prompt and run:

```python
import sqlite3

connection = sqlite3.connect(
    "file:data/supportdesk.db?mode=ro", uri=True
)
rows = connection.execute("""
    SELECT id, title, status, team, version
    FROM tickets
    ORDER BY id DESC
    LIMIT 5
""").fetchall()
for row in rows:
    print(row)
connection.close()
```

This read-only connection asks for the five newest tickets. `SELECT` chooses the fields, `ORDER BY` puts the highest IDs first, and `LIMIT` keeps the result short. A database record explains what the application is showing; it does not bypass application permissions in normal use. Direct database access is a developer activity on this local demo.

**Exercise:** Change the query to count tickets by status:

```sql
SELECT status, COUNT(*) AS ticket_count
FROM tickets
GROUP BY status
ORDER BY ticket_count DESC;
```

Compare the result with the supervisor's view, using the same filters. An agent's queue includes their own or team tickets, while their Insights metrics cover only their team; those totals can differ legitimately.

## Learning checkpoints

Use these questions to practise. They do not block implementation.

| Stage | Practical exercise | Two interview questions |
| --- | --- | --- |
| Business problem | Explain the charter in one minute | Who benefits? How would you measure improvement in a real deployment? |
| Data audit | Inspect the fields used by the classifier | What is the label? Which later information could leak the answer? |
| Requirements | Trace R05 to a repeated submission | How is a user story different from an acceptance check? Why reuse a request ID? |
| System design | Follow the create path above | Why use an API? Why enforce permissions in the backend? |
| Manual workflow | Resolve and reopen a ticket | Why store history? How do stale-version conflicts protect work? |
| Model evaluation | Read one class-level error example | Why use a baseline? Why keep a final test set untouched? |
| Model integration | Review an uncertain suggestion | Is team routing learned? What happens when prediction fails? |
| Analytics | Reconcile one status count | What is the denominator? How are reopened tickets treated? |
| Testing | Read a failed-access test | What does an integration test prove? Why is a hidden button insufficient? |
| Portfolio | Deliver the demo script | Which decision would you change at larger scale? What work was AI-assisted? |

## Key answers

- **API:** One consistent entry point for input validation and business rules.
- **Version:** An outdated edit fails visibly instead of silently overwriting newer work.
- **Baseline:** Model complexity must earn its place through measured comparison.
- **Separate data:** Public text supports classification evaluation; invented workflow histories demonstrate reporting, not real savings.
- **Corrections:** They support review; saving them does not retrain the model.

## Describing your contribution honestly

Practise explaining a technique's purpose, code path, result, and limitation. Describe AI assistance and your own contribution accurately. A suitable statement, when true, is: "AI-assisted development; I reviewed and studied the requirements, implementation, tests, and evaluation."

Use `docs/VALIDATION.md` for executed checks and release limitations. Requirements describe expected behaviour; validation reports what was observed.
