"""Generate fictional records for an isolated software demonstration."""

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path
from cine.ingest import FILES


def generate(base, count=150):
    base = Path(base)
    base.mkdir(parents=True, exist_ok=True)
    rng = random.Random(41)
    rows = {k: [] for k in FILES}
    for i in range(count):
        released = date(2015, 1, 9) + timedelta(days=i * 25)
        key = f"demo-{i:03}"
        lang = ["hi", "te", "ta", "ml", "kn", "bn", "mr", "pa"][i % 8]
        genre = rng.choice(["Drama", "Comedy", "Thriller", "Action", "Romance"])
        budget = round(rng.uniform(2, 140), 2)
        cast = [f"Performer {rng.randrange(14)}"]
        director = f"Director {rng.randrange(7)}"
        available = released - timedelta(days=30)
        reported = released + timedelta(days=56)
        source = dict(
            movie_id=key,
            source_url=f"https://example.invalid/fixture/{i}",
            verification_status="demo",
        )
        rows["movies"].append(
            dict(
                movie_id=key,
                title=f"Studio Study {i + 1:03}",
                original_language=lang,
                release_date=released,
            )
        )
        rows["snapshots"].append(
            dict(
                **source,
                available_on=available,
                retrieved_at=f"{available}T12:00:00Z",
                genres=genre,
                cast="|".join(cast),
                director=director,
                studio=f"Studio {i % 4}",
                budget=budget if i % 7 else None,
                release_languages=lang,
                runtime=rng.randrange(90, 160),
                competition=rng.randrange(4),
                holiday=int(i % 6 == 0),
                franchise=int(i % 9 == 0),
                scale="large" if budget > 80 else "small",
                plot={
                    "Drama": "A family reunites in a coastal village.",
                    "Comedy": "Two rivals share a disastrous journey.",
                    "Thriller": "A witness follows a trail of missing letters.",
                    "Action": "A rescuer races to save a city.",
                    "Romance": "Two artists meet again on a train.",
                }[genre],
            )
        )
        revenue = max(
            0.1,
            budget * rng.lognormvariate(0.23, 0.35) * (1.4 if genre == "Action" else 1),
        )
        rows["collections"].append(
            dict(
                **source,
                target="lifetime_india_net",
                value=round(revenue, 2),
                territory="India",
                basis="net",
                currency="INR",
                unit="crore",
                scope="all_languages",
                reported_on=reported,
                retrieved_at=f"{reported}T12:00:00Z",
            )
        )
    for name, (model, _, _) in FILES.items():
        with (base / f"{name}.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=model.model_fields)
            writer.writeheader()
            writer.writerows(rows[name])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="var/demo-csv")
    generate(parser.parse_args().out)
