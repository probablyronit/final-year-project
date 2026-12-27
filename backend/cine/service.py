import os
from datetime import datetime
from functools import lru_cache
from pathlib import Path
import httpx
from . import experiment, providers
from .contracts import TARGETS
from .db import mode
from .nlp import IST, SentimentUnavailable


def today():
    return datetime.now(IST).date()


@lru_cache(maxsize=8)
def cached(path, stamp, data_mode):
    return experiment.load(path, data_mode)


def artifact(target="lifetime_india_net"):
    path = Path(os.getenv("ARTIFACT_DIR", f"var/{mode()}")) / (target + ".joblib")
    if not path.is_file():
        return None
    return cached(path, path.stat().st_mtime_ns, mode())


def predict(request, history):
    primary = artifact()
    if not primary:
        raise FileNotFoundError(
            f"No trained {mode()} artifact. Import dated records and run the training command."
        )
    movie = request.model_dump()
    warnings = []
    if mode() == "demo":
        warnings.append("Illustrative forecast trained on fictional films.")
    if request.trailer_url and request.prediction_date == today():
        try:
            pub, rows = providers.trailer_observation(
                request.trailer_id, request.movie_id, request.release_date
            )
            movie["trailer_published_on"] = pub
            history = list(history)
            film = next((f for f in history if f["movie_id"] == request.movie_id), None)
            if film:
                history[history.index(film)] = {
                    **film,
                    "comments": [*film["comments"], *rows],
                }
            else:
                history.append(
                    {
                        **movie,
                        "snapshots": [],
                        "collections": [],
                        "comments": rows,
                        "engagement": [],
                    }
                )
        except (ValueError, httpx.HTTPError, SentimentUnavailable):
            warnings.append(
                "Live trailer comments unavailable. Only eligible local evidence was used."
            )
    result = experiment.forecast(
        primary, movie, request.prediction_date, history=history
    )
    missing = [
        k
        for k in (
            "budget",
            "genres",
            "cast",
            "director",
            "studio",
            "runtime",
            "plot",
            "competition",
            "screens",
            "holiday",
            "franchise",
        )
        if movie.get(k) is None or movie[k] == []
    ]
    if not result["sentiment"]["trailer"]["sample_size"]:
        warnings.append("No eligible scored prerelease trailer comments.")
    if not primary["report"]["language_counts"].get(request.original_language):
        warnings.append("Original language absent from the model fitting cohort.")
    if (request.release_date - request.prediction_date).days != primary["report"][
        "lead_days"
    ]:
        warnings.append(
            f"Evaluation used a {primary['report']['lead_days']}-day prerelease horizon."
        )
    secondary = {}
    for key in list(TARGETS)[1:]:
        model = artifact(key)
        if model and model["trained_as_of"] <= request.prediction_date.isoformat():
            item = experiment.forecast(
                model, movie, request.prediction_date, history=history
            )
            secondary[key] = {
                k: item[k]
                for k in ("prediction", "lower", "upper", "model_version", "metrics")
            }
    return dict(
        result,
        movie=request.model_dump(mode="json"),
        missing=missing,
        warnings=warnings,
        secondary=secondary,
    )
