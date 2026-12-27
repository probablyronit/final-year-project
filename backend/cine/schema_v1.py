"""Immutable schema for revision 0001. New revisions extend this metadata."""

from sqlalchemy import (
    MetaData,
    Table,
    Column as C,
    String,
    Integer,
    Float,
    Date,
    Boolean,
    ForeignKey,
    DateTime,
    Text,
    UniqueConstraint,
    CheckConstraint,
)

metadata = MetaData()


def table(name, *cols):
    return Table(name, metadata, *cols)


def pk():
    return C("id", Integer, primary_key=True)


def film_fk():
    return C("movie_id", ForeignKey("movie.movie_id"), nullable=False, index=True)


def evidence():
    return [
        C("source_url", Text, nullable=False),
        C("retrieved_at", DateTime(timezone=True), nullable=False),
        C("verification_status", String(16), nullable=False),
    ]


dataset = table(
    "dataset",
    C("id", Integer, primary_key=True),
    C("mode", String(12), nullable=False),
    CheckConstraint("id = 1 AND mode IN ('verified','demo')"),
)
movies = table(
    "movie",
    C("movie_id", String(100), primary_key=True),
    C("title", String(220), nullable=False),
    C("title_key", String(250), nullable=False),
    C("original_language", String(8), nullable=False),
    C("release_date", Date, nullable=False),
    UniqueConstraint("title_key", "original_language", "release_date"),
)
snapshots = table(
    "snapshot",
    pk(),
    film_fk(),
    C("available_on", Date, nullable=False),
    C("director", String),
    C("studio", String),
    C("budget", Float),
    C("runtime", Integer),
    C("franchise", Boolean),
    C("plot", Text),
    C("competition", Integer),
    C("holiday", Boolean),
    C("scale", String),
    C("screens", Integer),
    C("trailer_id", String),
    C("trailer_published_on", Date),
    C("poster_url", Text),
    *evidence(),
    UniqueConstraint("movie_id", "available_on"),
)
facets = table(
    "snapshot_item",
    C("snapshot_id", ForeignKey("snapshot.id"), primary_key=True),
    C("field", String, primary_key=True),
    C("position", Integer, primary_key=True),
    C("value", String, nullable=False),
)
collections = table(
    "collection",
    pk(),
    film_fk(),
    C("target", String, nullable=False),
    C("reported_on", Date, nullable=False),
    C("value", Float, nullable=False),
    *[
        C(x, String, nullable=False)
        for x in ("territory", "basis", "currency", "unit", "scope")
    ],
    *evidence(),
    UniqueConstraint("movie_id", "target", "reported_on"),
    CheckConstraint("value >= 0"),
)
comments = table(
    "audience_comment",
    pk(),
    film_fk(),
    C("comment_id", String, nullable=False),
    C("kind", String, nullable=False),
    C("text", Text, nullable=False),
    C("language", String),
    C("published_at", DateTime(timezone=True), nullable=False),
    C("available_at", DateTime(timezone=True), nullable=False),
    C("trailer_id", String),
    *evidence(),
    UniqueConstraint("movie_id", "comment_id"),
)
scores = table(
    "sentiment_score",
    C("comment_pk", ForeignKey("audience_comment.id"), primary_key=True),
    C("model", String, primary_key=True),
    C("label", String, nullable=False),
    C("signed_score", Float, nullable=False),
)
engagement = table(
    "engagement",
    pk(),
    film_fk(),
    C("observed_on", Date, nullable=False),
    C("trailer_id", String, nullable=False),
    C("views", Integer, nullable=False),
    C("likes", Integer),
    *evidence(),
    UniqueConstraint("movie_id", "trailer_id", "observed_on"),
)
