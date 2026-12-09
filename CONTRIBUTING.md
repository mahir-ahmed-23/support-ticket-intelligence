# Contributing

Use the Python version and setup commands in the README. Keep examples fictional and exclude local databases, raw source downloads, sessions and credentials from commits. Documented demonstration credentials are intentional; private credentials are not.

Before proposing a change, state the user problem, expected behaviour, and the requirement it affects. Add a regression test for a corrected failure or a meaningful new rule. Run:

```bash
python -m pytest -q
python scripts/reproduce_evaluation.py --retrain
python scripts/build_release.py --write-manifest
python scripts/build_release.py --check
```

Refresh the manifest only after reviewing the intended source changes, and commit it with those changes. `--check` is read-only and rejects a missing, malformed or stale manifest; it does not approve or repair changed files. Building a ZIP generates a fresh manifest for that archive without requiring an existing source manifest.

For interface changes, also follow [the browser review](docs/BROWSER_REVIEW.md). Automated functional tests and a visual review provide different evidence.

Keep permissions and workflow decisions in the backend. Preserve the original model suggestion and audit history. Treat operational synthetic data and held-out model evaluation as separate evidence. Any change to metric definitions, model inputs, taxonomy or review policy needs corresponding documentation.

Do not replace the bundled model with an untrusted serialized file. A retrained model needs versioned evaluation evidence and source/provenance records. Package releases with `scripts/build_release.py`; this includes a file-integrity manifest and excludes local state.
