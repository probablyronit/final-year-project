"""Evaluate the pinned three-way classifier on human annotations; output aggregate data only."""
import argparse
import csv
import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from cine.nlp import LABELS, MODEL_VERSION, classify, language_group, normalize

ARCHIVE_SHA = "ec5c63e0a0f3122656680e46df6ed418849231a759758303efe0849441f1bd9c"
TEST_FILES = {"ta-en": "tamil_sentiment_full_test.csv", "ml-en": "mal_full_sentiment_test.csv",
              "kn-en": "kannada_sentiment_test.csv"}


def codemix_sample(path, per_class=40):
    """Sample equally by language and unambiguous valence using a deterministic seed."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise ValueError("Expected the original Zenodo 4750858 archive.")
    groups = defaultdict(list)
    skipped = Counter()
    with ZipFile(path) as archive:
        for lang, filename in TEST_FILES.items():
            lines = archive.read(f"DravidianCodeMix/{filename}").decode("utf-8-sig").splitlines()
            seen = set()
            for line in lines:
                text, delim, label = line.rstrip(";").rpartition(";")
                text = normalize(text)
                label = label.strip().lower()
                if not delim or label not in ("positive", "negative"):
                    skipped["other_source_label"] += 1
                    continue
                if not text or text.casefold() in seen:
                    skipped["duplicate_or_empty"] += 1
                    continue
                seen.add(text.casefold())
                groups[(lang, label)].append((text, lang, label))
    rng = random.Random(47)
    return [row for key in sorted(groups)
            for row in rng.sample(groups[key], min(per_class, len(groups[key])))], dict(skipped)


def read_annotations(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"text", "language", "label"}.issubset(reader.fieldnames or []):
            raise ValueError("Expected CSV columns text,language,label.")
        rows = []
        seen = set()
        for line, item in enumerate(reader, 2):
            text, lang, label = normalize(item["text"]), item["language"], item["label"].lower()
            if not text or label not in LABELS or not language_group(text, lang):
                raise ValueError(f"Invalid annotated item on CSV line {line}.")
            if text.casefold() in seen:
                raise ValueError(f"Duplicate text on CSV line {line}.")
            seen.add(text.casefold())
            rows.append((text, lang, label))
    return rows


def metrics(pairs):
    counts = Counter(pairs)
    n = len(pairs)
    support = {label: sum(counts[label, p] for p in LABELS) for label in LABELS}
    f1 = {}
    for label in LABELS:
        if support[label]:
            predicted = sum(counts[y, label] for y in LABELS)
            f1[label] = 2 * counts[label, label] / (support[label] + predicted)
    return {
        "sample_size": n, "accuracy": sum(counts[k, k] for k in LABELS) / n,
        "macro_f1_supported_classes": sum(f1.values()) / len(f1),
        "class_support": support, "per_class_f1": f1,
        "confusion_actual_to_predicted": {a: {p: counts[a, p] for p in LABELS} for a in LABELS},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--csv", type=Path, help="Human labels in text,language,label columns.")
    group.add_argument("--codemix-zip", type=Path, help="Official Zenodo record 4750858 archive.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.csv:
        rows, skipped = read_annotations(args.csv), {}
        source = f"CSV sha256 {hashlib.sha256(args.csv.read_bytes()).hexdigest()}"
    else:
        rows, skipped = codemix_sample(args.codemix_zip)
        source = "DravidianCodeMix 2020 test splits, DOI 10.5281/zenodo.4750858"
    if not rows:
        parser.error("At least one labeled sample is required.")
    outputs = classify([text for text, _, _ in rows])
    languages = defaultdict(list)
    all_pairs = []
    for (_, lang, truth), output in zip(rows, outputs, strict=True):
        pair = (truth, output["label"])
        languages[lang].append(pair)
        all_pairs.append(pair)
    report = {"model": MODEL_VERSION, "source": source, "excluded_before_sampling": skipped,
              "overall": metrics(all_pairs), "by_language": {k: metrics(v) for k, v in languages.items()}}
    encoded = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(encoded, encoding="utf-8")
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
