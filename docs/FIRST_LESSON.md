# First lesson: follow one support ticket

You already know basic Python and SQL. This exercise connects them to one business task: recording a request and getting it to a support team.

## The business requirement

"A requester must be able to submit a software problem and receive a ticket number. Staff must be able to find it, assign responsibility, and see its history."

The first part is a Business Analyst's requirement. The screens, API and database are the Systems Analyst's design. Checking the records with SQL is Data Analyst work. Evaluating a learned category recommendation is Data Scientist work.

## Run a short scenario

1. Follow the root README to start the application. All accounts and scenarios are fictional.
2. Sign in as `maya.requester` using the documented local demo password.
3. Submit a ticket with a clear title and description. Example title: "Text overlaps when the browser window is resized". Describe what you did, what you expected and what happened.
4. Note the ticket number and open its details. A category suggestion is advice; a supervisor still reviews the assignment. An uncertain or unavailable prediction does not stop the ticket from being saved.
5. Sign out and sign in as `sam.supervisor`. Find the same ticket, choose its category/team, and triage it.
6. Inspect the history. You should be able to see who changed the ticket and when.

Do not interpret an artificial scenario as measured business improvement. Seeded tickets show how the workflow and calculations behave.

## What happens behind Submit

The Streamlit screen collects your text. It sends an HTTP request to the FastAPI backend. The backend checks who you are and whether the input is valid, runs the ticket creation logic, and saves the ticket plus its initial history event in SQLite. It returns the result to the screen.

Saving the ticket and event together is a **transaction**: either the connected database changes succeed together, or they are rolled back. This helps prevent a ticket from existing without the corresponding history.

The interface does not directly write to the database. Keeping the rules in the backend means every client must follow the same permissions and validation.

## Inspect it with SQL

From the project folder, run:

```bash
python scripts/explore_database.py latest
python scripts/explore_database.py people
python scripts/explore_database.py workload
python scripts/explore_database.py provenance
```

The helper opens the database in read-only mode and prints both the SQL and its result.

This first query selects five recently created tickets:

```sql
SELECT id, title, status, team, synthetic
FROM tickets
ORDER BY created_at DESC
LIMIT 5;
```

- `SELECT` chooses the columns.
- `FROM tickets` chooses the table.
- `ORDER BY` puts the newest records first.
- `LIMIT 5` keeps the example small.
- `synthetic = 1` identifies seeded demonstration records.

## One small exercise

Before submitting another ticket, predict how the `workload` query will change. Submit a ticket, run the query again, and check your prediction. Then have the supervisor assign the ticket to a team and check which group changes.

The key observation: the chart, SQL result, and application should agree because they describe the same stored records.

## Two interview questions

**Why is an API useful here?** It gives the interface a defined way to request actions while the backend consistently enforces validation, permissions, and workflow rules.

**Why keep ticket history separately from the current ticket row?** The current row quickly answers "What is the status now?" History answers "How did it reach that status, who changed it, and when?"

## Where to look in the code

- `app.py`: what the user sees and the API calls made by screen actions.
- `supportdesk/api.py`: the HTTP endpoints.
- `supportdesk/service.py`: business rules and operations.
- `supportdesk/db.py`: tables, connections and clearly labelled seed records.
- `supportdesk/predictor.py`: the model adapter and manual-review fallback.

You do not need to memorise every line. Start by tracing this one complete action and explaining why each component exists.
