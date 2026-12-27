from collections import Counter, defaultdict
from datetime import date, datetime
import os
from statistics import median
import httpx
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, AwareDatetime
from sqlalchemy.exc import SQLAlchemyError
from . import providers, service, features, nlp
from .contracts import LANGUAGES, PredictionInput, Strict
from .db import session_factory, load_history, mode

app = FastAPI(
    title="CinePredict AI",
    version="1.0",
    description="Point-in-time Indian theatrical forecasts, denominated in nominal INR crore.",
)


class Health(BaseModel):
    status: str
    data_mode: str
    model_ready: bool


class Forecast(BaseModel):
    prediction: float
    lower: float
    upper: float
    model_version: str
    model: str
    configuration: str
    transform: str
    data_mode: str
    target: str
    nominal_coverage: float
    metrics: dict
    features: list[dict]
    neighbors: list[dict]
    sentiment: dict
    trained_as_of: date
    movie: dict
    missing: list[str]
    warnings: list[str]
    secondary: dict


@app.exception_handler(ValueError)
def invalid(_, exc):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(httpx.HTTPError)
def provider_error(_, exc):
    return JSONResponse(
        status_code=502,
        content={"detail": "External provider unavailable. Use manual entry."},
    )


@app.exception_handler(SQLAlchemyError)
def database_error(_, exc):
    return JSONResponse(
        status_code=503,
        content={"detail": "Database unavailable. Check connection and migrations."},
    )


def history():
    with session_factory() as s:
        return load_history(s)


@app.get("/api/health", response_model=Health)
def health():
    history()
    return dict(status="ready", data_mode=mode(), model_ready=bool(service.artifact()))


@app.get("/api/languages")
def languages() -> dict[str, str]:
    return LANGUAGES


@app.get("/api/data/sources")
def sources() -> dict:
    h = history()
    urls = {
        r["source_url"] for f in h for k in ("snapshots", "collections") for r in f[k]
    }
    return dict(
        mode=mode(),
        sources=sorted(urls),
        tmdb=bool(os.getenv("TMDB_READ_TOKEN")),
        youtube=bool(os.getenv("YOUTUBE_API_KEY")),
    )


@app.get("/api/overview")
def overview() -> dict:
    rows = []
    years = defaultdict(list)
    langs = Counter()
    for f in history():
        v = features.label_at(f, service.today())
        if v is None:
            continue
        years[f["release_date"].year].append(v)
        langs[f["original_language"]] += 1
        rows.append(
            dict(
                title=f["title"],
                movie_id=f["movie_id"],
                original_language=f["original_language"],
                release_date=f["release_date"],
                revenue=v,
            )
        )
    return dict(
        mode=mode(),
        total=len(rows),
        languages=langs,
        median=median([r["revenue"] for r in rows]) if rows else None,
        years=[
            dict(year=y, median=median(v), count=len(v))
            for y, v in sorted(years.items())
        ],
        recent=sorted(rows, key=lambda r: r["release_date"], reverse=True)[:8],
    )


@app.get("/api/movies/search")
def search(
    q: str = Query("", max_length=200),
    language: str | None = None,
    external: bool = False,
    cutoff: date | None = None,
) -> list[dict]:
    cutoff = cutoff or service.today()
    if external:
        if cutoff != service.today() or not q.strip() or language not in LANGUAGES:
            raise ValueError(
                "Live lookup requires today's date, a title and an original language"
            )
        return providers.search(q, language)
    return [
        s
        for f in history()
        if (not language or f["original_language"] == language)
        and q.casefold() in f["title"].casefold()
        and (s := features.snapshot_at(f, cutoff))
    ][:60]


@app.get("/api/movies/{movie_id}")
def movie(movie_id: str, cutoff: date | None = None) -> dict:
    cutoff = cutoff or service.today()
    if movie_id.startswith("tmdb-") and cutoff == service.today():
        return providers.details(movie_id)
    for f in history():
        if f["movie_id"] == movie_id and (s := features.snapshot_at(f, cutoff)):
            return s
    raise HTTPException(404, "No eligible metadata at this date")


@app.get("/api/movies/{movie_id}/similar")
def similar(movie_id: str, cutoff: date) -> list[dict]:
    target = movie(movie_id, cutoff)
    if target["release_date"] <= cutoff:
        raise ValueError("Select a prerelease cutoff")
    return features.rank(
        target, list(features.eligible_history(target, history(), cutoff))
    )


@app.post("/api/predict", response_model=Forecast)
def forecast(body: PredictionInput):
    try:
        return service.predict(body, history())
    except FileNotFoundError as exc:
        raise HTTPException(503, str(exc)) from exc


@app.get("/api/models/metrics")
def metrics() -> dict:
    artifact = service.artifact()
    return (
        artifact["report"]
        if artifact
        else {"data_mode": mode(), "unavailable": "No trained model in this workspace."}
    )


class InputComment(Strict):
    text: str = Field(min_length=1, max_length=5000)
    published_at: AwareDatetime
    available_at: AwareDatetime
    language: str | None = Field(None, max_length=30)


class Analysis(Strict):
    comments: list[InputComment] = Field(max_length=300)
    cutoff: AwareDatetime
    release_date: date | None = None


@app.post("/api/sentiment/analyze")
def analyze(body: Analysis) -> dict:
    try:
        return nlp.analyze_comments(
            [nlp.Comment(**c.model_dump()) for c in body.comments],
            body.cutoff,
            release_date=body.release_date,
        )
    except nlp.SentimentUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
