# Validation

[GitHub Actions](https://github.com/mahir-ahmed-23/support-ticket-intelligence/actions/workflows/ci.yml) runs the Python 3.12 suite on Linux, Windows and macOS. A separate Ubuntu job checks desktop and narrow Chromium layouts.

## Local checks

Activate the [project environment](QUICKSTART.md) and run these commands from the repository root.

```bash
python -m pip install -r requirements-dev.txt
python -m pip check
python -m pytest -q
python scripts/reproduce_evaluation.py --retrain
python scripts/build_release.py --check
```

| Check | Coverage |
| --- | --- |
| [Application tests](ACCEPTANCE_TESTS.md) | Permissions, workflow, concurrent writes, retries, reporting and UI state |
| [Classifier reproduction](MODEL_CARD.md) | Candidate refits, threshold selection and predictions using frozen features |
| [Release verification](../scripts/build_release.py) | File hashes, package version, Python syntax, local links and credential patterns |
| [Browser checks](BROWSER_REVIEW.md) | Keyboard login, ticket creation, saved comments and layout |

## Recorded evidence

On 9 December 2026, [the cross-platform run](https://github.com/mahir-ahmed-23/support-ticket-intelligence/actions/runs/48252655779) passed 106 tests per operating system. The [dependency audit](DEPENDENCY_AUDIT.json) found no known vulnerabilities in 53 installed packages on that date. For newer revisions, see the workflow results above.
