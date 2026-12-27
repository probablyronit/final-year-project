"""Materialize pinned sentiment scores for curated comments, excluding unusable text."""

from datetime import timezone
from sqlalchemy import select
from cine import schema_v1 as t
from cine.db import session_factory, check_mode, mode
from cine.nlp import analyze_comments, Comment, MODEL_VERSION


def score():
    with session_factory() as s, s.begin():
        check_mode(s)
        already = set(
            s.scalars(
                select(t.scores.c.comment_pk).where(t.scores.c.model == MODEL_VERSION)
            )
        )
        count = 0
        for row in s.execute(
            select(t.comments).where(t.comments.c.verification_status == mode())
        ):
            if row.id in already:
                continue
            pub, avail = [
                v if v.tzinfo else v.replace(tzinfo=timezone.utc)
                for v in (row.published_at, row.available_at)
            ]
            c = Comment(row.text, pub, avail, row.language)
            result = analyze_comments([c], avail)
            if result["sample_size"]:
                label = max(
                    ("positive", "neutral", "negative"),
                    key=lambda k: result[k + "_ratio"],
                )
                s.execute(
                    t.scores.insert().values(
                        comment_pk=row.id,
                        model=MODEL_VERSION,
                        label=label,
                        signed_score=result["mean_score"],
                    )
                )
                count += 1
        return count


if __name__ == "__main__":
    print("Scored comments:", score())
