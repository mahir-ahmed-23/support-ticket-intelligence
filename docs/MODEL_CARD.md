# Category classifier

The model suggests one of five Mozilla Core components from the original issue title. A person confirms the category before a [routing rule](../artifacts/taxonomy.json) assigns a team.

## Held-out performance

Among 1,080 issues filed in 2024, the classifier matched 732 recorded labels. **Overall accuracy was 67.78%**, compared with 51.48% for keyword rules and 21.30% for the most common training label. Macro-F1 was 0.6827 for the classifier and 0.5365 for keyword rules.

| Category | Precision | Recall | F1 | Test examples |
| --- | ---: | ---: | ---: | ---: |
| Audio/Video: Playback | 0.698 | 0.659 | 0.678 | 217 |
| Graphics | 0.522 | 0.713 | 0.603 | 230 |
| JavaScript Engine | 0.673 | 0.711 | 0.691 | 197 |
| Layout | 0.873 | 0.778 | 0.823 | 212 |
| Networking | 0.732 | 0.536 | 0.619 | 224 |

Graphics had the lowest precision. Nearly half its predicted labels were wrong. Networking had the lowest recall, so many networking issues received a different label.

[Evaluation chart](images/model_evaluation.png)

## When to show a suggestion

A title needs at least three word tokens, two nonzero features and a top score of 0.40 or higher. This threshold gave the highest validation coverage among candidates with at least 50 suggestions and 80% correctness. The score ranks categories and has no probability calibration.

| Outcome on 2024 issues | Count |
| --- | ---: |
| Suggested the recorded component | 584 |
| Suggested another component | 115 |
| Withheld a suggestion | 381 |

The policy covered **699 of 1,080 issues (64.72%)**. Among those suggestions, **584 of 699 (83.55%)** matched the recorded component. Unfamiliar titles can still pass the rule. Missing or inconsistent model files trigger manual review without blocking submission.

## Training and scope

The [data audit](DATA_AUDIT.md) documents the chronological split. A TF-IDF vocabulary of word unigrams and bigrams was fitted on the 2,192 training titles, with a minimum document frequency of two. Logistic regression with `C=2.0` scored higher than `C=0.5` on macro-F1 across 1,079 validation issues.

The benchmark deliberately balances five components. Labels reflect later triage decisions. Performance on other software, languages or real help desks remains unmeasured.

## Reproduce the results

```bash
python scripts/reproduce_evaluation.py --retrain
```

This refits both candidates on the frozen feature matrices and checks splits, threshold selection, predictions and metrics against the [model report](../artifacts/model_report.json) and [test rows](../artifacts/test_predictions.csv).

Reconstructing the source text, duplicate groups, vocabulary and keyword baseline requires a fresh download. Run `python scripts/download_data.py` and then `python scripts/train_model.py` in a separate working copy. Training replaces model files. Changes to public issue records can change the sample. See [source terms](SOURCE_NOTES.md) and [model file safety](../SECURITY.md).
