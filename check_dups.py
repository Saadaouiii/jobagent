from models import norm_key
from ranker import get_embedder, embed
from store import JobStore


jobs = list({j.uid: j for j in JobStore().recent()}.values())
model = get_embedder()
vecs = embed(model, [j.text[:1500] for j in jobs])
sims = vecs @ vecs.T

pairs = []
for a in range(len(jobs)):
    for b in range(a+1, len(jobs)):
        if sims[a, b]>=0.85:
            same_title = norm_key(jobs[a].title)==norm_key(jobs[b].title)
            pairs.append((sims[a, b], same_title, a, b))
            
for s, same_title, a, b in sorted(pairs, reverse=True)[:20]:
    print(f"{s:.3f}  same title: {same_title}")
    print(f"   {jobs[a].title} | {jobs[a].company}")
    print(f"   {jobs[b].title} | {jobs[b].company}\n")