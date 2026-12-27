"""Offline, point-in-time sentiment inference for eligible audience text."""

from __future__ import annotations

import hashlib
import importlib.util
import math
import os
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Callable, Iterable
from zoneinfo import ZoneInfo

MODEL_ID = "CobuildX-AI/cbx-indic-sentiment-classifier-36M"
REVISION = "6576d8646ad0859c29430bda16dfbd6648312764"
MODEL_VERSION = f"{MODEL_ID}@{REVISION}"
LABELS = ("negative", "neutral", "positive")
LANGUAGES = frozenset("hi en bn mr ta te kn ml gu pa or as ur".split())
DEFAULT_MODEL_DIR = Path("var/sentiment") / REVISION
# The audited publisher adapter implements the factorized embedding and pooling head.
ADAPTER_SHA256 = "c3895208f6e8ca60b8a84ca7cdb0044becd8931c55c6ae334cc6eed2f1261b36"
IST = ZoneInfo("Asia/Kolkata")
_SCRIPT = {"TAMIL": "ta", "TELUGU": "te", "KANNADA": "kn", "MALAYALAM": "ml",
           "GURMUKHI": "pa", "GUJARATI": "gu", "ORIYA": "or"}


class SentimentUnavailable(RuntimeError):
    """The configured offline model cannot serve requests."""


@dataclass(frozen=True)
class Comment:
    text: str
    published_at: datetime
    available_at: datetime
    language: str | None = None

    def __post_init__(self):
        for at in (self.published_at, self.available_at):
            if at.tzinfo is None or at.utcoffset() is None:
                raise ValueError("Comment timestamps require a timezone.")
        if self.available_at < self.published_at:
            raise ValueError("Text availability precedes publication.")


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).split())


def language_group(text: str, supplied: str | None) -> str | None:
    """Use curator tags first. Abstain on ambiguous scripts and Latin-only text."""
    if supplied and supplied.lower() != "und":
        tag = supplied.strip().lower()
        if tag in LANGUAGES:
            return tag
        parts = tag.replace("+", "-").split("-")
        if len(parts) == 2 and parts[0] in LANGUAGES:
            if parts[1] == "latn" or parts[1] in LANGUAGES:
                return tag
        return None
    scripts = {unicodedata.name(c, "").split(" ")[0] for c in text if c.isalpha()}
    if len(scripts) == 1:
        return _SCRIPT.get(next(iter(scripts)))
    return None


@lru_cache(maxsize=1)
def _load_classifier(directory: str):
    path = Path(directory)
    adapter = path / "cbx_sentiment.py"
    try:
        if hashlib.sha256(adapter.read_bytes()).hexdigest() != ADAPTER_SHA256:
            raise ValueError("Sentiment adapter checksum mismatch.")
        spec = importlib.util.spec_from_file_location("cine_cbx_sentiment", adapter)
        if spec is None or spec.loader is None:
            raise ValueError("Missing classifier adapter.")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        classifier = module.SentimentClassifier(path, device="cpu")
        if set(classifier.labels) != set(LABELS):
            raise ValueError("Unexpected sentiment labels.")
        return classifier
    except (OSError, ValueError, KeyError, ImportError, RuntimeError, AttributeError) as exc:
        raise SentimentUnavailable(
            "Sentiment model unavailable. Install requirements-sentiment.txt and run "
            "python scripts/prepare_sentiment.py."
        ) from exc


def classify(texts: list[str]) -> list[dict]:
    if not texts:
        return []
    directory = os.environ.get("CINE_SENTIMENT_DIR", str(DEFAULT_MODEL_DIR))
    model = _load_classifier(directory)
    rows = []
    for offset in range(0, len(texts), 32):
        rows.extend(model.classify(texts[offset:offset + 32]))
    return rows


def analyze_comments(
    comments: Iterable[Comment],
    cutoff: datetime,
    *,
    release_date: date | None = None,
    classifier: Callable[[list[str]], list[dict]] = classify,
) -> dict:
    """Analyze one film and one source group. release_date enforces trailer prerelease."""
    if cutoff.tzinfo is None or cutoff.utcoffset() is None:
        raise ValueError("The prediction cutoff requires a timezone.")
    counts: Counter[str] = Counter()
    languages: Counter[str] = Counter()
    seen = set()
    texts = []
    for row in sorted(comments, key=lambda c: c.available_at):
        if row.available_at > cutoff or row.published_at > cutoff:
            counts["after_cutoff"] += 1
            continue
        if release_date and row.available_at.astimezone(IST).date() >= release_date:
            counts["after_release"] += 1
            continue
        text = normalize(row.text)
        if (not text or len(text) > 5000 or re.search(r"https?://|www\.", text, re.I)
                or not any(char.isalpha() for char in text)):
            counts["spam_or_unusable"] += 1
            continue
        lang = language_group(text, row.language)
        if not lang:
            counts["language_unknown_or_unsupported"] += 1
            continue
        key = text.casefold()
        if key in seen:
            counts["duplicate"] += 1
            continue
        seen.add(key)
        texts.append(text)
        languages[lang] += 1
    results = classifier(texts) if texts else []
    if len(results) != len(texts):
        raise SentimentUnavailable("Sentiment model returned an incomplete batch.")
    labels: Counter[str] = Counter()
    scores = []
    for output in results:
        label = output["label"]
        values = output["scores"]
        if (label not in LABELS or set(values) != set(LABELS)
                or not all(math.isfinite(v) and 0 <= v <= 1 for v in values.values())
                or abs(sum(values.values()) - 1) > .001):
            raise SentimentUnavailable("Sentiment model returned invalid class scores.")
        labels[label] += 1
        scores.append(values["positive"] - values["negative"])
    n = len(texts)
    return {
        "model": MODEL_VERSION, "sample_size": n, "language_counts": dict(languages),
        "excluded": dict(counts), "mean_score": sum(scores) / n if n else None,
        **{f"{label}_ratio": labels[label] / n if n else None for label in LABELS},
    }
