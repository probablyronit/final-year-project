from datetime import date, datetime, timedelta, timezone

import pytest

from cine.nlp import Comment, SentimentUnavailable, analyze_comments, language_group


AT = datetime(2020, 1, 2, tzinfo=timezone.utc)


def test_filter_before_inference_and_aggregate():
    seen = []
    def classifier(texts):
        seen.extend(texts)
        return [{"label": "positive", "scores": {"positive": .8, "negative": .1, "neutral": .1}} for _ in texts]

    rows = [
        Comment(" Exactly  ONE  ", AT, AT, "en"), Comment("exactly one", AT, AT, "en"),
        Comment("Changed later", AT, AT + timedelta(days=1), "en"),
        Comment("Link https://example.org", AT, AT, "en"), Comment("unknown", AT, AT),
        Comment("source tag unsupported", AT, AT, "de"),
    ]
    result = analyze_comments(rows, AT, release_date=date(2020, 1, 3), classifier=classifier)
    assert seen == ["Exactly ONE"]
    assert result["sample_size"] == 1 and result["positive_ratio"] == 1
    assert result["mean_score"] == pytest.approx(.7)
    assert result["excluded"] == {"after_cutoff": 1, "duplicate": 1,
                                  "spam_or_unusable": 1, "language_unknown_or_unsupported": 2}


def test_ist_release_boundary_and_empty_set():
    cutoff = datetime(2020, 1, 2, 19, 0, tzinfo=timezone.utc)
    result = analyze_comments([Comment("film", cutoff, cutoff, "en")], cutoff,
                              release_date=date(2020, 1, 3))
    assert result["sample_size"] == 0
    assert result["mean_score"] is None and result["positive_ratio"] is None
    assert result["excluded"] == {"after_release": 1}


def test_reject_ambiguous_or_invalid_timestamps():
    with pytest.raises(ValueError, match="timezone"):
        Comment("text", datetime(2020, 1, 1), AT)
    with pytest.raises(ValueError, match="availability"):
        Comment("text", AT, AT - timedelta(minutes=1))
    with pytest.raises(ValueError, match="timezone"):
        analyze_comments([], datetime(2020, 1, 2))


@pytest.mark.parametrize(("text", "hint", "group"), [
    ("தமிழ்", None, "ta"), ("हिन्दी", None, None), ("Great", None, None),
    ("Hindi words", "hi-Latn", "hi-latn"), ("Tamil and English", "ta-en", "ta-en"),
    ("हिन्दी English", None, None), ("text", "fi", None),
])
def test_language_abstention(text, hint, group):
    assert language_group(text, hint) == group


def test_model_unavailable_is_explicit(tmp_path, monkeypatch):
    monkeypatch.setenv("CINE_SENTIMENT_DIR", str(tmp_path))
    with pytest.raises(SentimentUnavailable, match="unavailable"):
        analyze_comments([Comment("text", AT, AT, "en")], AT)
