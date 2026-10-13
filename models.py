import hashlib
import re
from dataclasses import dataclass, field

LEGAL_SUFFIX_RE = re.compile(r"\b(ltd|limited|inc|llc|plc|gmbh|corp|co)\b\.?")
DATE_JUNK_RE = re.compile(r"[._\-\s]*\d{4}-\d{2}-\d{2}[-T:.\d]*$")


def clean_company(name):
    """Remove junk some publishers inject, e.g. 'Acme Ltd._2026-10-09-11:21:13.016'."""
    name = DATE_JUNK_RE.sub("", name or "")
    name = name.strip(" .-|_")
    if name.lower() in {"unavailable", "n/a", "na", "unknown", "confidential", "none"}:
        return ""
    
    return " ".join(name.split())



def norm_key(text):
    """Normalize for dedup: lowercase, drop (parentheses) and legal suffixes, keep letters/digits."""
    text = re.sub(r"\(.*?\)", " ", text.lower())
    text = LEGAL_SUFFIX_RE.sub(" ", text)
    return re.sub(r"[^a-z0-9]+", "", text)


@dataclass
class Job:
    title: str
    company: str
    location: str
    remote: bool
    description: str
    url: str
    source: str
    posted_at: str = ""
    employment_type: str = ""

    def __post_init__(self):
        # Runs on every Job creation, including jobs loaded from the database
        self.title = " ".join((self.title or "").split())
        self.company = clean_company(self.company)
        self.location = " ".join((self.location or "").split())

    @property
    def uid(self):
        # "Imperial College Healthcare NHS Trust (Health Careers)" and
        # "Imperial College Healthcare NHS Trust" now give the same key
        key = f"{norm_key(self.title)}|{norm_key(self.company)}"
        return hashlib.md5(key.encode()).hexdigest()

    @property
    def text(self):
        return f"{self.title}. {self.description}"


@dataclass
class SearchProfile:
    """What the user wants. The LLM fills this from the chat."""
    titles: list[str]
    skills: list[str] = field(default_factory=list)
    location: str = ""
    country: str = ""           # 2-letter code: "gb", "fr", "de"... empty = US
    remote_only: bool = False
    employment_type: str = ""   # FULLTIME, PARTTIME, CONTRACTOR, INTERN
    preferences: str = ""
    wanted_terms: list[str] = field(default_factory=list)   # e.g. ["night"]