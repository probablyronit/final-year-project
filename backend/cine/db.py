import os
import unicodedata
from datetime import timezone
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session
from . import schema_v1 as s

load_dotenv()


def mode():
    value = os.getenv("DATA_MODE", "verified")
    if value not in {"demo", "verified"}:
        raise ValueError("DATA_MODE must be verified or demo")
    return value


def db_url():
    Path("var").mkdir(exist_ok=True)
    return os.getenv("DATABASE_URL") or f"sqlite:///var/{mode()}.db"


@lru_cache(maxsize=4)
def engine(url):
    result = create_engine(url, pool_pre_ping=True)
    if result.dialect.name == "sqlite":

        @event.listens_for(result, "connect")
        def enable_fk(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")

    return result


def session_factory():
    return Session(engine(db_url()))


def title_key(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def check_mode(session, *, initialize=False):
    value = session.scalar(select(s.dataset.c.mode))
    if value is None and initialize:
        session.execute(s.dataset.insert().values(id=1, mode=mode()))
    elif value is not None and value != mode():
        raise ValueError("This database belongs to a different DATA_MODE")


def load_history(session):
    check_mode(session)
    history = {
        row.movie_id: dict(
            row._mapping, snapshots=[], collections=[], comments=[], engagement=[]
        )
        for row in session.execute(select(s.movies))
    }
    items = {}
    for row in session.execute(select(s.facets).order_by(s.facets.c.position)):
        items.setdefault(row.snapshot_id, {}).setdefault(row.field, []).append(
            row.value
        )
    from .audience import SCORE_MODEL

    scores = {
        r.comment_pk: r
        for r in session.execute(
            select(s.scores).where(s.scores.c.model == SCORE_MODEL)
        )
    }
    for key, table in [
        ("snapshots", s.snapshots),
        ("collections", s.collections),
        ("comments", s.comments),
        ("engagement", s.engagement),
    ]:
        for row in session.execute(
            select(table).where(table.c.verification_status == mode())
        ):
            d = dict(row._mapping)
            if key == "snapshots":
                d.update(items.get(row.id, {}))
            if key == "comments":
                for field in ("available_at", "published_at"):
                    if d[field].tzinfo is None:
                        d[field] = d[field].replace(tzinfo=timezone.utc)
                if row.id in scores:
                    score = scores[row.id]
                    d.update(
                        label=score.label,
                        signed_score=score.signed_score,
                        score_model=score.model,
                    )
            history[row.movie_id][key].append(d)
    return list(history.values())
