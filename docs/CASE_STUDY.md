# Who should review the next ticket?

**Triage the three unassigned requests first.** In the fictional starting queue, 12 of 18 tickets are open. Runtime has three, and Rendering, Connectivity and Media have two each. Review ticket age and complexity before shifting staff between teams.

## Reconcile the queue

```sql
SELECT COALESCE(team, 'Unassigned') AS team, COUNT(*) AS open_tickets
FROM tickets
WHERE status NOT IN ('Resolved', 'Closed')
GROUP BY team
ORDER BY open_tickets DESC, team;
```

Run `python scripts/explore_database.py workload` against a [fresh database](QUICKSTART.md) to check the counts.

The mean first response is **3.2 hours** across the 15 tickets with a public staff reply. Status changes do not count as replies. Mean time to the latest resolution is **20.5 hours** across the six resolved or closed tickets. Both measures include waiting time. The three unanswered tickets are absent from the response average, so the supervisor also needs the queue view.

## Decide when to suggest a category

On a separate [benchmark of 1,080 Mozilla issues](MODEL_CARD.md), the classifier offered 699 suggestions. Of those, 584 matched the recorded component and 115 missed. The remaining 381 required manual categorization.

A supervisor confirms the category before assignment. The ticket retains the initial prediction and each review decision. To test whether suggestions save time, compare time to triage and reassignment rates by category against a manual baseline. The demo provides no measured time savings.
