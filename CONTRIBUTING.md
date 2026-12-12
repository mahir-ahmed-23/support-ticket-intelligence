# Contributing

Describe the affected [requirement](docs/REQUIREMENTS.md) and add a regression test. Use fictional examples. Exclude local databases, raw downloads and private credentials.

Run the [test suite and model checks](docs/VALIDATION.md). For interface changes, run the [Chromium checks](docs/BROWSER_REVIEW.md). Document changes to metrics, taxonomy or model inputs alongside their evaluation results.

After reviewing the changed files, refresh and verify the release manifest. Commit it with the source changes.

```bash
python scripts/build_release.py --write-manifest
python scripts/build_release.py --check
```
