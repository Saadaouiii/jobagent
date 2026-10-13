import html
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import requests

import config
from models import Job, SearchProfile

TIMEOUT = 20
JSEARCH_TIMEOUT = 45
TAG_RE = re.compile(r"<[^>]+>")


def clean(text, limit=4000):
    """Strip HTML tags and extra whitespace from descriptions."""
    text = html.unescape(TAG_RE.sub(" ", text or ""))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def fetch_jsearch(title, p):
    """Google for Jobs aggregate (LinkedIn, Indeed, Glassdoor...). Needs a key."""
    if not config.RAPIDAPI_KEY:
        return []
    query = title if (p.remote_only or not p.location) else f"{title} in {p.location}"
    params = {"query": query, "page": "1", "num_pages": "1", "date_posted": "month"}
    if p.remote_only:
        params["remote_jobs_only"] = "true"
    if p.employment_type:
        params["employment_types"] = p.employment_type
    if p.country:
        params["country"] = p.country

    headers = {"x-rapidapi-key": config.RAPIDAPI_KEY,
               "x-rapidapi-host": "jsearch.p.rapidapi.com"}
    for attempt in range(2):            # retry once if JSearch is slow
        try:
            r = requests.get("https://jsearch.p.rapidapi.com/search-v2",
                             headers=headers, params=params, timeout=JSEARCH_TIMEOUT)
            break
        except requests.Timeout:
            if attempt == 1:
                raise
    r.raise_for_status()
    
    payload = r.json()
    data = payload.get("data") or []
    if isinstance (data, dict) :
        data = data.get("jobs") or []

    jobs = []
    for d in data:
        loc = d.get("job_location") or ",".join(x for x in (d.get("job_city"), d.get("job_state"), d.get("job_country")) if x)
        jobs.append(Job(
            title=d.get("job_title") or "",
            company=d.get("employer_name") or "",
            location=loc,
            remote=bool(d.get("job_is_remote")),
            description=clean(d.get("job_description")),
            url=d.get("job_apply_link") or "",
            source=f"JSearch/{d.get('job_publisher') or '?'}",
            posted_at=(d.get("job_posted_at_datetime_utc") or "")[:10],
            employment_type=d.get("job_employment_type") or "",
           
        ))
    return jobs


def fetch_remotive(title, p):
    """Remote jobs only. Free, no key."""
    r = requests.get("https://remotive.com/api/remote-jobs",
                     params={"search": title, "limit": 50}, timeout=TIMEOUT)
    r.raise_for_status()
    return [Job(
        title=d.get("title") or "",
        company=d.get("company_name") or "",
        location=d.get("candidate_required_location") or "Remote",
        remote=True,
        description=clean(d.get("description")),
        url=d.get("url") or "",
        source="Remotive",
        posted_at=(d.get("publication_date") or "")[:10],
        employment_type=d.get("job_type") or "",
    ) for d in r.json().get("jobs", [])]


def fetch_arbeitnow(p):
    """Europe-heavy board. Free, no key, no search param (we filter later)."""
    r = requests.get("https://www.arbeitnow.com/api/job-board-api", timeout=TIMEOUT)
    r.raise_for_status()
    jobs = []
    payload = r.json()
    data = payload.get("data") or []
    if isinstance(data, dict):
        data = data.get("jobs") or data.get("data") or []
    for d in data:
        ts = d.get("created_at")
        posted = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d") if ts else ""
        jobs.append(Job(
            title=d.get("title") or "",
            company=d.get("company_name") or "",
            location=d.get("location") or "",
            remote=bool(d.get("remote")),
            description=clean(d.get("description")),
            url=d.get("url") or "",
            source="Arbeitnow",
            posted_at=posted,
            employment_type=", ".join(d.get("job_types") or []),
        ))
    return jobs


def gather(p):
    """Query all sources in parallel. Returns (deduplicated jobs, errors)."""
    titles = p.titles[:config.MAX_TITLES_PER_SEARCH]
    tasks = {}
    jobs, errors = {}, []

    with ThreadPoolExecutor(max_workers=8) as pool:
        for t in titles:
            tasks[pool.submit(fetch_jsearch, t, p)] = f"JSearch '{t}'"
            tasks[pool.submit(fetch_remotive, t, p)] = f"Remotive '{t}'"
        tasks[pool.submit(fetch_arbeitnow, p)] = "Arbeitnow"

        for fut in as_completed(tasks):
            try:
                for job in fut.result():
                    if job.title and job.url:
                        jobs.setdefault(job.uid, job)
            except requests.HTTPError as e : 
                code = e.response.status_code
                body = e.response.text[:200]
                errors.append(f"{tasks[fut]}: HTTP{code} - {body}")
            except Exception as e:
                errors.append(f"{tasks[fut]} : {type(e).__name__}:{e}")

    return list(jobs.values()), errors