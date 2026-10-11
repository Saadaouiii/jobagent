import re

import numpy as np
from rank_bm25 import BM25Okapi

import config

TOKEN_RE = re.compile(r"[a-z0-9+#]+")
MAX_SCORE = 1.15        # sum of all weights incl. skill bonus, to scale to 0..1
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
    """Hard filters: remote / location."""
    if p.remote_only:
        return job.remote
    if p.location and not job.remote and not job.source.startswith("JSearch"):
        # JSearch is already location-filtered by the query; others need a check
        return bool(set(tokenize(p.location)) & set(tokenize(job.location)))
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


def profile_text(p):
    parts = [f"Job titles: {', '.join(p.titles)}."]
    if p.skills:
        parts.append(f"Skills: {', '.join(p.skills)}.")
    if p.preferences:
        parts.append(p.preferences)
    return " ".join(parts)


def rank(jobs, p, top_k=10):
    cands = [j for j in jobs if keep(j, p)]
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

    score = score / MAX_SCORE
    order = [i for i in np.argsort(-score) if score[i] >= config.MIN_SCORE][:top_k]

    results = []
    for i in order:
        reasons = []
        if titles[i][0] == 1.0:
            reasons.append(f"title ~ '{titles[i][1]}'")
        elif titles[i][0]>=0.5:
            reasons.append(f"partial title match : '{titles[i][1]}'")
        if hits[i]:
            reasons.append("skills: " + ", ".join(hits[i][:5]))
        if model is not None and sem[i] >= 0.5:
            reasons.append("strong semantic match")
        results.append({"job": cands[i], "score": float(score[i]), "reasons": reasons})
    return results