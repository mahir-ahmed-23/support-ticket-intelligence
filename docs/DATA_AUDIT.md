# Data audit and selection decision

## The initial sample was rejected

The proposed [Mozilla CORE sample on Zenodo](https://zenodo.org/records/15349870) is approximately 87.4 MB but contains only **99 issues** and **36 exact component labels**. The largest exact class has 17 examples. Seventy-four issues date from 2017–2018; 92 had component changes and 10 had summary changes.

That is inadequate for a meaningful multiclass train/validation/test comparison. Its large byte size mostly reflects comments and history, not a large number of independent examples. No model scores in this project come from that sample.

## Selected source

The implemented benchmark uses the [Mozilla Bugzilla public API](https://bugzilla.mozilla.org/rest/bug) and its public issue histories. The download is bounded: the first up to 250 matching issues, ordered by issue ID, for each of five genuine Core component labels in each year 2021–2024. This produced **5,000 issues**. It is a deliberately balanced educational benchmark, not a random sample of production support demand.

| Genuine component label | Fictional application team |
| --- | --- |
| Layout | Rendering |
| Graphics | Rendering |
| Networking | Connectivity |
| JavaScript Engine | Runtime |
| Audio/Video: Playback | Media |

The team column is an explicit application rule. It is not a claim about Mozilla's organisational structure or a learned team-assignment label.

## Submission-time feature control

The model input is the **original submitted title only**. Change histories were retrieved in bounded batches and summary changes reversed. Across the 5,000 downloaded issues, **774 summary edits** were reversed. All 5,000 issues had retrievable histories.

The machine-readable preparation audit reports **657** reversed edits among the **4,351 retained** issues. That is a different denominator from the 774 edits across the full downloaded cohort, not a conflicting measurement. The manifest's `original_title_sha256` hashes the reconstructed title after email/URL replacement and whitespace cleaning.

Current category is a retrospective target, not a model feature. Current assignee, component field, status, resolution, later comments, and timestamps are not predictive inputs. The description field is collected by the application for human support work but is not used by this first classifier.

The downloader requests no creator/assignee details. History actors are received transiently by the public endpoint but are not retained. Email addresses and URLs in titles are replaced with placeholders. Public release packaging excludes raw histories and source title text.

## Deduplication and splits

- Excluded 75 titles with fewer than three whitespace-separated words.
- Connected known duplicate links, normalized exact titles, and near-duplicate title neighbors.
- Near duplicates use character n-grams and cosine similarity of at least 0.92, checking the top six neighbors.
- Removed all 58 rows in duplicate groups with conflicting category labels.
- Retained the earliest representative of each remaining group; removed 516 additional group members.
- Remaining benchmark: **4,351 issues**.

| Category | Train: 2021–2022 | Validation: 2023 | Test: 2024 |
| --- | ---: | ---: | ---: |
| Audio/Video: Playback | 433 | 217 | 217 |
| Graphics | 469 | 223 | 230 |
| JavaScript Engine | 452 | 207 | 197 |
| Layout | 436 | 204 | 212 |
| Networking | 402 | 228 | 224 |
| **Total** | **2,192** | **1,079** | **1,080** |

Duplicate checks use the entire collected cohort to prevent related titles crossing the chronological boundary. Model vocabulary and parameters are fit using training data only. Hyperparameters and the suggestion threshold are selected on validation data only. Test results were recomputed while checking inference/report consistency; no model settings were chosen from test results.

## Limitations that matter

The sample favours early issue IDs in each category-year and forces similar class counts. Reported accuracy, suggestion coverage, and precision do not estimate a real service desk's future rates. Some duplicate families may remain. Component labels reflect later triage and may contain error. The title-only decision trades predictive detail for a clearer feature-history audit. The model cannot claim coverage for all IT requests or every Mozilla component.

Synthetic application histories are separate. They demonstrate workflow and SQL calculations; they do not prove real service improvements or contribute to model metrics.

Machine-readable evidence: `artifacts/data_audit.json`, `artifacts/cohort_manifest.csv`, and `artifacts/model_report.json`.

## Independent release check

The retained source file's SHA-256 was `8872f1fcc74b134ca01e258119514726f38667b9e059aa343198cdae1607a58e`. Re-running preparation reproduced the recorded exclusions and every manifest ID and title hash. A separately fitted training-only vectorizer reproduced the 3,992-feature vocabulary, IDF weights, and all three packaged feature matrices exactly. These checks validate the retained snapshot and implementation; they do not establish that every possible duplicate family was found or that later source downloads will be identical.

## Learning exercise

Explain why an 87 MB dataset can still be too small for training. Then inspect the split table and explain why 2024 examples must not guide hyperparameter selection.
