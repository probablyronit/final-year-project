"""Replay a saved artifact's held-out predictions and export its experimental report."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from cine import experiment


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--output", type=Path, help="Write the JSON report here; default prints to stdout")
    args = parser.parse_args()
    artifact = experiment.load(args.artifact)
    replay = experiment.evaluate(artifact)
    if replay != artifact["report"]["test"]:
        parser.exit(1, "Held-out replay differs from the saved metrics. Verify software versions and feature configuration.\n")
    report = json.dumps(artifact["report"], ensure_ascii=False, indent=2, allow_nan=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report + "\n")
        print(f"Verified held-out replay and wrote {args.output}")
    else:
        print(report)
