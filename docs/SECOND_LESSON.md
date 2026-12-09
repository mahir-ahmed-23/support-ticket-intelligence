# Lesson 2: turn a business question into reliable SQL

**Goal:** explain where a dashboard number comes from and verify it yourself. Allow about 20–30 minutes. Start the app using the README and sign in as `sam.supervisor`. Keep the app running and use a second terminal in the project folder for the commands below.

First activate the project environment in that second terminal:

- macOS/Linux: `source .venv/bin/activate`
- Windows PowerShell: `.\.venv\Scripts\Activate.ps1`

If PowerShell blocks activation, leave that policy unchanged and replace `python` in each exercise command with `.\.venv\Scripts\python.exe`. On macOS/Linux, you can similarly use `.venv/bin/python` without activation.

The exercise uses your local demonstration records. It does not measure a real company's performance. No paid tools or API keys are needed.

## 1. Define the question before calculating

A support manager asks: **“How many tickets still need work, and which teams have them?”**

We define an open ticket as any current status other than Resolved or Closed. Waiting for Requester still counts because the problem has not been resolved. This definition is a business decision, not a fact Python can decide for us.

Run:

```bash
python scripts/explore_database.py workload
```

The helper prints this SQL and its result:

```sql
SELECT COALESCE(team, 'Unassigned') AS team,
       COUNT(*) AS open_tickets
FROM tickets
WHERE status NOT IN ('Resolved', 'Closed')
GROUP BY team
ORDER BY open_tickets DESC;
```

| Part | Meaning in this project |
| --- | --- |
| `FROM tickets` | Start with one row per ticket |
| `WHERE` | Keep the tickets still needing work |
| `GROUP BY team` | Put the remaining tickets into team groups |
| `COUNT(*)` | Count tickets in each group |
| `COALESCE` | Display missing team names as Unassigned |
| `ORDER BY` | Put the largest backlog first |

Add the group counts. They should match the supervisor's **Open tickets** card. With an untouched fresh seed, that total is **12**. Your own submissions or status changes will change it.

## 2. Separate a page of records from the full result

The queue displays 25 tickets at a time. Imagine there are 60 open tickets. Showing 25 on the first page must not make the dashboard report that there are only 25 open tickets.

The API now returns both the requested page and SQL totals across all records matching the same permissions and filters. The queue cards use an unfiltered summary across the account's visible tickets. The list count uses the selected filters. These are labelled separately.

Run:

```bash
python scripts/explore_database.py status
```

Changing pages in the app must not change these database counts. A status filter changes which records appear in the list, but not the unfiltered queue cards.

Offset pagination is simple for this local app: offset 0 starts at the newest matching record; offset 25 skips the first 25. Rows are ordered by update time and then ID. If tickets change while you move between pages, their position can move. Each response is consistent, but multiple page requests are not one frozen snapshot.

## 3. Check the denominator of an average

The next question is: **“How long did people wait for their first human response?”**

Run:

```bash
python scripts/explore_database.py response
```

```sql
SELECT COUNT(*) AS all_tickets,
       COUNT(first_response_at) AS responded_tickets,
       COUNT(*) - COUNT(first_response_at) AS without_response,
       ROUND(AVG((julianday(first_response_at)
                - julianday(created_at)) * 24), 3) AS avg_response_hours
FROM tickets;
```

`COUNT(*)` counts every ticket. `COUNT(first_response_at)` counts only non-NULL response timestamps. Missing timestamps are stored as SQL `NULL`. `AVG` ignores missing values. `julianday` converts a timestamp to a day value, and multiplying the difference by 24 converts days to elapsed hours.

In the untouched seed, this returns **18 total tickets, 15 with a response, three without a response, and a 3.2-hour mean**. Report the 15-ticket denominator alongside the mean. Treating the other three tickets as zero hours would incorrectly make response performance appear better. If nobody has responded, the average is null, not zero.

A response means a public comment from an authorised staff member other than the person who submitted the ticket. An automatic prediction or status change does not count. Time is elapsed UTC time, including nights and weekends; it is not business hours.

For resolution, also run:

```bash
python scripts/explore_database.py resolution
```

The untouched seed has **six currently Resolved/Closed tickets with resolution timestamps and a 20.5-hour mean**. Reopening removes a ticket from this sample until it is resolved again. Its next duration runs from original creation to the latest resolution, including waiting and reopening time. That sample rule matters when comparing periods.

## 4. Avoid a common JOIN mistake

A ticket can have several comments. Joining tickets to comments therefore produces several rows for the same ticket.

```bash
python scripts/explore_database.py join_check
```

```sql
SELECT COUNT(*) AS joined_rows,
       COUNT(DISTINCT t.id) AS distinct_tickets,
       COUNT(c.id) AS comments
FROM tickets AS t
LEFT JOIN comments AS c ON c.ticket_id = t.id;
```

`LEFT JOIN` retains tickets without comments. `COUNT(DISTINCT t.id)` counts each ticket once. `COUNT(c.id)` counts actual comments, ignoring the missing comment value for tickets with none. After adding multiple comments to one ticket, the joined-row count can exceed the ticket count.

Do not calculate ticket-level averages directly over this joined table: tickets with more comments would receive extra weight. Aggregate tickets first, or aggregate comments separately before joining.

## 5. Run one small experiment

1. Record the supervisor's open count and the SQL workload groups.
2. As Maya, submit one fictional ticket. Predict the new open and Unassigned counts before checking them.
3. As Sam, set its category to Layout and status to Triaged. Unassigned should fall by one and Rendering should rise by one. The overall open count should stay the same.
4. Move it to In Progress, then Resolved with a note. Overall open and Rendering open should each fall by one.
5. Reopen it with a reason. Both open counts should rise by one; its current resolution timestamp should be empty.

Use your initial numbers as the baseline, because this exercise intentionally changes the demo database. Do not overwrite an existing database to obtain the fresh-seed numbers. If you choose an alternate database with `SUPPORTDESK_DB`, the SQL helper respects it; `--db PATH` takes precedence.

## Interpret the result carefully

An example observation for the untouched seed is: “Runtime has three open tickets, the largest backlog among assigned teams, and another three tickets are unassigned. I would check ticket age, issue complexity and staff capacity before recommending extra staffing.” A count alone does not establish the cause or prove a staffing decision will help.

The SQL helper reads all local records as a developer exercise. It does not apply signed-in app permissions. Compare it with the supervisor view. An agent's queue includes their own or team tickets, while their Insights view covers only their team, so those counts can legitimately differ.

## How this demonstrates the four roles

| Role | What you can explain |
| --- | --- |
| Business Analyst | Why Waiting counts as open and what decision the metric supports |
| Systems Analyst | Why permission scope and summary totals belong in the API contract |
| Data Analyst | How filtering, grouping, joins and denominators affect results |
| Data Scientist | Why operational counts cannot establish model accuracy; held-out labelled data is separate evidence |

**Interview question 1:** Why did you calculate totals in SQL rather than count tickets displayed on the screen?

**Answer:** The screen displays only one page. SQL can count every permitted matching record and return the requested page separately.

**Interview question 2:** Why might a lower response-time average still hide a problem?

**Answer:** Tickets without a response are excluded from the mean. The team might answer easy tickets quickly while other tickets wait. I would show the response sample size, unanswered count and waiting ages as well.

Code to trace: `scripts/explore_database.py` contains the teaching queries; `supportdesk/service.py` contains `list_tickets` and `analytics`; `app.py` turns their responses into the queue and Insights views.
