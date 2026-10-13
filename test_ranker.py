import argparse

from models import SearchProfile
from ranker import rank, get_embedder
from sources import gather
from store import JobStore

parser = argparse.ArgumentParser()
parser.add_argument("titles", nargs="+")
parser.add_argument("--skills", nargs="*", default=[])
parser.add_argument("--location", default="")
parser.add_argument("--country", default="")
parser.add_argument("--remote", action="store_true")
parser.add_argument("--fetch", action="store_true", help="fetch fresh jobs first")
parser.add_argument("--terms", nargs="*", default=[])
args = parser.parse_args()

p = SearchProfile(titles=args.titles, skills=args.skills, location=args.location,
                  country=args.country, remote_only=args.remote, wanted_terms=args.terms)
store = JobStore()

if args.fetch:
    jobs, errors = gather(p)
    store.upsert(jobs)
    print(f"Fetched {len(jobs)} jobs. Errors: {errors or 'none'}")

pool = store.recent()
print("Embeddings:", "ON" if get_embedder() else "OFF (keywords only)")
results = rank(pool, p, top_k=10)
print(f"Ranked {len(pool)} jobs -> {len(results)} above threshold\n")

for n, r in enumerate(results, 1):
    j = r["job"]
    print(f"{n:>2}. {r['score'] * 100:3.0f}%  {j.title} | {j.company} | {j.location} | {j.source}")
    if r["reasons"]:
        print("       why:", "; ".join(r["reasons"]))
    if r["missing"]:
        print("       not mentioned:", ",".join(r["missing"]))