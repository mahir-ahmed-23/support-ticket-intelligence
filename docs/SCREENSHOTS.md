# Application screenshots

These are unchanged captures of the running application from [GitHub Actions run 7](https://github.com/mahir-ahmed-23/support-ticket-intelligence/actions/runs/48252655779), captured on 9 December 2026 at commit `ba186e506e60ce1c18e5ed9b3e30be24b71d9507`. They are actual screenshots, not mockups. Accounts, operational records and browser-review submissions are fictional.

The four desktop images use a 1440 × 1000 viewport; the narrow form uses 390 × 844. The app uses internal scrolling, so images show the visible region rather than every section of a page. All 18 captures from the run were inspected directly during the AI-assisted release review; these five were selected for a short walkthrough. See the [browser review and its limits](BROWSER_REVIEW.md) and [machine-readable result](BROWSER_REVIEW_RESULT.json).

## Review the work queue

Queue totals, search and filters give a supervisor an overview of the fictional desk. The API limits each account to its permitted tickets.

![Supervisor work queue with status, priority and category filters](images/app-work-queue.png)

## Follow a submitted issue

A successful submission opens its saved ticket. The model recommendation is separate from the confirmed category and assignment; a person makes the decision.

![Saved fictional ticket with success confirmation and a category recommendation requiring human confirmation](images/app-ticket.png)

## Interpret operations with context

Charts and response-time figures expose definitions and sample sizes. Synthetic workflow records demonstrate the calculations; they do not establish measured business improvements.

![Operational insights with workload, ticket status and service timing metrics](images/app-insights.png)

## Inspect model evidence

The Model Lab separates overall accuracy, macro-F1, suggestion coverage and conditional correctness, with a baseline comparison and per-category results.

![Model Lab showing held-out evaluation and the rendered baseline comparison table](images/app-model-lab.png)

## Submit from a narrow browser viewport

The form and primary action remain reachable in a 390-pixel-wide viewport. This is a responsive-layout check in desktop Chromium, not a physical-phone test.

![Ticket submission form in a narrow browser viewport](images/app-narrow-submit.png)

The complete browser artifact had SHA-256 `91760cfe49a4acac92393e927a4aeaf483edf4d20b79df11a332673b9714c7fc`. Selected images are also covered by the repository release manifest. Full CI artifacts have limited retention; the selected images and JSON record are retained here.
