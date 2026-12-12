# Benchmark data audit

The [Bugzilla query](../scripts/download_data.py) selected the first 250 issue IDs in each of five Core components for each year from 2021 to 2024. This gave **5,000 issues**. The sample favours earlier IDs and balances component counts by design.

| Mozilla Core component | Fictional application team |
| --- | --- |
| Layout | Rendering |
| Graphics | Rendering |
| Networking | Connectivity |
| JavaScript Engine | Runtime |
| Audio/Video: Playback | Media |

The application maps labels to fictional teams. Mozilla contributors supplied the issue reports and component labels.

## Recovering submission-time titles

All 5,000 issues had available histories. Reversing 774 summary edits reconstructed the titles as filed. Of those edits, 657 belonged to issues retained for modelling. The cleaning step replaces email addresses and URLs and normalizes whitespace before hashing.

Only the original title enters the model. Component labels come from later triage. Descriptions, assignments, comments, dates and resolution data are excluded from the features.

## Duplicate controls

The [preparation script](../scripts/audit_data.py) groups linked duplicates, matching normalized titles and similar titles. It checks the six nearest neighbours using character n-gram cosine similarity with a threshold of 0.92. This method can miss paraphrases or merge distinct reports.

| Step | Removed | Remaining |
| --- | ---: | ---: |
| Exclude titles under three whitespace-separated words | 75 | 4,925 |
| Exclude groups with conflicting labels | 58 | 4,867 |
| Keep the earliest issue in each remaining group | 516 | 4,351 |

## Chronological split

| Category | Train 2021–2022 | Validation 2023 | Test 2024 |
| --- | ---: | ---: | ---: |
| Audio/Video: Playback | 433 | 217 | 217 |
| Graphics | 469 | 223 | 230 |
| JavaScript Engine | 452 | 207 | 197 |
| Layout | 436 | 204 | 212 |
| Networking | 402 | 228 | 224 |
| **Total** | **2,192** | **1,079** | **1,080** |

The [cohort manifest](../artifacts/cohort_manifest.csv) records IDs, dates, labels and cleaned-title hashes. The [audit results](../artifacts/data_audit.json) record exclusions. See the [model card](MODEL_CARD.md) for evaluation and [source notes](SOURCE_NOTES.md) for reuse limits.
