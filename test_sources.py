import argparse
from collections import Counter

from models import SearchProfile
from sources import gather

parser = argparse.ArgumentParser()
parser.add_argument("titles", nargs="*", default=["Data Analyst"])
parser.add_argument("--location", default="")
parser.add_argument("--remote", action="store_true")
parser.add_argument("--country", default="")
args = parser.parse_args()


profile = SearchProfile(titles=args.titles, location=args.location, country=args.country,remote_only=args.remote)
jobs, errors = gather(profile)

print(f"\nTotal jobs: {len(jobs)}")
print("Per source:", dict(Counter(j.source.split("/")[0] for j in jobs)))
if errors:
    print("Errors:", errors)
by_source ={}
for j in jobs:
    by_source.setdefault(j.source.split("/")[0], []).append(j)

for source, items in by_source.items():
    print(f"\n---{source}(showing {min(5, len(items))} of {len(items)})---")
    for j in items [:5]: 
        where = j.location + ("[remote]" if j.remote else "")
        print(f"- {j.title} | {j.company} | {where}")
