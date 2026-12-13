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

![Of 1,080 Mozilla issues, 584 suggestions matched, 115 differed and 381 issues received no suggestion.](images/triage.svg)

The [review rule](MODEL_CARD.md) allowed a suggestion on 64.72% of issues. Of those suggestions, 83.55% matched the recorded component. In the [ticket example](SCREENSHOTS.md#2-check-the-suggested-category), the supervisor can question a Graphics suggestion and investigate whether the problem concerns Layout.

A supervisor confirms the category before assignment. The ticket retains the initial prediction and each review decision. To test whether suggestions save time, compare time to triage and reassignment rates by category against a manual baseline. The demo provides no measured time savings.
