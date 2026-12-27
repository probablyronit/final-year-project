"""Optional documented APIs; current observations are only eligible today."""

import os
from datetime import datetime, timezone
import httpx
from .nlp import Comment, analyze_comments, MODEL_VERSION, IST


def tmdb(path, **params):
    token = os.getenv("TMDB_READ_TOKEN")
    if not token:
        raise ValueError(
            "TMDB credentials are unavailable. Use the local catalog or manual entry."
        )
    r = httpx.get(
        "https://api.themoviedb.org/3/" + path,
        params=params,
        headers={"Authorization": "Bearer " + token},
        timeout=8,
    )
    r.raise_for_status()
    return r.json()


def search(query, lang):
    items = tmdb("search/movie", query=query, region="IN", include_adult="false")[
        "results"
    ]
    return [
        dict(
            movie_id=f"tmdb-{r['id']}",
            title=r["title"],
            original_language=lang,
            release_date=r.get("release_date") or None,
        )
        for r in items
        if r["original_language"] == lang
    ][:12]


def details(key):
    d = tmdb(
        "movie/" + str(int(key.removeprefix("tmdb-"))),
        append_to_response="credits,release_dates,videos",
    )
    if "IN" not in (
        d.get("origin_country") or [x["iso_3166_1"] for x in d["production_countries"]]
    ):
        raise ValueError("This title is outside the Indian cinema catalog")
    dates = [
        r["release_date"][:10]
        for group in d["release_dates"]["results"]
        if group["iso_3166_1"] == "IN"
        for r in group["release_dates"]
        if r["type"] in (2, 3)
    ]
    return dict(
        movie_id=key,
        title=d["title"],
        original_language=d["original_language"],
        release_date=min(dates, default=None),
        plot=d["overview"],
        genres=[v["name"] for v in d["genres"]],
        runtime=d["runtime"] or None,
        cast=[c["name"] for c in d["credits"]["cast"][:5]],
        director=next(
            (c["name"] for c in d["credits"]["crew"] if c["job"] == "Director"), None
        ),
        studio=next((c["name"] for c in d["production_companies"]), None),
        poster_url="https://image.tmdb.org/t/p/w342" + d["poster_path"]
        if d.get("poster_path")
        else None,
    )


def trailer_observation(video, movie_id, release_date):
    key = os.getenv("YOUTUBE_API_KEY")
    if not key:
        raise ValueError(
            "YouTube credentials unavailable; trailer evidence is missing."
        )

    def fetch(path, **params):
        r = httpx.get(
            "https://www.googleapis.com/youtube/v3/" + path,
            params=dict(params, key=key),
            timeout=8,
        )
        r.raise_for_status()
        return r.json()["items"]

    videos = fetch("videos", part="snippet", id=video)
    if not videos:
        raise ValueError("Trailer unavailable on YouTube")
    now = datetime.now(timezone.utc)
    publication = (
        datetime.fromisoformat(videos[0]["snippet"]["publishedAt"])
        .astimezone(IST)
        .date()
    )
    rows = []
    for item in fetch(
        "commentThreads",
        part="snippet",
        videoId=video,
        maxResults=100,
        textFormat="plainText",
    ):
        c = item["snippet"]["topLevelComment"]["snippet"]
        published = datetime.fromisoformat(c["publishedAt"])
        rows.append(
            Comment(
                c["textDisplay"],
                published,
                max(now, datetime.fromisoformat(c["updatedAt"])),
            )
        )
    # Infer once in batches. Capture aligned score records without retaining text in the database.
    from .nlp import classify, normalize

    scored = {}

    def capture(texts):
        outputs = classify(texts)
        scored.update(zip(texts, outputs))
        return outputs

    analyze_comments(rows, now, release_date=release_date, classifier=capture)
    result = []
    for c in rows:
        o = scored.get(normalize(c.text))
        if o:
            result.append(
                dict(
                    kind="trailer",
                    text=c.text,
                    language=c.language,
                    published_at=c.published_at,
                    available_at=c.available_at,
                    trailer_id=video,
                    label=o["label"],
                    signed_score=o["scores"]["positive"] - o["scores"]["negative"],
                    score_model=MODEL_VERSION,
                )
            )
    return publication, result
