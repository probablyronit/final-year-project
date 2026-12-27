"""Import an entire evidence bundle in one transaction. Conflicts require curation."""

import csv
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import select
from . import schema_v1 as t
from .contracts import Identity, Snapshot, Collection, CommentRow, Engagement
from .db import check_mode, mode, title_key

FILES = {
    "movies": (Identity, t.movies, ("movie_id",)),
    "snapshots": (Snapshot, t.snapshots, ("movie_id", "available_on")),
    "collections": (Collection, t.collections, ("movie_id", "target", "reported_on")),
    "comments": (CommentRow, t.comments, ("movie_id", "comment_id")),
    "engagement": (Engagement, t.engagement, ("movie_id", "trailer_id", "observed_on")),
}
LISTS = ("genres", "cast", "release_languages")


def comparable(v):
    if isinstance(v, datetime):
        return (v.replace(tzinfo=timezone.utc) if v.tzinfo is None else v).astimezone(
            timezone.utc
        )
    return v


def insert(session, table, keys, values):
    match = select(table).filter_by(**{k: values[k] for k in keys})
    old = session.execute(match).mappings().one_or_none()
    if old:
        if any(comparable(old[k]) != comparable(v) for k, v in values.items()):
            raise ValueError(
                "Conflicting evidence under the same identity and availability date"
            )
        return old.get("id"), False
    result = session.execute(table.insert().values(**values))
    return result.inserted_primary_key[0], True


def import_bundle(session, directory):
    counts = {}
    base = Path(directory)
    if not all(
        (base / f"{name}.csv").is_file()
        for name in ("movies", "snapshots", "collections")
    ):
        raise ValueError(
            "Bundle requires movies.csv, snapshots.csv and collections.csv (headers allowed)"
        )
    with session.begin():
        check_mode(session, initialize=True)
        for name, (schema, table, keys) in FILES.items():
            file = base / f"{name}.csv"
            if not file.exists():
                continue
            counts[name] = 0
            with file.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                fields = reader.fieldnames or []
                required = {
                    k for k, v in schema.model_fields.items() if v.is_required()
                }
                if (
                    required - set(fields)
                    or set(fields) - schema.model_fields.keys()
                    or len(set(fields)) != len(fields)
                ):
                    raise ValueError(f"{file.name}: invalid headers")
                for line, row in enumerate(reader, 2):
                    try:
                        obj = schema.model_validate(
                            {k: v for k, v in row.items() if v not in ("", None)}
                        )
                        values = {
                            k: (
                                v.astimezone(timezone.utc)
                                if isinstance(v, datetime)
                                else v
                            )
                            for k, v in obj.model_dump().items()
                        }
                        if name == "movies":
                            values["title_key"] = title_key(obj.title)
                        else:
                            if obj.verification_status not in {mode(), "unverified"}:
                                raise ValueError(
                                    "Evidence belongs to another data mode"
                                )
                            values["source_url"] = str(obj.source_url)
                            if name == "collections":
                                release = session.scalar(
                                    select(t.movies.c.release_date).where(
                                        t.movies.c.movie_id == obj.movie_id
                                    )
                                )
                                if not release or obj.reported_on < release:
                                    raise ValueError(
                                        "Collection reported before canonical theatrical release"
                                    )
                        facets = (
                            {k: values.pop(k) for k in LISTS}
                            if name == "snapshots"
                            else {}
                        )
                        if values.get("poster_url"):
                            values["poster_url"] = str(values["poster_url"])
                        pk, created = insert(session, table, keys, values)
                        if facets:
                            rows = [
                                dict(snapshot_id=pk, field=k, position=i, value=v)
                                for k, vs in facets.items()
                                for i, v in enumerate(vs)
                            ]
                            if created and rows:
                                session.execute(t.facets.insert(), rows)
                            elif not created:
                                existing = session.execute(
                                    select(t.facets).where(t.facets.c.snapshot_id == pk)
                                ).mappings()
                                if sorted(
                                    (r["field"], r["position"], r["value"])
                                    for r in existing
                                ) != sorted(
                                    (r["field"], r["position"], r["value"])
                                    for r in rows
                                ):
                                    raise ValueError("Conflicting metadata list")
                        counts[name] += int(created)
                    except Exception as exc:
                        raise ValueError(f"{file.name} line {line}: {exc}") from exc
    return counts
