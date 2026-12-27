"""Pure cutoff-aware feature assembly shared by offline experiments and serving."""
import hashlib
import math
import os
from datetime import date
from functools import lru_cache
from pathlib import Path
from statistics import median
import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer
from .audience import summarize
from .contracts import Metadata
from .db import title_key

WEIGHTS={"plot":3,"genre":2,"language":2,"budget":1.5,"cast":1,"director":1,"franchise":.5,"season":.5,"scale":1}
LEXICAL=HashingVectorizer(analyzer="char_wb",ngram_range=(3,5),alternate_sign=False,n_features=4096)

def snapshot_at(film,cutoff):
    eligible=[s for s in film["snapshots"] if s["available_on"]<=cutoff]
    if not eligible:
        return None
    latest=max(eligible,key=lambda s:s["available_on"])
    return {**{k:film[k] for k in ("movie_id","title","original_language","release_date")},
            **{k:latest.get(k) for k in Metadata.model_fields}, "available_on":latest["available_on"]}

def label_at(film,cutoff,target="lifetime_india_net"):
    if film["release_date"]>cutoff:
        return None
    reports=[r for r in film["collections"] if r["target"]==target and r["reported_on"]<=cutoff]
    return max(reports,key=lambda r:r["reported_on"])["value"] if reports else None

@lru_cache(maxsize=1)
def semantic_model(path):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(path,local_files_only=True,trust_remote_code=False)

@lru_cache(maxsize=4096)
def vector(text,path):
    if path:
        return semantic_model(path).encode(text,normalize_embeddings=True)
    return LEXICAL.transform([text]).toarray()[0].astype(np.float32)

def text_backend():
    return os.environ.get("EMBEDDING_MODEL_PATH","")

@lru_cache(maxsize=2)
def embedding_fingerprint(path):
    if not path:
        return "char-wb-3-5-4096-v1"
    root=Path(path)
    if not root.is_dir():
        raise ValueError("Embedding model directory is unavailable")
    h=hashlib.sha256()
    for f in sorted(p for p in root.rglob("*") if p.is_file() and ".cache" not in p.parts):
        h.update(str(f.relative_to(root)).encode())
        with f.open("rb") as stream:
            for chunk in iter(lambda:stream.read(1<<20),b""):
                h.update(chunk)
    return h.hexdigest()

def norm(values):
    return {title_key(x) for x in values or []}

def pair(a,b,weights):
    parts={}
    if a.get("plot") and b.get("plot"):
        path=text_backend()
        parts["plot"]=float(np.clip(np.dot(vector(a["plot"],path),vector(b["plot"],path)),0,1))
    for field,component in [("genres","genre"),("cast","cast")]:
        x,y=norm(a.get(field)),norm(b.get(field))
        if x and y:
            parts[component]=len(x&y)/len(x|y)
    for field,component in [("original_language","language"),("director","director"),("scale","scale"),("franchise","franchise")]:
        x,y=a.get(field),b.get(field)
        if x is not None and y is not None:
            parts[component]=float(str(x).casefold()==str(y).casefold())
    if a.get("budget") is not None and b.get("budget") is not None:
        parts["budget"]=math.exp(-abs(math.log1p(a["budget"])-math.log1p(b["budget"])))
    months=abs(a["release_date"].month-b["release_date"].month)
    parts["season"]=1-min(months,12-months)/6
    score=sum(weights[k]*v for k,v in parts.items())/sum(weights[k] for k in parts)
    names={"plot":"Similar plot","genre":"Shared genre","language":"Same original language","director":"Same director",
           "scale":"Same production scale","franchise":"Same franchise status","season":"Similar release season",
           "budget":"Similar budget","cast":"Shared cast"}
    reasons=[names[k] for k in sorted(parts,key=lambda k:weights[k]*parts[k],reverse=True) if parts[k]>=.5][:4]
    return score,reasons

def eligible_history(target,history,cutoff):
    for film in history:
        if film["release_date"]>=cutoff or film["movie_id"]==target["movie_id"]:
            continue
        if (film["release_date"]==target["release_date"] and film["original_language"]==target["original_language"]
                and title_key(film["title"])==title_key(target["title"])):
            continue
        revenue=label_at(film,cutoff)
        snapshot=snapshot_at(film,cutoff)
        if revenue is not None and snapshot:
            yield snapshot,revenue,film

def rank(target,candidates,weights=None,k=8):
    weights=weights or WEIGHTS
    if set(weights)!=set(WEIGHTS) or any(not math.isfinite(x) or x<=0 for x in weights.values()):
        raise ValueError("Each similarity component requires a positive finite weight")
    result=[]
    for other,revenue,film in candidates:
        score,reasons=pair(target,other,weights)
        result.append(dict(movie_id=other["movie_id"],title=other["title"],original_language=other["original_language"],
            release_year=other["release_date"].year,genres=other.get("genres") or [],revenue=revenue,score=score,
            reasons=reasons,budget=other.get("budget")))
    return sorted(result,key=lambda n:(-n["score"],n["movie_id"]))[:k]

def build(target,history,cutoff):
    if target["release_date"]<=cutoff or (target.get("available_on") and target["available_on"]>cutoff):
        raise ValueError("Target metadata is ineligible for this cutoff")
    candidates=list(eligible_history(target,history,cutoff))
    neighbors=rank(target,candidates)
    x={k:target.get(k) for k in ["original_language","director","studio","budget","runtime","franchise","competition","holiday","scale","screens"]}
    x.update(genres="|".join(sorted(norm(target.get("genres")))) or None,release_month=str(target["release_date"].month),
             release_language_count=len(target.get("release_languages") or []) or None)
    for key in ("budget","runtime","franchise","competition","holiday","screens","scale","studio","director","genres"):
        x[key+"_missing"]=int(x[key] is None)
    for key in ("cast","director","studio"):
        group=[v for s,v,_ in candidates if
               (bool(norm(target.get(key))&norm(s.get(key))) if key=="cast" else
                bool(target.get(key)) and title_key(target[key])==title_key(s.get(key) or ""))]
        x[key+"_past_median"]=median(group) if group else None
        x[key+"_past_count"]=len(group)
    rev=[n["revenue"] for n in neighbors]
    ratios=[n["revenue"]/n["budget"] for n in neighbors if n.get("budget")]
    weights=np.array([n["score"] for n in neighbors])
    weighted=None
    if weights.sum()>0:
        order=np.argsort(rev)
        weighted=rev[int(order[np.searchsorted(np.cumsum(weights[order]),weights.sum()/2)])]
    x.update(sim_count=len(rev),sim_median=median(rev) if rev else None,sim_weighted_median=weighted,
        sim_weighted_mean=float(np.average(rev,weights=weights)) if weighted is not None else None,
        sim_q25=float(np.quantile(rev,.25)) if rev else None,sim_q75=float(np.quantile(rev,.75)) if rev else None,
        sim_ratio=median(ratios) if ratios else None)
    target_film=next((f for f in history if f["movie_id"]==target["movie_id"]),{})
    trailer=target.get("trailer_id")
    trailer_known=bool(trailer and target.get("trailer_published_on") and target["trailer_published_on"]<=cutoff)
    own=[(target["movie_id"],c) for c in target_film.get("comments",[]) if trailer_known and c["kind"]=="trailer" and c.get("trailer_id")==trailer and c["published_at"].astimezone(IST).date()>=target["trailer_published_on"]]
    nids={n["movie_id"] for n in neighbors}
    prior=[(f["movie_id"],c) for _,_,f in candidates if f["movie_id"] in nids for c in f["comments"] if c["kind"]=="review" and c["published_at"].astimezone(IST).date()>=f["release_date"]]
    summary={"trailer":summarize(own,cutoff),"comparables":summarize(prior,cutoff)}
    for group,stats in summary.items():
        for name in ("positive_ratio","negative_ratio","neutral_ratio","mean_score","sample_size"):
            x[f"nlp_{group}_{name}"]=stats[name]
        for lang,count in stats["language_counts"].items():
            x[f"nlp_{group}_share_{lang}"]=count/stats["sample_size"]
    observations=[e for e in target_film.get("engagement",[]) if trailer_known and target["trailer_published_on"]<=e["observed_on"]<=cutoff and e["trailer_id"]==trailer]
    latest=max(observations,key=lambda e:e["observed_on"],default={})
    x.update(nlp_trailer_views=latest.get("views"),nlp_trailer_likes=latest.get("likes"))
    return x,neighbors,summary

from .nlp import IST
