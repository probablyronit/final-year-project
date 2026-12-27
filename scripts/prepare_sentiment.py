"""Download and verify the pinned model to a local directory. No API keys required."""
import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from cine.nlp import ADAPTER_SHA256, DEFAULT_MODEL_DIR, MODEL_ID, REVISION

FILES = {
    "LICENSE": "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
    "NOTICE": "5cd23b9acb08b1046dd0b464b71f70ff8b012fdfd98d222fd4aa189d1b7d40b4",
    "cbx_config.json": "3a356850b04e85bd6ceed5eeca8c8cb375803582355c542b3d4410111f3e3adf",
    "cbx_sentiment.py": ADAPTER_SHA256,
    "config.json": "9debd32823a36532524b8eda91e072819e3c7dd534a434a94cb091173d6196fa",
    "model.safetensors": "aa1c084a37c0fbc22d46c5771faab9dbf62f82d1f4f5fddaddd142020920e0ba",
    "tokenizer.json": "06d1b86cfdfb2852bfa6840e980424e3c1f9ea9e495658b8dc5b690d7ee2c5f6",
    "tokenizer_config.json": "34237a702df9372414aa067f8d6e084a2d227ce93d87d6fd642a8d7a3d35d76e",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        dest = directory / name
        if dest.is_file() and digest(dest) == expected:
            continue
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as partial:
            temp = Path(partial.name)
        try:
            subprocess.run(["curl", "-fsSL", "--retry", "2", "--max-time", "600", "-o", str(temp),
                            f"https://huggingface.co/{MODEL_ID}/resolve/{REVISION}/{name}"], check=True)
            if digest(temp) != expected:
                raise ValueError(f"Checksum mismatch for {name}")
            temp.replace(dest)
        finally:
            temp.unlink(missing_ok=True)
    print(f"Verified {len(FILES)} files at {directory}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path,
                        default=Path(os.environ.get("CINE_SENTIMENT_DIR", str(DEFAULT_MODEL_DIR))))
    prepare(parser.parse_args().directory)
