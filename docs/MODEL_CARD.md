# CinePredict AI model card

## Intended use and outputs

CinePredict estimates nominal lifetime India net across all theatrical language versions in INR crore. Each optional secondary target requires its own admissible labels, trained artifact and held-out evaluation. Research and educational users should inspect the error, missing inputs, available neighbors, cutoff and market sample size before interpreting any individual result. The included 60-film pilot uses actual dated releases and reported collections. The eight-film test is exploratory; its ₹189.43 crore mean absolute error limits practical accuracy. A demo experiment measures the software on fictional fixtures only.

## Experiment protocol

Each sample simulates a prediction seven days before its theatrical release by default. The feature builder sees dated evidence and outcomes available by that cutoff. The dataset as-of date limits eligible outcomes. All films with the same prediction date enter the same time block. A minimum of 32 distinct eligible prediction dates is a software guardrail. The size needed for useful research depends on coverage, label latency and market diversity.

For the pilot, the experiment fixes the original calendar boundaries while extending the corpus: validation starts on 2019-01-18 and 2022-07-15, calibration on 2024-03-15, and testing on 2025-01-10. This keeps reporting-lag eligibility and the test period comparable across versions. The table describes the default for new corpora when explicit splits are omitted.

| Distinct cutoffs in temporal order | Role |
| --- | --- |
| First 40% | First training window |
| 40–55% and 55–70% | Two rolling-origin validation windows |
| 70–85% | Calibration |
| Final 15% | Held-out test |

Every validation fit uses only earlier examples with a reported outcome by the fold start. Validation outcomes must be known by the start of calibration before they can influence model selection. The lowest pooled validation MAE wins, with ties resolved in candidate order. The selected specification is fitted once on pre-calibration examples whose outcomes were reported by calibration start. Calibration residuals require outcomes reported by test start. As late reports become available, some films may supply test labels while remaining ineligible as training labels at previous boundaries.

The persisted estimator is exactly the estimator used on the untouched test interval. Retraining after calibration would invalidate this interval. The deployment guard rejects prediction dates earlier than the artifact as-of date to avoid historical replay using a later experiment.

## Representations and ablations

* Global training median; similarity-weighted median of previously reported lifetime India net, falling back to the training median without neighbors.
* Ridge with scaled numerical and one-hot categorical features, seeded random forest, and seeded CatBoost with native categorical features. Each competes under a raw and log1p target transform. Negative predictions are floored at zero.
* Each learned model competes under metadata, metadata plus similarity, metadata plus sentiment, and all features. Features and date folds stay fixed across comparisons. No ablation benefit can be inferred when the corresponding evidence is absent or the evaluation sample is too small.

Use the report's validation comparisons, selected configuration and held-out metrics to answer the research question. Similarity and sentiment are predictive associations. A feature ablation or input edit provides no causal effect estimate.

## Intervals, slices and explanations

The two-sided interval uses the absolute-error residual of rank ceil(0.8 × (n + 1)) in the held-out calibration period. At least four reported calibration outcomes are needed. The lower bound is floored at zero. Report nominal coverage, observed test coverage, sample count and radius together. Distribution shift across years, markets and large releases can violate the exchangeability assumption behind conformal coverage.

Test metrics include MAE, RMSE, median absolute error, RMSLE and WAPE (an error ratio, null for zero total actual revenue). Validation selects on MAE; the test set does not select the model. Slice results include original language and lower/upper budget quartiles. Earnings slices use the lower quartile and 90th percentile of training labels as operational definitions of low grossers and blockbusters. Each slice includes a count; error estimates are suppressed below five films. This threshold is illustrative and does not establish statistical power.

Explanations identify their scale. CatBoost supplies per-film native SHAP values in model-output units, log1p crore when trained in log space. Ridge gives signed contributions relative to centered training inputs. Random forest displays global impurity importance, which can favor continuous variables. The baselines expose the actual median used.

## Reproducibility and limits

Every artifact bundles the historical inputs, pipeline, corpus digest, seed, package versions, dated folds, candidate scores and model version. Only load trusted locally generated Joblib files. Keep artifact access restricted because its history can include permitted audience text. Preserve the same embedding model revision and evidence-processing configuration when deploying. Nominal revenue reflects inflation, competition and market growth. An unseen language, missing lower-performing titles or changed distribution agreements can produce unreliable forecasts. Published row counts, errors and intervals apply only to the specified data mode, target and dated artifact.

The report also includes a controlled held-out ablation table. Its learned algorithm and target transform come from rolling validation; all four feature groups use the same earlier fit data and test films. MAE change is measured relative to metadata only in INR crore. This table is descriptive and never changes the selected model. Ties in model selection use numerical tolerance to avoid choosing extra features for floating-point differences.

A loaded artifact must match the corpus digest, embedding fingerprint, retrieval weights, and feature/NLP source signatures. Training freezes the bundle to evidence available by its as-of date. A deployment may supply updated, mode-checked history for newer predictions; all matched evidence still must pass the individual cutoff. The evaluation command always uses the frozen bundle.
