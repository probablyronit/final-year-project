"""As-of features, purged chronological selection and split-conformal inference."""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from importlib.metadata import version
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import features

SEED = 137
CONFIGURATIONS = ("metadata", "metadata_similarity", "metadata_sentiment", "combined")
MODELS = ("median", "weighted_median", "ridge", "random_forest", "catboost")
COVERAGE = 0.80
FORMAT = 1


def data_digest(data) -> str:
    encoded = json.dumps(data, sort_keys=True, default=str, allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def feature_signature():
    return {
        "embedding": features.embedding_fingerprint(features.text_backend()),
        "similarity_weights": dict(features.WEIGHTS),
        "source": {
            name: hashlib.sha256(
                Path(__file__).with_name(name).read_bytes()
            ).hexdigest()
            for name in ("features.py", "audience.py", "nlp.py")
        },
    }


def freeze(history, as_of):
    """Retain only evidence public by the declared experiment date."""
    fields = {
        "snapshots": "available_on",
        "collections": "reported_on",
        "comments": "available_at",
        "engagement": "observed_on",
    }
    result = []
    for film in history:
        copied = dict(film)
        for field, when in fields.items():
            if field in film:
                eligible = []
                for record in film[field]:
                    timestamp = record[when]
                    available = (
                        timestamp.astimezone(features.IST).date()
                        if hasattr(timestamp, "astimezone")
                        else timestamp
                    )
                    if available <= as_of:
                        eligible.append(dict(record))
                copied[field] = eligible
        if (
            "snapshots" not in copied
            or copied["snapshots"]
            or copied.get("collections")
        ):
            result.append(copied)
    return sorted(result, key=lambda f: f["movie_id"])


def metrics(observed, estimated) -> dict:
    y = np.asarray(observed, dtype=float)
    pred = np.asarray(estimated, dtype=float)
    if not len(y) or pred.shape != y.shape:
        raise ValueError(
            "Metrics require matched, nonempty observations and predictions."
        )
    err = np.abs(y - pred)
    return {
        "n": len(y),
        "mae": float(err.mean()),
        "rmse": float(np.sqrt(np.mean(err**2))),
        "median_absolute_error": float(np.median(err)),
        "rmsle": float(np.sqrt(np.mean((np.log1p(pred) - np.log1p(y)) ** 2))),
        "wape": float(err.sum() / y.sum()) if y.sum() > 0 else None,
    }


def conformal_radius(residuals, coverage=COVERAGE) -> float:
    """Conservative finite-sample absolute-error order statistic."""
    if not 0 < coverage < 1:
        raise ValueError("Coverage must lie between zero and one.")
    errors = np.sort(np.asarray(residuals, dtype=float))
    rank = math.ceil((len(errors) + 1) * coverage)
    if not len(errors) or rank > len(errors):
        raise ValueError("Insufficient calibration observations for this interval.")
    return float(errors[rank - 1])


def included(name, configuration):
    if name.startswith("sim_"):
        return configuration in ("metadata_similarity", "combined")
    if name.startswith("nlp_"):
        return configuration in ("metadata_sentiment", "combined")
    return True


def clean(row, configuration):
    """Preserve absent numeric values with explicit indicators in all estimators."""
    result = {}
    for key, value in row.items():
        if not included(key, configuration):
            continue
        if value is None or (
            isinstance(value, (float, np.floating)) and np.isnan(value)
        ):
            result[key + "__missing"] = 1.0
        elif isinstance(value, (str, bool, int, float, np.number)):
            result[key] = value if isinstance(value, str) else float(value)
        else:
            raise ValueError(f"Feature {key} must be a number, string or null.")
    return result


@dataclass
class Example:
    film: dict
    cutoff: date
    row: dict

    def label(self, as_of, target):
        return features.label_at(self.film, as_of, target)


class Estimator:
    """Small persisted adapter with identical transformations at fit and inference."""

    def __init__(self, model, configuration, transform):
        self.model = model
        self.configuration = configuration
        self.transform = transform

    def fit(self, rows, labels):
        y = np.asarray(labels, dtype=float)
        self.median = float(np.median(y))
        if self.model in ("median", "weighted_median"):
            return self
        records = [clean(row, self.configuration) for row in rows]
        target = np.log1p(y) if self.transform == "log1p" else y
        if self.model == "catboost":
            from catboost import CatBoostRegressor

            self.columns = sorted({key for row in records for key in row})
            self.categoricals = {
                key
                for row in records
                for key, value in row.items()
                if isinstance(value, str)
            }
            self.regressor = CatBoostRegressor(
                iterations=100,
                depth=4,
                learning_rate=0.055,
                random_seed=SEED,
                verbose=False,
                allow_writing_files=False,
                thread_count=1,
            )
            self.regressor.fit(
                self._frame(records), target, cat_features=sorted(self.categoricals)
            )
        else:
            regression = (
                make_pipeline(StandardScaler(), Ridge(alpha=10))
                if self.model == "ridge"
                else RandomForestRegressor(
                    n_estimators=80,
                    min_samples_leaf=2,
                    max_features=0.8,
                    random_state=SEED,
                    n_jobs=1,
                )
            )
            self.vectorizer = DictVectorizer(sparse=False)
            self.regressor = regression.fit(
                self.vectorizer.fit_transform(records), target
            )
        return self

    def _frame(self, records):
        frame = pd.DataFrame(records).reindex(columns=self.columns)
        for col in self.categoricals:
            frame[col] = frame[col].fillna("(missing)").astype(str)
        return frame

    def predict(self, rows):
        if self.model == "median":
            return np.full(len(rows), self.median)
        if self.model == "weighted_median":
            return np.array(
                [
                    self.median
                    if r.get("sim_weighted_median") is None
                    else r["sim_weighted_median"]
                    for r in rows
                ]
            )
        records = [clean(row, self.configuration) for row in rows]
        x = (
            self._frame(records)
            if self.model == "catboost"
            else self.vectorizer.transform(records)
        )
        raw = self.regressor.predict(x)
        pred = np.expm1(raw) if self.transform == "log1p" else raw
        if not np.all(np.isfinite(pred)):
            raise ValueError("Nonfinite model output.")
        return np.clip(pred, 0, None)

    def explain(self, row):
        if self.model == "median":
            return [
                {
                    "feature": "Training cohort median",
                    "importance": self.median,
                    "kind": "baseline_inr_crore",
                }
            ]
        if self.model == "weighted_median":
            return [
                {
                    "feature": "Comparable weighted median"
                    if row.get("sim_weighted_median") is not None
                    else "Fallback training cohort median",
                    "importance": float(self.predict([row])[0]),
                    "kind": "baseline_inr_crore",
                }
            ]
        records = [clean(row, self.configuration)]
        if self.model == "catboost":
            from catboost import Pool

            x = Pool(self._frame(records), cat_features=sorted(self.categoricals))
            contributions = self.regressor.get_feature_importance(
                x, type="ShapValues", thread_count=1
            )[0]
            pairs = zip(self.columns, contributions[:-1])
            kind = f"local_shap_{self.transform}"
        elif self.model == "ridge":
            scaler, ridge = self.regressor.steps[0][1], self.regressor.steps[-1][1]
            values = (
                scaler.transform(self.vectorizer.transform(records))[0] * ridge.coef_
            )
            pairs = zip(self.vectorizer.get_feature_names_out(), values)
            kind = f"local_linear_{self.transform}"
        else:
            pairs = zip(
                self.vectorizer.get_feature_names_out(),
                self.regressor.feature_importances_,
            )
            kind = "global_impurity_importance"
        ordered = sorted(pairs, key=lambda pair: abs(pair[1]), reverse=True)
        return [
            {"feature": key, "importance": float(value), "kind": kind}
            for key, value in ordered[:8]
        ]


def observations(history, as_of, target, lead_days):
    examples = []
    for film in history:
        cutoff = film["release_date"] - timedelta(days=lead_days)
        if cutoff >= as_of or features.label_at(film, as_of, target) is None:
            continue
        snapshot = features.snapshot_at(film, cutoff)
        if snapshot is None:
            continue
        row, _, _ = features.build(snapshot, history, cutoff)
        examples.append(Example(film, cutoff, row))
    return sorted(examples, key=lambda e: (e.cutoff, e.film["movie_id"]))


def cohort(examples, start, stop, known_by, target):
    selected, labels = [], []
    for example in examples:
        if (start is None or example.cutoff >= start) and (
            stop is None or example.cutoff < stop
        ):
            value = example.label(known_by, target)
            if value is not None:
                selected.append(example)
                labels.append(value)
    return selected, np.array(labels)


def _candidates(models, target):
    for model in models:
        if model == "weighted_median" and target != "lifetime_india_net":
            continue
        if model in ("median", "weighted_median"):
            yield (
                model,
                ("metadata" if model == "median" else "metadata_similarity"),
                "identity",
            )
        else:
            for configuration in CONFIGURATIONS:
                for transform in ("identity", "log1p"):
                    yield model, configuration, transform


def slices(test, y, pred, fit, fit_y):
    cuts = {
        "low_collection": float(np.quantile(fit_y, 0.25)),
        "high_collection": float(np.quantile(fit_y, 0.90)),
    }
    budgets = [e.row.get("budget") for e in fit if e.row.get("budget") is not None]
    if budgets:
        cuts["low_budget"], cuts["high_budget"] = [
            float(n) for n in np.quantile(budgets, [0.25, 0.75])
        ]
    groups = {
        "low_grossing": y <= cuts["low_collection"],
        "blockbuster": y >= cuts["high_collection"],
    }
    if budgets:
        test_budgets = np.array(
            [
                e.row.get("budget") if e.row.get("budget") is not None else np.nan
                for e in test
            ]
        )
        groups.update(
            small_budget=test_budgets <= cuts["low_budget"],
            large_budget=test_budgets >= cuts["high_budget"],
        )
    languages = np.array([e.film["original_language"] for e in test])
    groups.update(
        {str(language): languages == language for language in sorted(set(languages))}
    )
    return cuts, {
        name: {
            "n": int(mask.sum()),
            "metrics": metrics(y[mask], pred[mask]) if mask.sum() >= 5 else None,
        }
        for name, mask in groups.items()
    }


def train(
    history,
    *,
    as_of: date,
    data_mode: str,
    target="lifetime_india_net",
    candidates=None,
    lead_days=7,
    split_dates=None,
):
    if data_mode not in {"demo", "verified"} or not 1 <= lead_days <= 365:
        raise ValueError(
            "A valid data mode and positive prerelease horizon are required."
        )
    if target not in {
        "lifetime_india_net",
        "opening_day_india_net",
        "opening_weekend_india_net",
        "worldwide_gross",
    }:
        raise ValueError("Unsupported forecast target.")
    models = tuple(candidates) if candidates is not None else MODELS
    if not models or set(models) - set(MODELS):
        raise ValueError("Unknown candidate or empty candidate list.")
    unavailable = []
    if "catboost" in models:
        try:
            import catboost  # noqa: F401
        except ImportError:
            unavailable.append("catboost")
            models = tuple(m for m in models if m != "catboost")

    history = freeze(history, as_of)
    examples = observations(history, as_of, target, lead_days)
    dates = sorted({e.cutoff for e in examples})
    if len(dates) < 32:
        raise ValueError(
            f"Found {len(dates)} eligible distinct prediction dates; 32 are required for temporal splits."
        )
    boundaries = (
        split_dates
        if split_dates is not None
        else [dates[int(len(dates) * p)] for p in (0.4, 0.55, 0.7, 0.85)]
    )
    if (
        len(boundaries) != 4
        or list(boundaries) != sorted(set(boundaries))
        or boundaries[-1] >= as_of
    ):
        raise ValueError(
            "Require four increasing chronological boundaries before the experiment date."
        )
    first, second, calibration, test_start = boundaries
    folds = []
    for start, stop in ((first, second), (second, calibration)):
        training, train_y = cohort(examples, None, start, start, target)
        validation, val_y = cohort(examples, start, stop, calibration, target)
        if len(training) < 5 or not len(validation):
            raise ValueError(
                "Insufficient reported labels for purged rolling validation."
            )
        folds.append(
            ([e.row for e in training], train_y, [e.row for e in validation], val_y)
        )

    comparisons = []
    for model, configuration, transform in _candidates(models, target):
        predictions = []
        fold_stats = []
        for training, train_y, validation, val_y in folds:
            estimator = Estimator(model, configuration, transform).fit(
                training, train_y
            )
            fold_prediction = estimator.predict(validation)
            predictions.extend(fold_prediction)
            fold_stats.append(metrics(val_y, fold_prediction))
        comparisons.append(
            {
                "model": model,
                "configuration": configuration,
                "transform": transform,
                "validation": metrics(
                    np.concatenate([fold[3] for fold in folds]), predictions
                ),
                "folds": fold_stats,
            }
        )
    if not comparisons:
        raise ValueError("No available model candidate for this target.")
    best_mae = min(c["validation"]["mae"] for c in comparisons)
    winner = next(
        c
        for c in comparisons
        if np.isclose(c["validation"]["mae"], best_mae, atol=1e-10, rtol=1e-12)
    )
    fit, fit_y = cohort(examples, None, calibration, calibration, target)
    cal, cal_y = cohort(examples, calibration, test_start, test_start, target)
    test, test_y = cohort(examples, test_start, None, as_of, target)
    if not len(test):
        raise ValueError("No test outcomes available by the experiment date.")
    estimator = Estimator(winner["model"], winner["configuration"], winner["transform"])
    estimator.fit([e.row for e in fit], fit_y)
    if not len(cal):
        raise ValueError(
            "No calibration outcomes reported by the start of the test period."
        )
    radius = conformal_radius(np.abs(cal_y - estimator.predict([e.row for e in cal])))
    test_pred = estimator.predict([e.row for e in test])
    test_stats = metrics(test_y, test_pred)
    test_stats["interval_coverage"] = float(
        np.mean(np.abs(test_y - test_pred) <= radius)
    )
    thresholds, by_segment = slices(test, test_y, test_pred, fit, fit_y)
    # Fix the learned algorithm and target transform before comparing feature groups.
    learned = [
        c for c in comparisons if c["model"] not in {"median", "weighted_median"}
    ]
    ablations = []
    if learned:
        reference = min(learned, key=lambda c: c["validation"]["mae"])
        test_rows = [e.row for e in test]
        for configuration in CONFIGURATIONS:
            specification = (reference["model"], configuration, reference["transform"])
            if specification == (
                estimator.model,
                estimator.configuration,
                estimator.transform,
            ):
                predicted = test_pred
            else:
                fitted = Estimator(*specification).fit([e.row for e in fit], fit_y)
                predicted = fitted.predict(test_rows)
            stats = metrics(test_y, predicted)
            base_mae = ablations[0]["test"]["mae"] if ablations else stats["mae"]
            ablations.append(
                {
                    "model": reference["model"],
                    "configuration": configuration,
                    "transform": reference["transform"],
                    "test": stats,
                    "mae_change_from_metadata": stats["mae"] - base_mae,
                }
            )
    versions = {
        name: version(name) for name in ("numpy", "scikit-learn", "pandas", "joblib")
    }
    if "catboost" in models:
        versions["catboost"] = version("catboost")
    digest = data_digest(history)
    report = {
        "data_mode": data_mode,
        "target": target,
        "as_of": as_of.isoformat(),
        "lead_days": lead_days,
        "history_digest": digest,
        "feature_signature": feature_signature(),
        "packages": versions,
        "seed": SEED,
        "winner": {k: winner[k] for k in ("model", "configuration", "transform")},
        "counts": {
            "eligible": len(examples),
            "fit": len(fit),
            "calibration": len(cal),
            "test": len(test),
        },
        "dates": {
            k: d.isoformat()
            for k, d in {
                "validation_1": first,
                "validation_2": second,
                "calibration": calibration,
                "test": test_start,
            }.items()
        },
        "comparisons": comparisons,
        "ablations": ablations,
        "test": test_stats,
        "slices": by_segment,
        "slice_thresholds": thresholds,
        "nominal_coverage": COVERAGE,
        "calibration_radius": radius,
        "unavailable_models": unavailable,
        "language_counts": dict(Counter(e.film["original_language"] for e in fit)),
    }
    model_version = f"cine-{data_mode}-{data_digest(report)[:12]}"
    report["model_version"] = model_version
    return {
        "format": FORMAT,
        "model_version": model_version,
        "trained_as_of": as_of.isoformat(),
        "report": report,
        "model": estimator,
        "history": history,
    }


def save(artifact, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as f:
        temporary = Path(f.name)
    try:
        joblib.dump(artifact, temporary, compress=3)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def load(path, expected_mode=None):
    artifact = joblib.load(
        path
    )  # Only trusted, locally trained artifacts are supported.
    if artifact["format"] != FORMAT:
        raise ValueError("Unsupported model artifact format.")
    if expected_mode and artifact["report"]["data_mode"] != expected_mode:
        raise ValueError("Model and dataset modes differ.")
    if artifact["report"].get("feature_signature") != feature_signature():
        raise ValueError(
            "Current feature code, embedding assets or retrieval weights differ from training."
        )
    if data_digest(artifact["history"]) != artifact["report"]["history_digest"]:
        raise ValueError(
            "The bundled historical data differs from the training manifest."
        )
    return artifact


def forecast(artifact, target_movie, cutoff: date, *, history=None):
    if cutoff < date.fromisoformat(artifact["trained_as_of"]):
        raise ValueError("Choose a cutoff on or after the experiment's as-of date.")
    if cutoff >= target_movie["release_date"]:
        raise ValueError("Forecasts require a cutoff before theatrical release.")
    history = artifact["history"] if history is None else history
    for film in history:
        if (
            film["movie_id"] == target_movie["movie_id"]
            and film["release_date"] <= cutoff
        ):
            raise ValueError(
                "This film had already opened by the selected forecast date."
            )
    row, neighbors, sentiment = features.build(target_movie, history, cutoff)
    model = artifact["model"]
    prediction = float(model.predict([row])[0])
    report = artifact["report"]
    radius = report["calibration_radius"]
    return {
        "prediction": prediction,
        "lower": max(0.0, prediction - radius),
        "upper": prediction + radius,
        "model_version": artifact["model_version"],
        **report["winner"],
        "data_mode": report["data_mode"],
        "target": report["target"],
        "nominal_coverage": report["nominal_coverage"],
        "metrics": report["test"],
        "features": model.explain(row),
        "neighbors": neighbors,
        "sentiment": sentiment,
        "trained_as_of": artifact["trained_as_of"],
    }


def evaluate(artifact):
    """Replay the held-out period with the frozen model, observations and history."""
    report = artifact["report"]
    as_of = date.fromisoformat(report["as_of"])
    test_start = date.fromisoformat(report["dates"]["test"])
    examples = observations(
        artifact["history"], as_of, report["target"], report["lead_days"]
    )
    test, labels = cohort(examples, test_start, None, as_of, report["target"])
    predictions = artifact["model"].predict([e.row for e in test])
    result = metrics(labels, predictions)
    result["interval_coverage"] = float(
        np.mean(np.abs(labels - predictions) <= report["calibration_radius"])
    )
    return result
