# Validation — release 1.0

Checked on **9 December 2026**. Intended scope: local portfolio demonstration and GitHub source publication. Validation reports observed evidence; it does not certify production readiness or perfection.

## Clean installation and functional suite

A fresh isolated **Python 3.12.16 Linux** virtual environment installed `requirements-dev.txt` from public PyPI, using `requirements-lock.txt`. `python -m pip check` reported no dependency conflicts. The runtime and model dependency pins remain compatible with the bundled model.

```bash
python -m pytest -q
```

**Latest local review result: 106 passing cases in 32.42 seconds.** The remaining Starlette/httpx deprecation warning is recorded; it is not a test failure. The warning concerns the test client rather than a failed user workflow.

| Area | Coverage |
| --- | --- |
| API and workflow — 29 cases | Authentication, exact password matching, expiry/revocation, requester/team access, lifecycle, history, stale/concurrent edits, retry IDs, oversized inputs, partial-write rollback, consistent reads and metric reconciliation |
| Real-HTTP UI — 17 cases | Submission/triage, staff pages, stale edits, pagination, lost/malformed responses, explicit recovery, preserved drafts, transfer-revoked access, literal text, session expiry and denominators |
| Model and preparation — 38 cases | Corrupt/missing/mismatched artifacts, finite and consistent report metrics, matrix/count validation, Unicode-safe HTTP fallback, unsupported inputs, title reconstruction, cache invalidation, threshold policy and prediction alignment |
| Launcher — nine cases | Invalid/occupied ports, readiness success/failure/timeout, cleanup and unresponsive child handling |
| Release package — 13 cases | Excluded local state and theme secrets, exact saved-manifest verification, explicit refresh, reproducible bytes, broken links, credential patterns and version consistency |

Streamlit AppTest exercises real widgets and reruns against a real temporary HTTP API. It is functional UI evidence, not a pixel-level browser or accessibility audit. [Acceptance mapping](ACCEPTANCE_TESTS.md) identifies representative tests by requirement.

## Actual process and packaging checks

The clean environment launched the API and Streamlit against a new temporary database. Both health endpoints responded; login and a scoped/paginated queue request succeeded with the expected seed totals. Ctrl+C returned exit code zero and both child listeners stopped.

The initial release ZIP was extracted into a separate directory for its release smoke check. Its manifest verifies the exact bytes of packaged files. The release builder parses Python, checks relative Markdown targets, verifies application/package versions, and rejects unexpected file types in release areas or matching private-key/token patterns. Local databases, raw downloads, environments and caches are excluded. These pattern checks are an additional safeguard, not proof that no possible secret can exist.

The additional review made `--check` verify the saved source manifest as well. Changed hashes, sizes, versions, missing/extra/duplicate entries and unreadable manifests now fail verification. Only an explicit `--write-manifest` refreshes it after reviewed edits. `.gitattributes` keeps text bytes at LF across platforms; a checkout with `core.autocrlf=true` preserved both text and binary bytes. The exact theme configuration is included, while its sibling secrets file is excluded from Git and release archives.

## Dependency advisory scan

`pip-audit 2.10.1` checked **53 installed packages**, reported **zero known vulnerabilities** and skipped **zero packages** in the audited environment. The dated machine-readable result is [DEPENDENCY_AUDIT.json](DEPENDENCY_AUDIT.json). This is an advisory lookup at a point in time, not a guarantee that dependencies contain no vulnerabilities.

## Public repository and completed cross-platform CI

The public repository is [mahir-ahmed-23/support-ticket-intelligence](https://github.com/mahir-ahmed-23/support-ticket-intelligence). A separate public clone of initial release commit `e27140be9ef556d91275c074d7578c0e6ff8f137` matched all **63 initial release files** by SHA-256 and Git blob hash. All 33 relative README links resolved; local databases, raw downloads, environments and caches were absent from that tracked tree. That initial publication passed 75 tests on each operating system in [run 1](https://github.com/mahir-ahmed-23/support-ticket-intelligence/actions/runs/48246907959).

Following the additional review and fixes, [GitHub Actions run 48252655779](https://github.com/mahir-ahmed-23/support-ticket-intelligence/actions/runs/48252655779) completed all four jobs successfully on 9 December 2026 for commit `ba186e506e60ce1c18e5ed9b3e30be24b71d9507`:

| Python 3.12 job | pytest result | Dependency check | Classifier reproduction | Release/link check |
| --- | --- | --- | --- | --- |
| Linux — `ubuntu-24.04` | 106 passed; 35.51 s | Passed | Verified, including refit | Passed, including saved manifest |
| Windows — `windows-latest` | 106 passed; 45.88 s | Passed | Verified, including refit | Passed, including saved manifest |
| macOS — `macos-latest` | 106 passed; 49.91 s | Passed | Verified, including refit | Passed, including saved manifest |

Each Python job installed the declared dependencies in its own runner and reported the same one test-client deprecation warning. The fourth job completed the Chromium browser journeys described below. These hosted-runner results do not establish installation on the learner's own computer.

The workflow pins checkout/setup-python actions by verified commit SHA and grants read-only repository contents permission. Future pushes rerun the platform and browser checks; consult the [latest workflow results](https://github.com/mahir-ahmed-23/support-ticket-intelligence/actions/workflows/ci.yml) for later commits.

## Executed Chromium and visual review

The completed browser job used **Chromium 151.0.7922.34**, **Playwright 1.62.0** and **Streamlit 1.68.0**. Both the **1440 × 1000 desktop** and **390 × 844 narrow** viewport journeys completed against a temporary fictional database. The run recorded no browser page errors and no detected horizontal page overflow.

The browser checks confirmed login using Tab/Enter, a saved comment followed by an empty comment editor, and a new submission form with reset fields after returning from a created ticket. These checks cover the specific interactions exercised; they do not constitute a complete keyboard audit.

All **18 actual captures** were inspected directly. No material visual defect was found in the captured regions. The [screenshot gallery](SCREENSHOTS.md) presents selected captures; [BROWSER_REVIEW_RESULT.json](BROWSER_REVIEW_RESULT.json) records the machine-readable result. Screenshots show the actual application and fictional records, not generated interface mockups.

The narrow viewport is a responsive-layout check, not a physical-phone test. Full keyboard coverage, screen-reader use, 200% zoom, other browsers and the learner's own device remain unverified. See the [browser review procedure](BROWSER_REVIEW.md) for those follow-up checks.

## Independently reproduced classifier and preparation

```bash
python scripts/reproduce_evaluation.py --retrain
```

Fresh selection/refitting from frozen training/validation features reproduced all reported model metrics, per-class results, confusion matrix, review-policy selection, majority baseline and stored test prediction alignment.

| Held-out measure | Reproduced result |
| --- | ---: |
| Test examples | 1,080 |
| Accuracy | 0.6777777778 |
| Macro-F1 | 0.6827047328 |
| Suggestion coverage | 0.6472222222 — 699 examples |
| Correctness among suggestions | 0.8354792561 |

A separate audit reprocessed the retained raw source snapshot: all **4,351 source IDs and hashes**, exclusion counts, the **3,992-feature** training-only vocabulary/IDF and all frozen feature matrices matched. The keyword baseline also reproduced from that retained text. Model files and measured results are unchanged from the prior release.

The delivered offline command reproduces the **classifier stage**, not raw acquisition/vectorization. Raw source text is not packaged; a fresh public-source acquisition may change. Derived features and vocabulary are not described as anonymous data or blanket licensing clearance. See [source notes](SOURCE_NOTES.md), [data audit](DATA_AUDIT.md) and [model card](MODEL_CARD.md).

## Operational and SQL reconciliation

A fresh fictional database contains 18 explicitly synthetic tickets: 12 open, three Resolved and three Closed. Three are unassigned. Fifteen have a first human response; six have a current resolution timestamp. Corresponding averages are 3.2 elapsed hours to first response and 20.5 elapsed hours to latest resolution.

Read-only SQL exercises reproduced these values. The create–triage–resolve–reopen scenario produced the documented total/team changes and cleared current resolution time on reopening. Foreign-key checks passed. Four simultaneous initializations still produced exactly seven demo users and 18 tickets. No synthetic record invents model success or organisational savings.

## Unverified or intentionally excluded

- **Broader browser/device/accessibility coverage:** physical phones, full keyboard navigation, screen readers, 200% zoom and other browsers remain unverified. Completed Chromium journeys and inspection of their captured regions are recorded above.
- **Installation and practice on the learner's own computer:** not yet observed.
- **Public production deployment, load/abuse testing, enterprise authentication, real business impact and broad-domain model generalisation:** outside the stated release claim.
- **Comment retry idempotency:** comments have no request UUID. After an uncertain response, the UI preserves the draft and asks the user to check the conversation before retrying.
- **Offset pages under concurrent changes:** each response is consistent, but separate page requests do not form a frozen export.

[The release review](RELEASE_REVIEW.md) records findings and corrections. Passing the supplied checks supports the defined local workflow; it does not remove these limits.
