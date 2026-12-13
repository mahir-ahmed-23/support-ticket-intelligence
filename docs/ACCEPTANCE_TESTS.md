# Acceptance tests

Each [requirement](REQUIREMENTS.md) maps to a regression test. To run a single case, use `python -m pytest -q -k test_concurrent_idempotent_submission`.

| ID | Scenario | Test |
| --- | --- | --- |
| R01 | Login and revocation | [`test_authentication_session_revocation_and_storage`](../tests/test_api.py) |
| R02 | Requester isolation | [`test_requester_visibility_and_permissions`](../tests/test_api.py) |
| R03 | Team scope and transfers | [`test_agent_team_boundary_and_transfer`](../tests/test_api.py) |
| R04 | Input and assignment validation | [`test_invalid_transitions_assignment_and_inputs`](../tests/test_api.py) |
| R05 | Concurrent retries | [`test_concurrent_idempotent_submission`](../tests/test_api.py) |
| R06 | Manual fallback | [`test_model_failure_preserves_ticket`](../tests/test_api.py) |
| R07–R08 | Status changes and audit trail | [`test_complete_workflow_comments_reopen_and_audit`](../tests/test_api.py) |
| R09 | Stale edits | [`test_simultaneous_updates_have_one_winner`](../tests/test_api.py) |
| R10 | Comment recovery | [`test_failed_comment_keeps_draft_and_success_clears_it`](../tests/test_ui.py) |
| R11 | Original suggestion and review | [`test_prediction_review_metrics_preserve_original_suggestion`](../tests/test_api.py) |
| R12 | Metric reconciliation | [`test_metrics_reconcile_to_known_records`](../tests/test_api.py) |
| R13 | Model report and policy | [`test_report_has_real_evaluation_and_review_semantics`](../tests/test_predictor.py) |
| R14 | Restart and seed integrity | [`test_seed_records_are_explicit_and_startup_is_idempotent`](../tests/test_api.py) |
| R15 | Queue totals and filters | [`test_large_queue_pages_and_summaries_respect_filters_and_roles`](../tests/test_api.py) |
| R16 | Lost response recovery | [`test_lost_submission_response_recovers_once`](../tests/test_ui.py) |

## Triage and search

- The [search tests](../tests/test_api.py) cover displayed IDs such as `SD-0018`, literal matches in titles and requester permissions.
- The [queue tests](../tests/test_ui.py) distinguish an empty queue from a filter with no matches.
- The [score boundary test](../tests/test_predictor.py) checks that a score below 0.40 withholds the category. A manual choice on such a ticket does not count as correcting a suggestion.

See [validation](VALIDATION.md) for the full suite, model reproduction and browser checks.
