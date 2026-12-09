# Data and model source notes

## Used for modelling

Source: public Mozilla community issue reports and their triage/change histories, obtained through [Bugzilla's public API](https://bugzilla.mozilla.org/rest/bug). Attribution is to the original Mozilla community reporters and reviewers. Public issue IDs and source URLs are retained so a reviewer can inspect provenance.

API documentation: [Bugzilla bugs, history, and search](https://bugzilla.readthedocs.io/en/latest/api/core/v1/bug.html).

The original-title method follows the general concern documented in [Mozilla's explanation of issue triage](https://hacks.mozilla.org/2019/04/teaching-machines-to-triage-firefox-bugs/): information added after a report is filed should not be presented as available at initial classification time. This project is an independent educational implementation, not Mozilla's model or an endorsed service.

## Content and redistribution

Mozilla's [Websites and Communications Terms](https://www.mozilla.org/en-US/about/legal/terms/mozilla/) distinguish content authored by Mozilla, contributors, and other sources. Those terms do not establish one explicit blanket licence for every public issue report. Public accessibility and the licence of Bugzilla's software are not the same as a licence for all report text.

Accordingly, this release does **not** redistribute the raw API responses, source title corpus, comments, people fields, or the large Zenodo sample. It includes the project's code, a fitted educational model, aggregate evaluation results, source-ID/hash manifests, and frozen numerical feature matrices for offline classifier-stage reproduction. The model and vectorizer are derived from source text; no blanket licence claim is made for third-party source content or all possible uses of derived artefacts. Review the relevant source terms before redistributing source records or reusing the benchmark in another setting.

The project source-code licence applies to original project code only. It does not relicense Mozilla content. Acquisition scripts retrieve public information at the user's request without authentication and retain only the necessary audited fields.

Frozen matrices and the vectorizer vocabulary can reveal terms and short word sequences from the source. They are derived representations, not an anonymisation guarantee. Excluding complete raw titles reduces direct redistribution but does not erase provenance or settle all rights in derived material. Mozilla's linked terms were reviewed again on 9 December 2026; this project does not claim Mozilla endorsement or blanket clearance for every downstream use.

## Investigated but rejected

[Mozilla CORE issue report dataset, DOI 10.5281/zenodo.15349870](https://zenodo.org/records/15349870), published by Noelia López Durán, Universidad de Sevilla. Its listing declares CC BY-SA 4.0. The approximately 87.4 MB sample was audited but rejected for this multiclass task because it contains only 99 reports with sparse labels. **That dataset's CC licence is not applied to the separate API dataset used here.**

## Synthetic application data

Seeded demo names, ticket descriptions, work histories, timings, and role accounts are fictional. They demonstrate product behaviour and SQL analysis. They are not imported Mozilla people or operational records, and they are not used to claim model performance or business savings.

## Included audit artefacts

- `artifacts/model_report.json`: training/validation/test method and numerical results.
- `artifacts/data_audit.json`: source cohort filtering and split counts.
- `artifacts/cohort_manifest.csv`: source issue IDs, labels, dates, split, token counts, and original-title hashes.
- `artifacts/test_predictions.csv`: test labels, predictions, scores, and suggestion flags.
- `artifacts/benchmark_features_*.npz`: frozen train-only-vectorizer representations for classifier-stage reproduction.
- `artifacts/classifier.joblib`: trusted local vectorizer and fitted model; never accept replacement artifacts from untrusted users.
