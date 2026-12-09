# Model card: original-title component classifier

## Intended use

Assist a person reviewing software issue tickets by suggesting one of five supported component categories. Category suggestions map to fictional teams through application rules. The model does not resolve issues, diagnose root cause, predict urgency, or replace a reviewer.

Input: the original submitted **title**. The application description is deliberately excluded from this first model. Training labels are the retrospective component assignments of public Mozilla Core issues.

## Method

- Training: 2,192 deduplicated issues created in 2021–2022.
- Validation: 1,079 issues created in 2023.
- Final test: 1,080 issues created in 2024.
- Features: word TF-IDF with unigrams/bigrams, minimum document frequency 2, at most 20,000 features; fit on training titles only.
- Model: logistic regression, comparing regularisation settings C=0.5 and C=2.0 on validation macro-F1. C=2.0 selected.
- Baselines: fixed keyword rules and training-majority classification.
- Submission-time histories, duplicate controls, and sampling limits are described in `DATA_AUDIT.md`.

## Held-out test results

| Measure | Result |
| --- | ---: |
| All-ticket classification accuracy | 67.78% |
| Macro-F1 | 0.6827 |
| Keyword baseline accuracy | 51.48% |
| Keyword baseline macro-F1 | 0.5365 |
| Majority baseline accuracy | 21.30% |
| Suggestions passing review policy | 699 / 1,080 (64.72%) |
| Correctness among those suggestions | 83.55% |
| Tickets routed to explicit low-confidence review | 35.28% |

All suggestions remain subject to a person confirming or changing them. The 83.55% figure applies only to the accepted subset in this curated benchmark; it is not overall accuracy, a production guarantee, or an operational savings claim.

| Category | Precision | Recall | F1 | Test examples |
| --- | ---: | ---: | ---: | ---: |
| Audio/Video: Playback | 0.698 | 0.659 | 0.678 | 217 |
| Graphics | 0.522 | 0.713 | 0.603 | 230 |
| JavaScript Engine | 0.673 | 0.711 | 0.691 | 197 |
| Layout | 0.873 | 0.778 | 0.823 | 212 |
| Networking | 0.732 | 0.536 | 0.619 | 224 |

Graphics has relatively low precision; Networking has relatively low recall. These weaknesses are useful error-analysis priorities and reasons to retain human review.

## Suggestion policy and failures

Select the threshold with the highest validation coverage among tested thresholds with at least 50 suggestions and at least 80% validation correctness. The chosen score threshold is **0.40**. This is an evaluation policy, not a claim that a score of 0.40 means an exact 40% real-world probability.

The runtime also requires at least three word tokens and at least two nonzero TF-IDF features. Evaluation coverage and correctness use these same gates. Unfamiliar or low-score titles receive manual review. These simple gates are not a proven detector for every out-of-domain request. A missing or corrupt trusted model produces `unavailable`; ticket creation still works.

The artifact is loaded only from the trusted local project path (or the developer-selected `SUPPORTDESK_ARTIFACTS` directory). Never load a user-uploaded joblib/pickle file: these formats may execute code. Runtime readiness checks the bundle, its labels and threshold, a prediction probe, and agreement with the report's version, categories and threshold. An existing but corrupt or mismatched artifact is reported as unavailable, while the historical evaluation remains separately identified.

## Reproduction

From the project folder, after installing dependencies:

```bash
python scripts/reproduce_evaluation.py
python scripts/reproduce_evaluation.py --retrain
```

Both commands check manifest ID/title-hash uniqueness, chronological splits, feature dimensions, validation-selected review threshold, all model metrics, per-class results, confusion matrix, majority baseline, and row-level prediction alignment. The second command additionally refits each logistic-regression candidate from the frozen training/validation numeric matrices and verifies its validation results before selection. It reproduces the **classifier stage offline**. It does not independently recreate acquisition, text reconstruction, deduplication, vectorizer fitting, or the keyword baseline; those need the source-text pipeline.

To rerun acquisition and preparation separately:

```bash
python scripts/download_data.py
python scripts/train_model.py
```

That contacts the public source. Later triage changes can alter the selected cohort or its labels. The distributed manifest records IDs, calendar splits, title hashes, and labels for the original benchmark; hashes identify the snapshot but do not freeze a changing website.

History reconstruction caches are keyed by the search snapshot, including category and summary, rather than by issue IDs alone. A changed source label or title therefore invalidates the associated cache. The source download remains bounded, and a new download is not guaranteed to reproduce a historical website snapshot.

## Release audit evidence

On 9 December 2026, the retained source snapshot was independently reprocessed without overwriting the trained model. All 4,351 prepared IDs and cleaned-title hashes matched the manifest; the deduplication audit matched exactly. A fresh vectorizer fitted only to the 2,192 training titles reproduced the saved 3,992-feature vocabulary and IDF weights. Its train, validation and test transformations matched every frozen feature matrix exactly. The keyword baseline was separately recomputed from retained test text and matched all reported baseline metrics. That source snapshot is deliberately excluded from the public package; the offline command above verifies the stages supported by the included numeric evidence.

The packaged model was trained with Python 3.12 and scikit-learn 1.8.0. Use the project's pinned requirements. The JSON report contains full values, hyperparameter trials, threshold trials, confusion matrix, and referenced errors.

## Interpretation exercise

Explain the difference between 67.78% all-ticket accuracy and 83.55% correctness among 64.72% of cases. Why does the latter not mean the entire system is 83.55% accurate?
