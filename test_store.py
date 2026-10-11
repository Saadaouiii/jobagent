from models import SearchProfile
from sources import gather
from store import JobStore

store = JobStore()
print("Jobs in DB before:", store.count())

profile = SearchProfile(titles=["Data Analyst"])
jobs, errors = gather(profile)
store.upsert(jobs)

print("Fetched:", len(jobs))
print("Jobs in DB after:", store.count())
print("Recent (14 days):", len(store.recent()))
