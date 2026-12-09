# Release 1.0 — GitHub portfolio package

The local application, documented contracts, model evidence and repository materials have completed the release review. See [validation](VALIDATION.md) for executed checks and [the review record](RELEASE_REVIEW.md) for defects corrected and remaining verification limits.

This release adds a case study, schema dictionary, ERDs, requirements-to-test mapping, GitHub publishing instructions, pinned transitive dependencies, CI configuration, a reproducible ZIP builder and an optional browser-review helper. It also corrects access revalidation, malformed-response recovery, literal user-text display, current review accounting, password handling, integer bounds, model-report integrity and process readiness/cleanup. No database migration or model retraining is required.

The additional professional review strengthens malformed UTF-8/non-finite model-report handling and saved-manifest verification, improves small-text contrast and theme consistency, and fixes visible comment-draft clearing and navigation back to a fresh submission form. Browser regression checks cover the corrected interactions.

Use Python 3.12. Keep an earlier project folder until the new release works. A new extracted folder uses its own database by default; set `SUPPORTDESK_DB` to an existing database's absolute path only after stopping the old instance. No subscription or paid API has been added.

The model and published metrics are unchanged. The project is [public on GitHub](https://github.com/mahir-ahmed-23/support-ticket-intelligence), and Linux, Windows and macOS each passed all **106 tests**, dependency compatibility, classifier reproduction and saved-manifest/release checks. A fourth CI job completed Chromium journeys at desktop and narrow viewports. All **18 actual captures** were inspected directly, with no material visual defect found in the captured regions. See [validation](VALIDATION.md) for the exact commit and CI evidence, and the [gallery](SCREENSHOTS.md) for selected captures. Installation on the learner's computer and broader device/accessibility coverage remain unverified.

---

# Release 0.2 — reliable queue totals and recovery

This release builds on the existing local workflow and classifier. No additional subscription, paid API, or database service is required. The model and its measured evaluation results are unchanged.

## Changes and reasons

| Review finding | Resulting behaviour |
| --- | --- |
| The old UI counted only the first 500 returned tickets | The queue has 25-row pages and SQL summaries across every matching permitted record. The list explicitly shows its range and total. |
| Concurrent changes could make analytics totals and breakdowns refer to different database states | Each analytics response reads all of its figures from one consistent database snapshot. |
| Blank assignment strings could reach SQLite and produce a server error | Request validation rejects blank category/team strings as invalid input. Existing null/omitted-field rules still apply. |
| UI text limits exceeded the API's accepted limits | Both accept at most 180 characters for a title, 10,000 for a description and 5,000 for a comment. |
| Losing a successful ticket POST response could strand the UI on a reused submission ID | The interface retains the original payload and ID for explicit recovery; a different request is started deliberately. |
| Comment form clearing was tied to submitting, rather than confirmed success | Failed submissions keep the draft; successful submissions clear it. |
| Recommendation instructions did not reflect an already recorded human review | The card distinguishes pending review from a recorded accepted or corrected category. |

## Learning additions

`docs/SECOND_LESSON.md` and the read-only SQL helper explain how business definitions, permission scope, pagination, missing values, and one-to-many JOINs affect metrics. The lesson includes a create–triage–resolve–reopen exercise and interview questions. See `docs/VALIDATION.md` for executed checks and limitations.

## Upgrading from 0.1

1. Stop the old application with Ctrl+C.
2. Extract this release into a new folder. Keep your old folder until the new release works.
3. Follow the README setup commands in the new folder. The dependency pins are unchanged.
4. By default the new folder starts its own local database. To retain prior demo work, set `SUPPORTDESK_DB` to the absolute path of your existing database before running the launcher. Use the same setting for the SQL exercises. Do not point two running demo instances at the same database during this learning exercise.

No schema change is required for this release. Never overwrite your existing database just to reproduce the untouched-seed examples.

Release 0.2 was a local educational prototype. Browser-session loss can clear pending submission recovery state, and offset pages can move when records are updated. The SQL lessons use elapsed time, not business hours. Browser and device checks were outstanding at that release; the current executed results and remaining limits are recorded in [validation](VALIDATION.md).
