# Acceptance checks and evidence map

This document tells a reviewer what each scenario is intended to prove and where its evidence lives. [VALIDATION.md](VALIDATION.md) is the authoritative record of the final executed suite and environment. An automated passing scenario is not a claim that every device, browser or input has been tested.

## Executable requirement traceability

These are actual test functions, not proposed tests. Names below identify representative coverage; some requirements span more than one file. Run the complete suite using the README's development setup.

| Requirements | Scenario and expected result | Executable evidence |
| --- | --- | --- |
| R01 | Invalid login denied; valid login creates a session; revoked session fails; password/token material is not exposed | `tests/test_api.py::test_authentication_session_revocation_and_storage` |
| R02 | Requester cannot retrieve or modify another requester's ticket | `test_requester_visibility_and_permissions` in `tests/test_api.py` |
| R03 | Own unassigned ticket remains visible to an agent; management remains team-scoped; cross-team transfer requires supervisor | `test_agent_can_see_own_unassigned_but_cannot_manage_it`, `test_agent_team_boundary_and_transfer` in `tests/test_api.py` |
| R04 | Invalid input, state change or assignment is rejected without accepting a partial action | `test_invalid_transitions_assignment_and_inputs`, `test_blank_taxonomy_values_are_rejected_without_mutation` in `tests/test_api.py` |
| R05 | Identical or simultaneous retries create one ticket; a changed payload with the same ID conflicts | `test_idempotent_submission_and_conflict`, `test_concurrent_idempotent_submission` in `tests/test_api.py` |
| R06 | Classifier failure or malformed output leaves a saved ticket for manual review | `test_model_failure_preserves_ticket`, `test_malformed_model_output_preserves_ticket` in `tests/test_api.py` |
| R07–R08 | Submit, triage, work, resolve, close and reopen with preserved history; required reasons enforced | `test_complete_workflow_comments_reopen_and_audit` in `tests/test_api.py` |
| R09 | A stale screen edit cannot replace a newer update; simultaneous changes have one winner | `test_optimistic_concurrency_after_comment`, `test_simultaneous_updates_have_one_winner` in `tests/test_api.py`; `test_staff_pages_and_stale_edit_warning` in `tests/test_ui.py` |
| R10 | Authorised comments are saved, closed-ticket comments are rejected, failed UI submissions retain a draft | Lifecycle API test above; `test_failed_comment_keeps_draft_and_success_clears_it` in `tests/test_ui.py` |
| R11 | Original suggestion remains distinguishable from the human review; unsupported input falls back | `test_prediction_review_metrics_preserve_original_suggestion` in `tests/test_api.py`; `test_unfamiliar_title_requires_review` in `tests/test_predictor.py` |
| R12 | Metric denominators and durations agree with known fixtures; chart totals share a consistent read | `test_metrics_reconcile_to_known_records`, `test_analytics_totals_and_breakdowns_share_a_read_snapshot` in `tests/test_api.py` |
| R13 | Evaluation artefacts expose measured scope and results; classifier stage can be reproduced | `test_report_has_real_evaluation_and_review_semantics` in `tests/test_predictor.py`; `scripts/reproduce_evaluation.py` |
| R14 | Stored records survive reinitialisation, and seed rows remain explicitly synthetic | `test_seed_records_are_explicit_and_startup_is_idempotent` in `tests/test_api.py`; launcher/release checks recorded in validation |
| R15 | More than 500 records remain reachable through pages; summaries obey scope and filters; UI resets filters/pages correctly | `test_large_queue_pages_and_summaries_respect_filters_and_roles`, `test_queue_summary_and_page_share_a_read_snapshot` in `tests/test_api.py`; `test_queue_pages_full_counts_and_filter_reset` in `tests/test_ui.py` |
| R16 | A lost successful POST response is recoverable with the same payload/UUID; starting a separate request is explicit | `test_lost_submission_response_recovers_once`, `test_new_request_after_uncertain_submission_requires_explicit_action` in `tests/test_ui.py` |

The model-report test checks the packaged evidence and semantics. It does not independently prove raw-source acquisition or every data-preparation claim. The data audit and reproduction script explain the separate evidence for those stages.

## End-to-end acceptance scenario

Use a new fictional request, not a real customer issue. These steps are a repeatable manual script; automated equivalents exist, but human completion on the presenter's computer must be recorded separately.

| Step | Action | Expected observable result |
| --- | --- | --- |
| 1 | Start the app and sign in as Maya | Only her tickets and requester actions are visible |
| 2 | Submit a meaningful title and description | One new ticket number, New status, no confirmed category/team |
| 3 | Open the request | Actual suggestion/review/fallback appears; it does not auto-assign the ticket |
| 4 | Add a comment | Conversation and history update; the ticket version advances |
| 5 | Sign in as Sam and select category Layout | Configured Rendering team appears; a matching agent can be selected |
| 6 | Move to Triaged, then In Progress | Permitted transitions succeed and history explains each change |
| 7 | Resolve with an adequate note | Status becomes Resolved, resolution timestamp is present |
| 8 | Reopen with a reason | Status becomes In Progress, current resolved/closed times clear, reopening count advances |
| 9 | Compare supervisor Insights with SQL | Same-scope counts and denominators reconcile |
| 10 | Restart locally and revisit the ticket | The saved ticket and history remain available |

Use [DEMO_SCRIPT.md](DEMO_SCRIPT.md) for a shorter hiring-manager walkthrough and [SECOND_LESSON.md](SECOND_LESSON.md) for the SQL exercise.

## Human/device checks

These must not be marked complete merely because pytest passes. The current validation record includes completed desktop/narrow Chromium journeys and direct inspection of 18 actual captures; it distinguishes those results from broader device/accessibility checks that remain unverified.

| Check | Acceptance condition | Evidence to retain |
| --- | --- | --- |
| Learner's computer setup | Documented commands start both processes and cleanly stop them | OS, Python version, command result and date |
| Desktop browser | Text, controls, charts and errors remain readable with realistic content | Actual screenshots and browser/viewport details |
| Narrow screen | Important controls remain reachable without overlapping content | Actual narrow-viewport screenshots and observed behaviour |
| Keyboard/accessibility review | Main tasks can be completed by keyboard with visible focus and understandable labels/errors | Manual task results; automated checks alone are incomplete |
| GitHub clone | A new directory can install, test and run from the published repository | Commit ID and recorded command results after publication |
| Presenter understanding | Presenter can explain workflow, SQL denominator, model limitation and one failure recovery | A completed practice demonstration |

GitHub publication, an independently verified initial public clone and **106 passing tests on each of Linux, Windows and macOS** are recorded in [VALIDATION.md](VALIDATION.md). The same completed CI run exercised Chromium at 1440 × 1000 and 390 × 844, including Tab/Enter login, saved-comment/editor clearing and fresh-form reset, with no recorded page errors or horizontal page overflow. All 18 captures were inspected directly; the [gallery](SCREENSHOTS.md) and [result file](BROWSER_REVIEW_RESULT.json) retain the evidence. These results apply to the tested journeys and captured regions. Installation on the presenter's computer, full keyboard/screen-reader/zoom coverage, physical phones, other browsers and presenter understanding still need their own evidence.
