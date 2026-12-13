# Support Desk

[Run locally](QUICKSTART.md) · [Workflow and permissions](REQUIREMENTS.md) · [Browser checks](BROWSER_REVIEW.md)

## 1. Find work that needs an owner

The supervisor can filter by status, priority or category, or search for a ticket such as `SD-0018`. The totals cover the entire queue, even when the list is filtered.

![Supervisor queue with workload totals and filters](images/app-work-queue.png)

## 2. Check the suggested category

The title mentions overlapping text after a window resize. The classifier suggests **Graphics**. A supervisor can choose **Layout** and route the issue to Rendering. The ticket retains the original suggestion.

![New ticket with a Graphics suggestion awaiting a supervisor’s decision](images/app-ticket.png)

## 3. Check service levels

Compare the open backlog with first response and resolution times. The [case study](CASE_STUDY.md) explains why the response average excludes unanswered tickets.

![Open workload by team, ticket status and the sample size for each time metric](images/app-insights.png)

## 4. Review the classifier

Compare the classifier with keyword rules and inspect precision and recall by category. The [model evaluation](MODEL_CARD.md) uses held-out Mozilla issues.

![Model Lab showing the baseline, coverage and category results](images/app-model-lab.png)

<details>
<summary>Ticket submission on a narrow screen</summary>

![Fictional ticket in a 390-pixel browser window](images/app-narrow-submit.png)

</details>
