import csv
from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, func
from cine import schema_v1 as t, db, experiment, features
from cine.api import app
from cine.ingest import import_bundle
from scripts.make_demo import generate


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + str(tmp_path / "test.db"))
    monkeypatch.setenv("DATA_MODE", "demo")
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path / "models"))
    t.metadata.create_all(db.engine(db.db_url()))
    directory = tmp_path / "csv"
    generate(directory, 80)
    return directory


def ingest(directory):
    with db.session_factory() as s:
        return import_bundle(s, directory)


def change(directory, file, key, value):
    path = directory / (file + ".csv")
    with path.open() as f:
        rows = list(csv.DictReader(f))
    rows[-1][key] = value
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


@pytest.mark.parametrize(
    "field,value",
    [
        ("basis", "gross"),
        ("scope", "Hindi"),
        ("currency", "USD"),
        ("reported_on", "2001-01-01"),
        ("value", "NaN"),
    ],
)
def test_invalid_report_is_atomic(workspace, field, value):
    change(workspace, "collections", field, value)
    with pytest.raises(ValueError):
        ingest(workspace)
    with db.session_factory() as s:
        assert s.scalar(select(func.count()).select_from(t.movies)) == 0


def test_immutable_identity_and_mode(workspace, monkeypatch):
    assert ingest(workspace)["movies"] == 80
    assert not any(ingest(workspace).values())
    change(workspace, "movies", "movie_id", "different-dub-id")
    with pytest.raises(ValueError):
        ingest(workspace)
    monkeypatch.setenv("DATA_MODE", "verified")
    with db.session_factory() as s, pytest.raises(ValueError):
        db.load_history(s)


def test_asof_and_missing(workspace):
    ingest(workspace)
    with db.session_factory() as s:
        h = db.load_history(s)
    target = h[7]
    assert (
        features.snapshot_at(target, target["release_date"] - timedelta(days=31))
        is None
    )
    cut = target["release_date"] - timedelta(days=7)
    x, neighbors, _ = features.build(features.snapshot_at(target, cut), h, cut)
    assert x["budget"] is None and x["budget_missing"] == 1
    assert all(
        features.label_at(next(f for f in h if f["movie_id"] == n["movie_id"]), cut)
        == n["revenue"]
        for n in neighbors
    )
    assert target["movie_id"] not in {n["movie_id"] for n in neighbors}


def test_api_flow(workspace, monkeypatch):
    ingest(workspace)
    with db.session_factory() as s:
        h = db.load_history(s)
    from os import environ
    from pathlib import Path

    api = TestClient(app)
    body = dict(
        title="Prospective film",
        original_language="ta",
        prediction_date="2025-12-01",
        release_date="2025-12-10",
    )
    assert api.post("/api/predict", json=body).status_code == 503
    artifact = experiment.train(
        h, as_of=date(2024, 1, 1), data_mode="demo", candidates=["ridge"]
    )
    experiment.save(
        artifact, Path(environ["ARTIFACT_DIR"]) / "lifetime_india_net.joblib"
    )
    output = api.post("/api/predict", json=body)
    assert output.status_code == 200, output.text
    r = output.json()
    assert r["lower"] <= r["prediction"] <= r["upper"] and r["data_mode"] == "demo"
    assert r["target"] == "lifetime_india_net" and len(r["neighbors"]) == 8
    assert (
        api.post(
            "/api/predict", json=dict(body, prediction_date=body["release_date"])
        ).status_code
        == 422
    )
    assert (
        api.post(
            "/api/predict", json=dict(body, original_language="invalid")
        ).status_code
        == 422
    )
    rows = api.get("/api/movies/search?language=te").json()
    assert rows and all(f["original_language"] == "te" for f in rows)
    assert api.get("/api/overview").json()["total"] == 80


def test_current_india_day_is_valid():
    from cine.contracts import PredictionInput
    from cine.service import today

    body = PredictionInput(
        title="Upcoming",
        original_language="hi",
        prediction_date=today(),
        release_date=today() + timedelta(days=7),
    )
    assert body.prediction_date == today()
