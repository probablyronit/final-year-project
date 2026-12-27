"""Isolated synthetic fixtures for chronological selection and artifact semantics."""
from datetime import date, timedelta
import numpy as np
import pytest

from cine import experiment as exp


@pytest.fixture
def timeline(monkeypatch):
    start = date(2016, 1, 1)
    films = []
    for i in range(64):
        release = start + timedelta(days=14 * i)
        films.append({
            "movie_id": f"fixture-{i}", "title": f"Fixture {i}", "original_language": ["hi", "te"][i % 2],
            "release_date": release, "reported_on": release + timedelta(days=30),
            "budget": (i + 1) * 1.1, "value": (i + 1) * 2.0,
        })
    monkeypatch.setattr(exp.features, "snapshot_at", lambda f, d: f)
    monkeypatch.setattr(exp.features, "label_at", lambda f, d, t: f["value"] if f["reported_on"] <= d else None)
    def build(f, history, cutoff):
        known = [h["value"] for h in history if h["reported_on"] <= cutoff and h["movie_id"] != f["movie_id"]]
        return ({"budget": f["budget"], "language": f["original_language"],
                 "sim_weighted_median": float(np.median(known)) if known else None,
                 "nlp_sample_size": 0, "nlp_sentiment": None}, [], {})
    monkeypatch.setattr(exp.features, "build", build)
    return films, films[-1]["reported_on"]


def test_finite_sample_interval_and_metric_edges():
    assert exp.conformal_radius([4, 1, 3, 2]) == 4
    with pytest.raises(ValueError, match="Insufficient"):
        exp.conformal_radius([1, 2, 3])
    assert exp.metrics([0, 0], [0, 0])["wape"] is None


def test_categorical_and_missing_features_ablate_consistently():
    row = {"budget": None, "language": "ta", "sim_value": 10, "nlp_value": 12}
    assert exp.clean(row, "metadata") == {"budget__missing": 1, "language": "ta"}
    assert "nlp_value" not in exp.clean(row, "metadata_similarity")
    assert "sim_value" not in exp.clean(row, "metadata_sentiment")
    assert "sim_value" in exp.clean(row, "combined")


def test_unreported_outcomes_purged_even_from_earlier_movies(timeline):
    films, as_of = timeline
    examples = exp.observations(films, as_of, "lifetime_india_net", 7)
    boundary = examples[20].cutoff
    rows, y = exp.cohort(examples, None, boundary, boundary, "lifetime_india_net")
    assert len(rows) < 20
    assert len(rows) == len(y)
    assert all(e.cutoff < boundary and e.film["reported_on"] <= boundary for e in rows)


def test_artifact_roundtrip_replay_and_temporal_guard(timeline, tmp_path):
    films, as_of = timeline
    art = exp.train(films, as_of=as_of, data_mode="demo", candidates=["median", "weighted_median", "ridge"])
    assert len(art["report"]["comparisons"]) == 10
    assert art["report"]["counts"]["test"] > 0
    path = tmp_path / "selected.joblib"
    exp.save(art, path)
    with pytest.raises(ValueError, match="modes differ"):
        exp.load(path, "verified")
    saved = exp.load(path, "demo")
    assert exp.evaluate(saved) == saved["report"]["test"]
    movie = {**films[-1], "movie_id": "future", "release_date": as_of + timedelta(days=20), "budget": None}
    result = exp.forecast(saved, movie, as_of)
    assert 0 <= result["lower"] <= result["prediction"] <= result["upper"]
    assert result["features"] and result["data_mode"] == "demo"
    with pytest.raises(ValueError, match="as-of"):
        exp.forecast(saved, movie, as_of - timedelta(days=1))
    saved["history"][0]["value"] = 123
    exp.save(saved, path)
    with pytest.raises(ValueError, match="manifest"):
        exp.load(path)


@pytest.mark.parametrize("model", ["ridge", "random_forest", "catboost"])
def test_learned_estimator_handles_missing_and_unseen_language(model):
    if model == "catboost":
        pytest.importorskip("catboost")
    rows = [{"language": "te" if i % 2 else "hi", "budget": None if i == 0 else float(i)} for i in range(20)]
    fitted = exp.Estimator(model, "metadata", "log1p").fit(rows, np.arange(20))
    unseen = {"language": "ml", "budget": None}
    assert np.isfinite(fitted.predict([unseen])[0])
    assert fitted.explain(unseen)


def test_weighted_median_fallback_and_zero():
    fitted = exp.Estimator("weighted_median", "metadata_similarity", "identity").fit([{}, {}], [1, 3])
    assert fitted.predict([{}, {"sim_weighted_median": 0}, {"sim_weighted_median": 9}]).tolist() == [2, 0, 9]


def test_postponing_already_released_identity_rejected(timeline):
    films, as_of = timeline
    art = exp.train(films, as_of=as_of, data_mode="demo", candidates=["median"])
    changed = {**films[0], "release_date": as_of + timedelta(days=60)}
    with pytest.raises(ValueError, match="already opened"):
        exp.forecast(art, changed, as_of, history=films)


def test_freeze_excludes_future_evidence():
    cutoff = date(2020, 2, 1)
    film = {"movie_id": "fixture", "snapshots": [{"available_on": cutoff}],
            "collections": [{"reported_on": cutoff + timedelta(days=1)}]}
    assert exp.freeze([film], cutoff)[0]["collections"] == []
    assert len(film["collections"]) == 1
