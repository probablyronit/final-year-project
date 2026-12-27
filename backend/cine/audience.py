"""Aggregate pinned, precomputed comment scores without online model calls."""
from collections import Counter
from datetime import datetime, time
from .nlp import MODEL_VERSION as SCORE_MODEL, IST, normalize, language_group

def summarize(entries, cutoff):
    boundary=datetime.combine(cutoff,time.max,tzinfo=IST)
    seen=set()
    labels=Counter()
    languages=Counter()
    scores=[]
    eligible=0
    for film_id,c in sorted(entries,key=lambda item:item[1]["available_at"]):
        if c["available_at"]>boundary or c["published_at"]>boundary:
            continue
        key=(film_id,normalize(c["text"]).casefold())
        if key in seen:
            continue
        seen.add(key)
        eligible+=1
        if c.get("score_model")!=SCORE_MODEL:
            continue
        labels[c["label"]]+=1
        languages[language_group(c["text"],c.get("language")) or "und"]+=1
        scores.append(c["signed_score"])
    n=len(scores)
    return dict(sample_size=n,eligible=eligible,language_counts=dict(languages),model=SCORE_MODEL,
                mean_score=sum(scores)/n if n else None,
                **{f"{v}_ratio":labels[v]/n if n else None for v in ("positive","negative","neutral")})
