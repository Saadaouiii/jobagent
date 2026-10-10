import argparse
from collections import Counter

from models import SearchProfile
from sources import gather

parser = argparse.ArgumentParser()
parser.add_argument("titles", nargs="*", default=["Data Analyst"])
parser.add_argument("--location", default="")
parser.add_argument("--remote", action="store_true")
args = parser.parse_args()

profile = SearchProfile(titles=args.titles, location=args.location, remote_only=args.remote)
jobs, errors = gather(profile)

print(f"\nTotal jobs: {len(jobs)}")
print("Per source:", dict(Counter(j.source.split("/")[0] for j in jobs)))
if errors:
    print("Errors:", errors)

for j in jobs[:10]:
    where = j.location + (" [remote]" if j.remote else "")
    print(f"- {j.title} | {j.company} | {where} | {j.source}")