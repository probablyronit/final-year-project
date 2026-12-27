import argparse
from cine.db import session_factory
from cine.ingest import import_bundle

if __name__ == "__main__":
    p = argparse.ArgumentParser(
        description="Atomically import a curated CinePredict CSV bundle"
    )
    p.add_argument("directory")
    with session_factory() as s:
        print(import_bundle(s, p.parse_args().directory))
