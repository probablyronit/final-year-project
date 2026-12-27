"""Fit and select a new trusted model artifact from the configured database."""

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from cine import db, experiment


def main():
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        required=True,
        help="Latest allowed evidence date (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--splits",
        type=Path,
        help="JSON array of the two validation starts, calibration start and test start",
    )
    parser.add_argument("--target", default="lifetime_india_net")
    parser.add_argument("--lead-days", type=int, default=7)
    parser.add_argument(
        "--models",
        nargs="+",
        choices=experiment.MODELS,
        help="Defaults to all installed candidates",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    mode = os.getenv("DATA_MODE", "verified")
    destination = (
        args.output
        or Path(os.getenv("ARTIFACT_DIR", f"var/{mode}")) / f"{args.target}.joblib"
    )
    with db.session_factory() as session:
        history = db.load_history(session)
    try:
        artifact = experiment.train(
            history,
            as_of=args.as_of,
            data_mode=mode,
            target=args.target,
            lead_days=args.lead_days,
            candidates=args.models,
            split_dates=[
                date.fromisoformat(v) for v in json.loads(args.splits.read_text())
            ]
            if args.splits
            else None,
        )
    except ValueError as error:
        parser.exit(2, f"{error}\n")
    experiment.save(artifact, destination)
    report = artifact["report"]
    print(
        json.dumps(
            {
                key: report[key]
                for key in ("model_version", "data_mode", "winner", "counts", "test")
            },
            indent=2,
        )
    )
    print(f"Saved {destination}")


if __name__ == "__main__":
    main()
