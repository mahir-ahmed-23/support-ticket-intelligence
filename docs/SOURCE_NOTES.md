# Data sources and attribution

## Mozilla Bugzilla

Mozilla community reporters and reviewers supplied the public issues, labels and histories retrieved through the [Bugzilla API](https://bugzilla.mozilla.org/rest/bug). The [API reference](https://bugzilla.readthedocs.io/en/latest/api/core/v1/bug.html) covers search and change history. [Mozilla’s article on triage](https://hacks.mozilla.org/2019/04/teaching-machines-to-triage-firefox-bugs/) explains why the model uses the title available at submission.

This independent project has no Mozilla endorsement. The [MIT licence](../LICENSE) covers the original application code and documentation. Review [Mozilla’s terms](https://www.mozilla.org/en-US/about/legal/terms/mozilla/) before reusing third-party content. Public access does not establish blanket redistribution rights for reports or derived material.

The release includes issue IDs, title hashes, numeric features, model files and evaluation results. It excludes raw API responses, complete source titles, comments and personal fields. The fitted vocabulary and features may reveal terms or short phrases. Running the downloader creates a local cache of unredacted summaries. Keep that cache private.

## Excluded sample

Noelia López Durán of Universidad de Sevilla published the [Mozilla CORE issue report dataset](https://zenodo.org/records/15349870) under CC BY-SA 4.0. The inspected sample had only 99 reports with sparse labels. It was excluded from training and evaluation. Its licence applies separately from the API data.

## Operational records

All demo identities, requests and timings are fictional. They support workflow and reporting tests. Model evaluation uses the separate [Bugzilla cohort](DATA_AUDIT.md).
