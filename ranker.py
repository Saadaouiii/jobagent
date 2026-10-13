import re

import numpy as np
from rank_bm25 import BM25Okapi

import config

TOKEN_RE = re.compile(r"[a-z0-9+#]+")
MAX_SCORE = 1.25        # sum of all weights incl. skill bonus, to scale to 0..1
_model = None


def tokenize(text):
    return TOKEN_RE.findall(text.lower())


def get_embedder():
    """Load the embedding model once. Returns None if not installed."""
    global _model
    if _model is None:
        try:
            from fastembed import TextEmbedding
            _model = TextEmbedding(config.EMBED_MODEL)
        except ImportError:
            _model = False
    return _model or None


def embed(model, texts):
    """Encode texts and normalize so dot product = cosine similarity."""
    vecs = np.array(list(model.embed(texts)))
    return vecs / np.linalg.norm(vecs, axis=1, keepdims=True)

def minmax(x):
    """Scale an array to 0..1."""
    rng = x.max() - x.min()
    return (x - x.min()) / rng if rng > 0 else np.zeros_like(x)


def keep(job, p):
    if p.remote_only : 
        return job.remmote
    if p.location or p.country:
        if job.remote:
            return True
        wanted = set(tokenize(p.location))
        if p.country:
            wanted.add(p.country.lower())
            return bool(wanted & set(tokenize(job.location)))
        return True


def title_score(job, titles):
    """Best fraction of a wanted title's words found in the job title."""
    job_words = set(tokenize(job.title))
    best, best_title = 0.0, ""
    for t in titles:
        words = set(tokenize(t))
        if words:
            s = len(words & job_words) / len(words)
            if s > best:
                best, best_title = s, t
    return best, best_title


def skill_hits(job, skills):
    """Which requested skills appear in the job (whole-word match)."""
    text = job.text.lower()
    return [s for s in skills
            if re.search(rf"(?<![a-z0-9]){re.escape(s.lower())}(?![a-z0-9])", text)]
def term_hits(job, terms):
    text = job.text.lower()
    return[t for t in terms if re.search(rf"(?<![a-z0-9]){re.escape(t.lower())}", text)]

def profile_text(p):
    parts = [f"Job titles: {', '.join(p.titles)}."]
    if p.skills:
        parts.append(f"Skills: {', '.join(p.skills)}.")
    if p.preferences:
        parts.append(p.preferences)
    return " ".join(parts)


def rank(jobs, p, top_k=10):
    unique = {j.uid: j for j in jobs}
    cands = [j for j in unique.values() if keep(j, p)]
    if not cands:
        return []
    query = profile_text(p)

    # 1) Keyword relevance (BM25)
    bm25 = BM25Okapi([tokenize(j.text) for j in cands])
    kw = minmax(np.array(bm25.get_scores(tokenize(query))))

    # 2) Title match
    titles = [title_score(j, p.titles) for j in cands]
    ts = np.array([t[0] for t in titles])

    # 3) Semantic similarity
    model = get_embedder()
    if model is not None:
        vecs = embed(model, [query] + [j.text[:1500] for j in cands])
        sem = np.clip(vecs[1:] @ vecs[0], 0, 1)   # cosine similarity
        score = 0.45 * sem + 0.30 * ts + 0.25 * kw
    else:
        sem = np.zeros(len(cands))
        score = 0.55 * ts + 0.45 * kw              # fallback without embeddings

    # 4) Skill bonus
    hits = [skill_hits(j, p.skills) for j in cands]
    if p.skills:
        score = score + 0.15 * np.array([len(h) / len(p.skills) for h in hits])

    # 5) Wanted-terms bonus (preferences like "night" actually mentioned)    
    terms = [term_hits(j, p.wanted_terms) for j in cands]
    if p.wanted_terms:
        score = score + 0.10 * np.array([len(t)/len(p.wanted_terms) for t in terms])

    score = score / MAX_SCORE
    order = [i for i in np.argsort(-score) if score[i] >= config.MIN_SCORE][:top_k]


    results = []
    for i in order:
        reasons = []
        if titles[i][0] == 1.0:
            reasons.append(f"title: '{titles[i][1]}'")
        elif titles[i][0] >= 0.5:
            reasons.append(f"partial title match: '{titles[i][1]}'")
        if hits[i]:
            reasons.append("skills: " + ", ".join(hits[i][:5]))
        if terms[i]:
            reasons.append("mentions: " + ", ".join(terms[i]))
        if model is not None and sem[i] >= 0.5:
            reasons.append("strong semantic match")
        missing = [t for t in p.wanted_terms if t not in terms[i]]
        results.append({"job": cands[i], "score": float(score[i]),
                        "reasons": reasons, "missing": missing})
    return results

