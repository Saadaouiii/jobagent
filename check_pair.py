from ranker import get_embedder, embed
from store import JobStore

jobs = [j for j in {j.uid: j for j in JobStore().recent()}.values()
        if "ophthalmology a&e" in j.title.lower()]
vecs = embed(get_embedder(), [j.text[:1500] for j in jobs])

for a in range(len(jobs)):
    for b in range(a + 1, len(jobs)):
        print(f"{vecs[a] @ vecs[b]:.3f}  {jobs[a].company}  vs  {jobs[b].company}")

print()
for j in jobs:
    print(f"--- {j.company} ({len(j.description)} chars)")
    print(j.description[:300], "\n")